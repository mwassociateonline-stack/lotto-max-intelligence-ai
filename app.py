import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from math import comb
import random
from urllib.parse import quote
from engine import load_history, analyse, backtest, NUM_COLS

st.set_page_config(page_title='Lotto Max Intelligence AI', page_icon='🎯', layout='centered')
st.markdown('''<style>
.stApp {background:#0b162b;color:#f4f6fc} [data-testid="stHeader"] {background:#0b162b} h1,h2,h3 {color:#f4d184!important} p,label {color:#e5edf9!important} .hero {background:linear-gradient(135deg,#16345d,#0c213e);padding:24px;border-radius:20px;border:1px solid #c6a45d;margin-bottom:20px} .hero h1 {font-size:30px;margin:0} .balls {display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 20px} .ball {display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:50%;background:#087b60;color:white;font-weight:700;border:1px solid #a0dfcb} .official .ball {background:#f2cf79;color:#17233a;border-color:#fff1bc} .bonus {background:#7253ac!important;color:white!important} div.stButton>button {background:#087b60;color:white;border:0;border-radius:12px;min-height:48px;width:100%} a {color:#a9d6ff!important} [data-testid="stMetricValue"] {color:#f4d184}
</style>''', unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>LOTTO MAX<br>INTELLIGENCE AI</h1><p>Results • Research • Number checker</p></div>',unsafe_allow_html=True)
now=datetime.now(ZoneInfo('America/Edmonton'))
next_day=now.date()+timedelta(days=1)
while next_day.weekday() not in (1,4): next_day+=timedelta(days=1)
if now.weekday() in (1,4): next_day=now.date()
st.subheader('Upcoming draw')
st.write(next_day.strftime('%A, %B %d, %Y')+' — scheduled draw day (confirm with operator).')
st.link_button('Official jackpot and draw information','https://www.wclc.com/')
st.caption('Live jackpot and additional prize counts are not connected yet.')

def balls(nums, official=False, bonus=None):
    body=''.join(f'<span class="ball">{int(n):02d}</span>' for n in nums)
    if bonus is not None: body+=f'<span class="ball bonus">{int(bonus):02d}</span>'
    st.markdown(f'<div class="balls {"official" if official else ""}">{body}</div>',unsafe_allow_html=True)

st.subheader('Latest recorded winning numbers')
@st.cache_data(ttl=3600,show_spinner=False)
def history(refresh=False): return load_history(force=refresh)
df=None
try:
    df=history()
    if df.empty: raise ValueError('Empty history')
    latest=df.iloc[-1]
    st.write(str(latest.draw_date.date()))
    balls([latest[c] for c in NUM_COLS],True,latest.bonus)
    st.caption('Gold: main numbers. Purple: bonus. Source: existing historical importer; not independently verified against official results.')
except Exception:
    st.warning('Historical results unavailable. Please consult the official source.')
if st.button('Refresh historical results'):
    try:
        history.clear(); history(True); st.success('Historical download completed.'); st.rerun()
    except Exception: st.error('Refresh failed. Consult the official results.')
st.subheader('MAXMILLIONS & MAXPLUS')
st.info('Automatic additional-prize results are not connected. View the official published combinations below.')
st.link_button('Official lottery results','https://www.wclc.com/')
st.subheader('Number generator')
st.caption('Four distinct random selections. Historical patterns do not make a combination more likely to win.')
if 'lines' not in st.session_state or st.button('Generate numbers',type='primary'):
    rng=random.SystemRandom(); lines=set()
    while len(lines)<4: lines.add(tuple(sorted(rng.sample(range(1,53),7))))
    st.session_state.lines=sorted(lines)
for i,line in enumerate(st.session_state.lines,1):
    st.write(f'Selection {i}'); balls(line)
st.caption(f'Jackpot odds per selection: 1 in {comb(52,7):,}.')
share='Lotto Max selections (random, not predictions):\n'+'\n'.join(' '.join(map(str,l)) for l in st.session_state.lines)
st.download_button('Save selections',share,'selections.txt')
st.link_button('Share selections on WhatsApp','https://wa.me/?text='+quote(share))
st.subheader('Check my numbers')
if df is not None and not df.empty:
    picked=st.multiselect('Choose seven numbers',list(range(1,53)),max_selections=7)
    if len(picked)==7:
        matches=set(picked)&{int(latest[c]) for c in NUM_COLS}
        st.write(f'Main number matches: {len(matches)} / 7')
        st.write('Bonus match: '+('Yes' if int(latest.bonus) in picked else 'No'))
        st.caption('Comparison with latest recorded main draw only; not a prize validation.')
with st.expander('Advanced statistical research'):
    if df is not None and not df.empty:
        hist=df[df.ball_pool==52]
        st.write(f'{len(df):,} total recorded draws; {len(hist):,} current-format draws.')
        if not hist.empty:
            freq,pairs,triples,gaps=analyse(hist)
            st.bar_chart(freq)
            st.caption('Historical appearances, not future probabilities.')
            if st.button('Compare historical methods'):
                st.dataframe(backtest(hist,freq),hide_index=True)
                st.caption('Exploratory walk-forward test; not evidence of predictive advantage.')
    else: st.write('Historical data unavailable.')
st.caption('Independent research tool, not affiliated with lottery operators. No ticket purchases. For adults of legal lottery age. Set a budget and never chase losses.')
