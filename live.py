import json, logging, re
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from io import BytesIO
import urllib.request
import pandas as pd
from engine import DATA, DATA_URL, NUM_COLS, validate_history

def parse(raw):
    df=pd.read_csv(BytesIO(raw))
    df['draw_date']=pd.to_datetime(df['draw_date'],errors='raise')
    for c in NUM_COLS+['bonus','ball_pool']:
        x=pd.to_numeric(df[c],errors='raise')
        if x.isna().any() or (x%1!=0).any(): raise ValueError('Noninteger field')
        df[c]=x.astype(int)
    if df.draw_date.isna().any() or not df.draw_date.eq(df.draw_date.dt.normalize()).all(): raise ValueError('Invalid date')
    if df.empty or validate_history(df): raise ValueError('Invalid archive')
    if df.draw_date.max().date()>datetime.now(ZoneInfo('America/Toronto')).date(): raise ValueError('Future result')
    return df.sort_values('draw_date').reset_index(drop=True)

OFFICIAL = 'https://www.alc.ca/content/alc/en/winning-numbers.html'
SNAPSHOT = Path(__file__).with_name('history.csv')
ZONE = ZoneInfo('America/Toronto')


def official_draw(raw):
    # Decode the operator's embedded JSON, never execute page scripts.
    for match in re.finditer(r'\bgameData:\s*', raw.decode('utf-8')):
        try:
            payload, _ = json.JSONDecoder().raw_decode(match.string, match.end())
            item = payload[0]
        except (ValueError, IndexError, KeyError, TypeError):
            continue
        if not isinstance(item, dict) or item.get('game') != 'LottoMax30':
            continue
        timestamp = re.fullmatch(r'/Date\((\d{13})[+-]\d{4}\)/', item['draw_date'])
        if not timestamp:
            raise ValueError('Unknown date format')
        date = datetime.fromtimestamp(int(timestamp[1])/1000, ZONE).date()
        if date.weekday() not in (1, 4) or date.isoformat() < '2026-04-14':
            raise ValueError('Unexpected Lotto Max draw date')
        draw = item['draw']
        numbers = draw['winning_numbers']
        if not isinstance(numbers, list) or len(numbers) != 7:
            raise ValueError('Incomplete main draw')
        values = numbers + [draw['bonus_number']]
        if not all(re.fullmatch('[0-9]{1,2}', str(n)) for n in values):
            raise ValueError('Malformed draw')
        row = dict(draw_date=date.isoformat(), day_of_week=date.strftime('%A'),
                   ball_pool=52, source='Atlantic Lottery', **dict(zip(NUM_COLS+['bonus'], values)))
        return parse(pd.DataFrame([row]).to_csv(index=False).encode())
    raise ValueError('Missing Lotto Max results')


def download(url):
    request = urllib.request.Request(url, headers={'User-Agent':'LottoMaxResearch/5.0'})
    with urllib.request.urlopen(request, timeout=15) as response:
        raw = response.read(5_000_001)
        if len(raw) > 5_000_000:
            raise ValueError('Unexpected response size')
        return raw


def merge(*frames):
    valid = [frame for frame in frames if frame is not None]
    if not valid:
        return None
    # Prefer official records over later third-party imports, including corrections.
    combined = pd.concat(valid, ignore_index=True)
    return (combined.drop_duplicates('draw_date', keep='last')
            .sort_values('draw_date').reset_index(drop=True))


def refresh(target=DATA):
    saved = []
    for path in dict.fromkeys([SNAPSHOT, target]):
        if path.exists():
            try:
                saved.append(parse(path.read_bytes()))
            except Exception:
                logging.exception('Invalid saved history')
    archive = draw = None
    try:
        draw = official_draw(download(OFFICIAL))
    except Exception:
        logging.exception('Official results unavailable')
    try:
        archive = parse(download(DATA_URL))
    except Exception:
        logging.exception('Historical feed unavailable')
    history = merge(archive, *saved, draw)
    if history is not None and (archive is not None or draw is not None):
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix('.tmp')
        history.to_csv(tmp, index=False)
        tmp.replace(target)
    current = draw is not None and draw.draw_date.max() == history.draw_date.max()
    return history, datetime.now(timezone.utc), current


if __name__ == '__main__':
    history, _, current = refresh(SNAPSHOT)
    if not current:
        raise SystemExit('Unable to confirm latest draw with Atlantic Lottery')
    from suggestions import record
    record(history, datetime.now(ZONE))
    print('Latest official draw', history.draw_date.max().date())
