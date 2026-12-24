"""Freeze four selections for the draw following the latest published result."""
from datetime import timedelta
import json
from pathlib import Path
import random

from engine import NUM_COLS

BOOK = Path(__file__).with_name('selections.json')


def next_date(day):
    return day + timedelta(days=3 if day.weekday() == 1 else 4)


def generate(history, target):
    prior = history[(history.draw_date.dt.date < target) & (history.ball_pool == 52)]
    prior = prior.sort_values('draw_date')
    if prior.empty or next_date(prior.iloc[-1].draw_date.date()) != target:
        raise ValueError('Waiting for the preceding draw')
    # Seed from main numbers only. Spread frequent and infrequent balls across lines.
    seed = target.isoformat() + prior[NUM_COLS].to_csv(index=False)
    rng = random.Random(seed)
    counts = prior[NUM_COLS].stack().value_counts()
    pool = list(range(1, 53))
    rng.shuffle(pool)
    pool.sort(key=lambda n: counts.get(n, 0))
    lines = [[] for _ in range(4)]
    for i in range(0, 52, 13):
        group = pool[i:i+13]
        rng.shuffle(group)
        for index, line in enumerate(lines):
            amount = 1 if index == i//13 else 2
            line.extend(group.pop() for _ in range(amount))
    return [sorted(line) for line in lines]


def book():
    return json.loads(BOOK.read_text())


def record(history, now):
    last = history.iloc[-1].draw_date.date()
    target = next_date(last)
    entries = book()
    key = target.isoformat()
    if key in entries or target < now.date() or (target == now.date() and now.hour >= 22):
        return
    entries[key] = dict(lines=generate(history, target), through=str(last),
                        saved=now.isoformat(timespec='seconds'))
    BOOK.write_text(json.dumps(entries, indent=2)+'\n')


def compare(line, row):
    return sorted(set(line).intersection(row[NUM_COLS])), int(row.bonus) in line
