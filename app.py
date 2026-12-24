import streamlit as st
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from math import comb
from suggestions import book, compare, generate
from live import OFFICIAL
from rating import historical_rating
from frequency import frequency_stats
from engine import NUM_COLS
from access_control import admin_guard, archive_service, RefreshCooldown

st.set_page_config(page_title='Lotto Max Intelligence AI',page_icon='🎯',layout='centered')
st.markdown('''<style>
.stApp {background:#f5f0fc;color:#302050} [data-testid="stHeader"] {background:#f5f0fc} h1,h2,h3,p,label {color:#302050!important} .hero {background:linear-gradient(120deg,#442080,#7036b4);padding:22px;border-radius:18px;margin-bottom:18px;border-bottom:5px solid #e6b84e} .hero h1,.hero p {color:white!important;margin:0} .hero h1 {font-size:27px} .balls {display:flex;gap:5px;flex-wrap:wrap;margin:8px 0 18px} .ball {display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:50%;background:#f4ce72;color:#302050;font-weight:700} .bonus {background:#7036b4;color:white} .suggested .ball {background:#087f78;color:white} div.stButton>button {background:#302050!important;color:white!important;border-radius:10px;min-height:48px;width:100%} div.stButton>button p {color:white!important} [data-testid="stWidgetLabel"] p {color:#302050!important}
</style>''',unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>Lotto Max Intelligence AI</h1><p>Results, suggestions and your odds</p></div>',unsafe_allow_html=True)
now=datetime.now(ZoneInfo('America/Edmonton')); upcoming=now.date()
if upcoming.weekday() in (1,4) and now.hour>=20: upcoming+=timedelta(days=1)
while upcoming.weekday() not in (1,4): upcoming+=timedelta(days=1)
st.write('Scheduled draw: '+upcoming.strftime('%A, %B %d, %Y'))
st.caption('Confirm draw timing with the official lottery operator.')
menu=st.radio('Choose an option',['1. Historical data','2. Last 6 draws','3. AI suggested numbers','4. Rate my numbers','5. Hot & cold numbers'],index=1)
# Public analytics do not require login. Administrative actions are server-authorized.
ADMIN_STATE_KEY = '_lotto_admin_session'
admin_session = st.session_state.get(ADMIN_STATE_KEY)
refresh_result = None

with st.sidebar.expander('Administrator', expanded=False):
    if admin_guard.valid(admin_session):
        st.success('Administrator signed in')
        st.caption('Session expires 30 minutes after sign-in.')
        if st.button('Sign out', key='admin_sign_out'):
            admin_guard.logout(admin_session)
            st.session_state.pop(ADMIN_STATE_KEY, None)
            st.rerun()
        if st.button('Refresh archive now', key='admin_refresh'):
            try:
                with st.spinner('Checking the archive…'):
                    refresh_result = archive_service.force(admin_session)
                if refresh_result[2]:
                    st.success('Archive checked successfully.')
                else:
                    st.warning('Official result could not be confirmed.')
            except RefreshCooldown as exc:
                st.info(f'An archive check was recently attempted. Try again in {exc.seconds} seconds.')
            except PermissionError:
                st.session_state.pop(ADMIN_STATE_KEY, None)
                st.warning('Administrator session ended. Please sign in again.')
    else:
        if admin_session is not None:
            st.session_state.pop(ADMIN_STATE_KEY, None)
            st.info('Administrator session ended. Sign in again.')
        if not admin_guard.enabled():
            st.caption('Administrator access is disabled.')
        else:
            with st.form('admin_login', clear_on_submit=True):
                password = st.text_input('Administrator password', type='password', max_chars=256)
                submitted = st.form_submit_button('Sign in')
            if submitted:
                status, new_session = admin_guard.login(password)
                if status == 'ok':
                    st.session_state[ADMIN_STATE_KEY] = new_session
                    st.rerun()
                elif status == 'limited':
                    st.warning('Too many attempts. Wait up to 60 seconds before trying again.')
                elif status == 'disabled':
                    st.warning('Administrator access is disabled.')
                else:
                    st.error('Incorrect password.')

# This shared service limits public checks to once per five minutes on use.
archive, checked, online = refresh_result if refresh_result is not None else archive_service.get()
def history():
    if archive is None: raise ValueError('Archive unavailable')
    return archive.copy()
def balls(nums,bonus=None,suggested=False):
    body=''.join(f'<span class="ball">{int(n):02d}</span>' for n in nums)
    if bonus is not None: body+=f'<span class="ball bonus">{int(bonus):02d}</span>'
    st.markdown(f'<div class="balls {"suggested" if suggested else ""}">{body}</div>',unsafe_allow_html=True)
@st.fragment(run_every=60)
def latest_result():
    latest, timestamp, confirmed = archive_service.get()
    if timestamp != checked:
        st.rerun()
    if latest is None:
        st.warning('No validated draw available.')
    else:
        row = latest.iloc[-1]
        st.subheader('Latest winning numbers · '+row.draw_date.strftime('%B %d, %Y'))
        balls([row[c] for c in NUM_COLS], row.bonus)
        st.caption('Purple ball = bonus • '+('Confirmed by Atlantic Lottery' if confirmed else 'Saved or third-party result • official confirmation unavailable'))
        local = datetime.now(ZoneInfo('America/Toronto'))
        expected = local.date() - timedelta(days=int(local.hour < 23))
        while expected.weekday() not in (1, 4):
            expected -= timedelta(days=1)
        if row.draw_date.date() < expected:
            st.warning('Awaiting a newer result. Automatic checks continue.')
    st.caption('Checked '+timestamp.strftime('%Y-%m-%d %H:%M UTC')+' • checks every five minutes while open')
    st.link_button('Check Atlantic Lottery results', OFFICIAL)

latest_result()

if menu.startswith(('1','2')):
    try:
        df=history()
        if df.empty: raise ValueError('Empty history')
        st.caption(f'Historical archive through {df.draw_date.max().date()}')
        if menu.startswith('1'):
            years=sorted(df.draw_date.dt.year.unique(),reverse=True)
            year=st.selectbox('Choose year',years)
            rows=df[df.draw_date.dt.year==year].sort_values('draw_date',ascending=False)
        else: rows=df.sort_values('draw_date',ascending=False).head(6)
        st.caption('Gold: winning numbers • Purple: bonus')
        for _,r in rows.iterrows():
            st.write(r.draw_date.strftime('%B %d, %Y')); balls([r[c] for c in NUM_COLS],r.bonus)
    except Exception: st.warning('Historical archive unavailable. Please check official results.')
    st.link_button('Official results / MAXMILLIONS / MAXPLUS',OFFICIAL)
    st.caption('Additional prize combinations are not yet imported.')
elif menu.startswith('3'):
    entries = book()
    st.subheader('Four selections · '+upcoming.strftime('%B %d, %Y'))
    entry = entries.get(str(upcoming))
    if entry:
        lines = entry['lines']
        st.caption('Saved before the draw • History through '+entry['through'])
    else:
        try:
            lines = generate(history(), upcoming)
            st.caption('Preview based on the latest history • awaiting scheduled save')
        except ValueError:
            lines = []
            st.info('Waiting for the preceding result before generating the next four lines.')
    for index, line in enumerate(lines, 1):
        st.write(f'**Line {index}**')
        balls(line, suggested=True)
    st.caption('28 different numbers across four lines, mixed by frequency in 7/52 draws. Each valid combination has the same jackpot odds.')
    if archive is not None:
        latest = archive.iloc[-1]
        previous = entries.get(str(latest.draw_date.date()))
        st.subheader('Last draw comparison · '+latest.draw_date.strftime('%B %d, %Y'))
        if previous:
            st.caption(previous.get('source', 'Saved before the draw'))
            for index, line in enumerate(previous['lines'], 1):
                hits, bonus = compare(line, latest)
                matched = ', '.join(f'{n:02d}' for n in hits) or 'none'
                st.write(f"**Line {index} · {len(hits)}/7** • Matches {matched} • Bonus {'yes' if bonus else 'no'}")
                balls(line, suggested=True)
        else:
            st.info('No saved selections for this draw.')
elif menu.startswith('5'):
    st.subheader('Hot & cold numbers')
    period=st.selectbox('Choose a period',['Current 1–52 format','Last 6 draws','Last 30 draws','Last 100 draws','All available history'])
    try:
        df=history().sort_values('draw_date')
        if period.startswith('Current'): df=df[df.ball_pool==52]
        elif period.startswith('Last'): df=df.tail(int(period.split()[1]))
        if df.empty: raise ValueError('No draws')
        stats=frequency_stats(df)
        mixed=df.ball_pool.nunique()>1
        key='ratio' if mixed else 'count'
        st.caption(f'{len(df)} recorded draws • {df.draw_date.min().date()} to {df.draw_date.max().date()} • main numbers only, excluding bonus.')
        if mixed: st.caption('Ranked by observed appearances relative to expected appearances, adjusting for changing number pools.')
        def show_group(title,items,color):
            st.markdown(f'<h3 style="color:{color}!important">{title}</h3>',unsafe_allow_html=True)
            for r in items:
                st.markdown(f'<div style="display:flex;align-items:center;gap:12px;background:white;border-radius:12px;padding:8px;margin:5px 0"><span class="ball" style="background:{color};color:white">{r["number"]:02d}</span><span>{r["count"]} appearances / {r["eligible"]} eligible draws</span></div>',unsafe_allow_html=True)
        show_group('Most repeated',sorted(stats,key=lambda r:(-r[key],r['number']))[:10],'#b54708')
        show_group('Least repeated',sorted(stats,key=lambda r:(r[key],r['number']))[:10],'#176b9c')
        st.caption('Ties are ordered by number. Numbers never eligible in this period are excluded.')
        st.subheader('Find a number')
        n=st.selectbox('Choose a number',list(range(1,53)))
        r=next((r for r in stats if r['number']==n),None)
        if r is None: st.info('This number was not eligible during this period.')
        else:
            st.write(f'Appearances: **{r["count"]}** of {r["eligible"]} eligible draws ({r["rate"]:.1%})')
            st.write('Last appearance in period: '+(str(r['last'].date()) if r['last'] is not None else 'None'))
            st.write(f'Eligible draws since last appearance: {r["gap"]}' if r['count'] else f'No appearance in {r["eligible"]} eligible draws.')
        st.caption('Past frequency does not increase or decrease the chance of a number appearing in the next fair draw.')
    except Exception:
        st.warning('Historical archive unavailable for this period.')
else:
    st.subheader('Choose your seven numbers')
    if 'picked_numbers' not in st.session_state:
        st.session_state.picked_numbers = []
    def toggle_number(n):
        selected = st.session_state.picked_numbers
        if n in selected:
            selected.remove(n)
        elif len(selected) < 7:
            selected.append(n)
    def clear_numbers():
        st.session_state.picked_numbers = []
    picked = st.session_state.picked_numbers
    st.write(f'**{len(picked)} of 7 selected**')
    st.caption('Tap a number to select or remove it. Purple numbers are selected.')
    st.markdown("""<style>
    [data-testid="stHorizontalBlock"] {flex-wrap:nowrap!important;gap:5px!important}
    [data-testid="stHorizontalBlock"] > div {min-width:0!important;flex:1 1 0!important;width:0!important}
    [data-testid="stHorizontalBlock"] button {padding:4px!important;min-height:42px!important;background:#e8e3ef!important;color:#302050!important} [data-testid="stHorizontalBlock"] button p {color:#302050!important} [data-testid="stHorizontalBlock"] button[kind="primary"] p {color:white!important}
    [data-testid="stHorizontalBlock"] button[kind="primary"] {background:#7036b4!important}
    </style>""", unsafe_allow_html=True)
    for start in range(1,53,6):
        cols = st.columns(6)
        for col,n in zip(cols,range(start,min(start+6,53))):
            col.button(f'{n:02d}', key=f'pick_{n}', type='primary' if n in picked else 'secondary', disabled=len(picked)==7 and n not in picked, on_click=toggle_number, args=(n,))
    st.button('Clear selection', on_click=clear_numbers)

    if len(picked)==7:
        balls(sorted(picked),suggested=True)
        total=comb(52,7)
        st.metric('Jackpot probability',f'1 in {total:,}')
        st.write(f'{100/total:.9f}% per selection')
        try:
            df=history().sort_values('draw_date')
            df=df[(df.ball_pool==52) & (df.draw_date.dt.date<upcoming)]
            draws=df[NUM_COLS].astype(int).values.tolist()
            score=historical_rating(picked,draws)
            if score is None:
                st.info('Not enough current-format history to calculate a rating.')
            else:
                color,label=next((c,l) for threshold,c,l in [(80,'#08765d','Very high'),(60,'#2457ad','High'),(40,'#806000','Moderate'),(20,'#a64b12','Low'),(0,'#a32b49','Very low')] if score>=threshold)
                st.markdown(f'<div style="background:white;border:2px solid {color};border-radius:16px;padding:18px"><strong style="color:{color};font-size:26px">{score}/100</strong><br>Historical similarity: {label}</div>',unsafe_allow_html=True)
                st.caption(f'Based on {len(draws)} current-format draws through {df.draw_date.max().date()}. Experimental descriptive score, not a winning probability or validated prediction.')
        except Exception:
            st.warning('Historical rating unavailable. Actual jackpot odds are unchanged.')
        st.caption('Main draw jackpot only, not overall prize odds.')
    else: st.caption('Select seven numbers to see your odds.')
st.caption('Independent tool. No ticket purchases. Historical results do not predict future draws.')
