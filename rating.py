from collections import Counter
from itertools import combinations
from statistics import mean

def historical_rating(picked, draws):
    if len(picked)!=7 or len(set(picked))!=7 or not all(1<=n<=52 for n in picked):
        raise ValueError('Choose seven distinct numbers from 1 to 52.')
    if len(draws)<20: return None
    freq=Counter(n for row in draws for n in row)
    recent=Counter(n for row in draws[-20:] for n in row)
    pairs=Counter(p for row in draws for p in combinations(sorted(row),2))
    def percentile(value, reference):
        return 100*(sum(x<value for x in reference)+0.5*sum(x==value for x in reference))/len(reference)
    def features(row):
        return (mean(freq[n] for n in row),mean(recent[n] for n in row),mean(pairs[p] for p in combinations(sorted(row),2)),sum(n%2 for n in row),max(row)-min(row),sum(row))
    ref=list(zip(*(features(row) for row in draws)))
    values=features(picked)
    scores=[percentile(v,r) if i<3 else 100-2*abs(percentile(v,r)-50) for i,(v,r) in enumerate(zip(values,ref))]
    return round(sum(s*w for s,w in zip(scores,(.3,.2,.2,.1,.1,.1))))
