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
    if df.empty or validate_history(df): raise ValueError('Invalid archive')
    if df.draw_date.max().date()>datetime.now(ZoneInfo('America/Edmonton')).date(): raise ValueError('Future result')
    return df.sort_values('draw_date').reset_index(drop=True)

def refresh():
    old=None
    try: old=parse(DATA.read_bytes())
    except Exception: pass
    try:
        with urllib.request.urlopen(urllib.request.Request(DATA_URL,headers={'User-Agent':'LottoMaxResearch/4.0'}),timeout=15) as r: raw=r.read(5_000_000)
        df=parse(raw)
        if old is not None and (len(df)<len(old) or df.draw_date.max()<old.draw_date.max()): raise ValueError('Archive regressed')
        DATA.parent.mkdir(parents=True,exist_ok=True)
        tmp=DATA.with_suffix('.tmp'); tmp.write_bytes(raw); tmp.replace(DATA)
        return df,datetime.now(timezone.utc),True
    except Exception:
        return old,datetime.now(timezone.utc),False
