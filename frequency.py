from math import sqrt
from engine import NUM_COLS

def frequency_stats(df):
    df=df.sort_values('draw_date').reset_index(drop=True)
    rows=[]
    for n in range(1,53):
        eligible=df[df.ball_pool>=n]
        if eligible.empty: continue
        hits=eligible[NUM_COLS].eq(n).any(axis=1)
        count=int(hits.sum()); expected=float((7/eligible.ball_pool).sum())
        last=eligible.loc[hits,'draw_date'].max() if count else None
        gap=int((eligible.draw_date>last).sum()) if count else len(eligible)
        rows.append(dict(number=n,count=count,eligible=len(eligible),rate=count/len(eligible),ratio=count/expected,last=last,gap=gap))
    return rows
