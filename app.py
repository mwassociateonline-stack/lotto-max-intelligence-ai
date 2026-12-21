import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import date
from engine import load_history, validate_history, analyse, generate_lines, backtest

st.set_page_config(page_title="Lotto Max Intelligence AI", page_icon="🎯", layout="wide")
st.title("🎯 LOTTO MAX INTELLIGENCE AI")
st.caption("Historical analysis • Statistical testing • Number generation — not a winning-number prediction system")

DATA = Path("data/lotto_max_draws.csv")
DATA.parent.mkdir(exist_ok=True)
st.sidebar.header("Data")
st.sidebar.write("Historical results are imported from the Lottizen public dataset, which identifies Canadian lottery operators as original sources.")
if st.sidebar.button("Update historical results"):
    try:
        df = load_history(force=True)
        st.sidebar.success(f"Loaded {len(df):,} draws through {df.draw_date.max().date()}.")
    except Exception as e:
        st.sidebar.error(f"Update failed: {e}")
try:
    df = load_history()
except Exception as e:
    st.error(f"Could not load the historical dataset: {e}")
    st.info("Upload a CSV with draw_date, n1…n7, bonus and ball_pool columns.")
    uploaded = st.file_uploader("Upload historical Lotto Max CSV", type="csv")
    if uploaded:
        df = pd.read_csv(uploaded)
        errors = validate_history(df)
        if errors: st.error("\\n".join(errors)); st.stop()
        DATA.parent.mkdir(exist_ok=True)
        df.to_csv(DATA, index=False)
    else:
        st.stop()

errors = validate_history(df)
if errors:
    st.error("Data validation failed: " + "; ".join(errors)); st.stop()

latest = df.iloc[-1]
c1,c2,c3,c4 = st.columns(4)
c1.metric("Historical draws", f"{len(df):,}")
c2.metric("Latest recorded draw", str(latest.draw_date.date()))
c3.metric("Current format draws (7/52)", f"{(df.ball_pool == 52).sum():,}")
c4.metric("Data validation", "Passed")

st.subheader("Historical data")
st.dataframe(df.tail(10).sort_values("draw_date", ascending=False), use_container_width=True, hide_index=True)

st.subheader("Number frequency")
scope = st.radio("Analyse which history?", ["Current 7/52 format only", "All historical formats"], horizontal=True)
hist = df[df.ball_pool == 52] if scope.startswith("Current") else df
freq, pairs, triples, gaps = analyse(hist)
left,right=st.columns([2,1])
with left:
    st.bar_chart(freq.rename("Draw appearances"))
with right:
    st.markdown("**Most frequent numbers**")
    st.write(", ".join(map(str, freq.sort_values(ascending=False).head(10).index.tolist())))
    st.markdown("**Least frequent numbers**")
    st.write(", ".join(map(str, freq.sort_values().head(10).index.tolist())))
    st.caption("Frequency describes past draws only; it does not change future draw probabilities.")

st.subheader("Recurring pairs and triples")
pcol,tcol=st.columns(2)
with pcol:
    st.markdown("**Most common pairs**")
    st.dataframe(pd.DataFrame([{"Pair":f"{a}-{b}","Occurrences":n} for (a,b),n in pairs[:10]]), hide_index=True, use_container_width=True)
with tcol:
    st.markdown("**Most common triples**")
    st.dataframe(pd.DataFrame([{"Triple":f"{a}-{b}-{c}","Occurrences":n} for (a,b,c),n in triples[:10]]), hide_index=True, use_container_width=True)

st.subheader("Candidate selections")
st.warning("Every valid 7-number combination has exactly the same jackpot probability. These are balanced statistical/variety selections, not predictions.")
n_lines = st.selectbox("Number of candidate lines", [4, 8, 12], index=0)
seed = st.number_input("Reproducible generation seed", min_value=0, max_value=99999999, value=22122026)
if st.button("Generate candidate lines", type="primary"):
    lines = generate_lines(freq, n_lines, int(seed))
    st.session_state["lines"] = lines
if "lines" in st.session_state:
    for i,line in enumerate(st.session_state["lines"],1):
        st.markdown(f"**Line {i}:** " + " – ".join(f"{x:02d}" for x in line))

st.subheader("Backtesting")
st.write("Compare a frequency-weighted selection method with random selections on historical draws. Backtesting cannot establish predictive power; use it to detect overfitting.")
if st.button("Run historical backtest"):
    result = backtest(hist, freq, trials=300, seed=42)
    st.dataframe(result, use_container_width=True, hide_index=True)
    st.caption("The backtest is an exploratory comparison. A small historical difference is not evidence that the method can beat a fair random draw.")

st.subheader("Download data")
st.download_button("Download validated historical CSV", df.to_csv(index=False).encode(), "lotto_max_history.csv", "text/csv")
st.caption("Dataset: Lottizen Canada Lottery Draw History (CC BY 4.0), compiled from official provincial lottery publications. Always verify results with WCLC/your provincial lottery operator before relying on them.")
