from pathlib import Path
from collections import Counter
from itertools import combinations
import pandas as pd
import numpy as np
import urllib.request

DATA = Path("data/lotto_max_draws.csv")
DATA_URL = "https://huggingface.co/datasets/lottizen/canada-lottery-draw-history/resolve/main/lotto_max_draws.csv"
NUM_COLS = [f"n{i}" for i in range(1,8)]

def validate_history(df):
    errors=[]
    required=["draw_date",*NUM_COLS,"bonus","ball_pool"]
    missing=[c for c in required if c not in df.columns]
    if missing: return [f"Missing columns: {', '.join(missing)}"]
    try:
        dates=pd.to_datetime(df.draw_date, errors="raise")
        nums=df[NUM_COLS+["bonus"]].apply(pd.to_numeric, errors="raise")
        pools=pd.to_numeric(df.ball_pool, errors="raise")
    except Exception:
        return ["Dates or number fields contain invalid values."]
    if dates.duplicated().any(): errors.append("Duplicate draw dates detected.")
    for idx,row in nums.iterrows():
        pool=int(pools.loc[idx])
        vals=[int(x) for x in row]
        if pool not in (49,50,52): errors.append(f"Unsupported ball pool at row {idx}."); break
        if len(set(vals)) != 8: errors.append(f"Repeated number in draw at row {idx}."); break
        if min(vals)<1 or max(vals)>pool: errors.append(f"Number outside 1–{pool} at row {idx}."); break
        main=vals[:7]
        if main != sorted(main): errors.append(f"Main numbers are not sorted at row {idx}."); break
    return errors

def load_history(force=False):
    DATA.parent.mkdir(parents=True, exist_ok=True)
    if force or not DATA.exists():
        req=urllib.request.Request(DATA_URL, headers={"User-Agent":"LottoMaxIntelligenceAI/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            DATA.write_bytes(r.read())
    df=pd.read_csv(DATA)
    df["draw_date"]=pd.to_datetime(df["draw_date"])
    for c in NUM_COLS+["bonus","ball_pool"]: df[c]=pd.to_numeric(df[c], errors="raise").astype(int)
    df=df.sort_values("draw_date").reset_index(drop=True)
    errs=validate_history(df)
    if errs: raise ValueError("; ".join(errs))
    return df

def analyse(df):
    freq=Counter()
    pair=Counter()
    triple=Counter()
    last_seen={n:None for n in range(1,53)}
    for i,row in enumerate(df.itertuples(index=False)):
        nums=sorted([getattr(row,c) for c in NUM_COLS])
        freq.update(nums)
        pair.update(combinations(nums,2))
        triple.update(combinations(nums,3))
        for n in nums: last_seen[n]=i
    # Include all numbers in the selected format's range
    pool=int(df.ball_pool.max()) if len(df) else 52
    series=pd.Series({n:freq[n] for n in range(1,pool+1)}, dtype=int).sort_index()
    gaps={n:(len(df)-1-last_seen[n] if last_seen[n] is not None else len(df)) for n in range(1,pool+1)}
    return series, pair.most_common(), triple.most_common(), gaps

def generate_lines(freq, count=4, seed=22122026):
    rng=np.random.default_rng(seed)
    pool=list(freq.index)
    # Mild frequency weighting for exploration, with smoothing to avoid zero weights.
    weights=np.asarray([freq[n]+1 for n in pool], dtype=float)
    weights=weights/weights.sum()
    lines=[]
    while len(lines)<count:
        line=tuple(sorted(rng.choice(pool, size=7, replace=False, p=weights).tolist()))
        if line not in lines: lines.append(line)
    return lines

def backtest(df, freq, trials=300, seed=42):
    if len(df)<10: return pd.DataFrame([{"Note":"Not enough history to backtest."}])
    rng=np.random.default_rng(seed)
    ordered = df.sort_values('draw_date').reset_index(drop=True)
    weighted_scores, random_scores = [], []
    window = min(100, len(ordered)-1, trials)
    if window < 1:
        raise ValueError("At least one trial required")
    repeats, extra = divmod(trials, window)
    for offset, i in enumerate(range(len(ordered)-window, len(ordered))):
        pool = int(ordered.at[i, 'ball_pool'])
        prior = ordered.iloc[:i]
        counts = Counter(prior[NUM_COLS].to_numpy().ravel().tolist())
        exposure = np.array([(prior.ball_pool >= n).sum() for n in range(1,pool+1)])
        w = np.array([counts[n]+1 for n in range(1,pool+1)]) / (exposure+pool/7)
        w /= w.sum()
        actual = set(ordered.loc[i,NUM_COLS].astype(int))
        for _ in range(repeats + int(offset < extra)):
            pick=set(rng.choice(np.arange(1,pool+1),7,replace=False,p=w))
            rand=set(rng.choice(np.arange(1,pool+1),7,replace=False))
            weighted_scores.append(len(pick&actual)); random_scores.append(len(rand&actual))
    return pd.DataFrame([
        {"Method":"Historical-frequency weighted","Average matches per line":round(float(np.mean(weighted_scores)),4),"Lines tested":len(weighted_scores)},
        {"Method":"Uniform random baseline","Average matches per line":round(float(np.mean(random_scores)),4),"Lines tested":len(random_scores)}
    ])
