import streamlit as st
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from math import comb
import random
from engine import load_history, NUM_COLS

st.set_page_config(page_title='Lotto Max Intelligence AI',page_icon='🎯',layout='centered')
st.markdown('''<style>
.stApp {background:#f5f7fb;color:#142641} [data-testid="stHeader"] {background:#f5f7fb} h1,h2,h3,p,label {color:#142641!important} .hero {background:#142641;padding:22px;border-radius:18px;margin-bottom:18px;border-bottom:5px solid #d6ad55} .hero h1,.hero p {color:white!important;margin:0} .hero h1 {font-size:27px} .balls {display:flex;gap:5px;flex-wrap:wrap;margin:8px 0 18px} .ball {display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:50%;background:#e7bd65;color:#142641;font-weight:700} .bonus {background:#6947a5;color:white} .suggested .ball {background:#08765d;color:white} div.stButton>button {background:#142641!important;color:white!important;border-radius:10px;min-height:48px;width:100%} div.stButton>button p {color:white!important} [data-testid="stWidgetLabel"] p {color:#142641!important}
</style>''',unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>Lotto Max Intelligence AI</h1><p>Results, suggestions and your odds</p></div>',unsafe_allow_html=True)
now=datetime.now(ZoneInfo('America/Edmonton')); upcoming=now.date()
while upcoming.weekday() not in (1,4): upcoming+=timedelta(days=1)
st.write('Scheduled draw: '+upcoming.strftime('%A, %B %d, %Y'))
st.caption('Confirm draw timing with the official lottery operator.')
menu=st.radio('Choose an option',['1. Historical data','2. Last 6 draws','3. AI suggested numbers','4. Rate my numbers'],index=1)
@st.cache_data(ttl=3600,show_spinner=False)
def history(refresh=False): return load_history(force=refresh)
def balls(nums,bonus=None,suggested=False):
    body=''.join(f'<span class="ball">{int(n):02d}</span>' for n in nums)
    if bonus is not None: body+=f'<span class="ball bonus">{int(bonus):02d}</span>'
    st.markdown(f'<div class="balls {"suggested" if suggested else ""}">{body}</div>',unsafe_allow_html=True)
if menu.startswith(('1','2')):
    try:
        if st.button('Refresh results'):
            history.clear(); history(True)
        df=history()
        if df.empty: raise ValueError('Empty history')
        st.caption(f'Historical archive • latest recorded: {df.draw_date.max().date()} • not independently verified')
        if menu.startswith('1'):
            years=sorted(df.draw_date.dt.year.unique(),reverse=True)
            year=st.selectbox('Choose year',years)
            rows=df[df.draw_date.dt.year==year].sort_values('draw_date',ascending=False)
        else: rows=df.sort_values('draw_date',ascending=False).head(6)
        st.caption('Gold: winning numbers • Purple: bonus')
        for _,r in rows.iterrows():
            st.write(r.draw_date.strftime('%B %d, %Y')); balls([r[c] for c in NUM_COLS],r.bonus)
    except Exception: st.warning('Historical archive unavailable. Please check official results.')
    st.link_button('Official results / MAXMILLIONS / MAXPLUS','https://www.wclc.com/')
    st.caption('Additional prize combinations are not yet imported.')
elif menu.startswith('3'):
    st.subheader('Suggested seven numbers')
    # Stable uniform selection for the scheduled date; no predictive weighting.
    nums=sorted(random.Random('lotto-max-research:'+str(upcoming)).sample(range(1,53),7))
    balls(nums,suggested=True)
    st.write('Research selection: uniform random, fixed for this scheduled draw.')
    st.caption('Historical analysis has not established a predictive advantage. This is not a forecast.')
else:
    st.subheader('Choose your seven numbers')
    picked=st.multiselect('Select 7 different numbers',list(range(1,53)),max_selections=7)
    st.write(f'{len(picked)} of 7 selected')
    if len(picked)==7:
        balls(sorted(picked),suggested=True)
        total=comb(52,7)
        st.metric('Jackpot probability',f'1 in {total:,}')
        st.write(f'{100/total:.9f}% per selection')
        st.info('Rating: standard odds — identical to every other valid selection.')
        st.caption('Main draw jackpot only, not overall prize odds.')
    else: st.caption('Select seven numbers to see your odds.')
st.caption('Independent tool. No ticket purchases. Historical results do not predict future draws.')
