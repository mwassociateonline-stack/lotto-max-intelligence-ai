# Lotto Max Intelligence AI

A Streamlit dashboard for historical Lotto Max analysis, data validation, candidate-line generation and exploratory walk-forward backtesting.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy to Render
Create a Python web service from this GitHub repository.
- Build command: `pip install -r requirements.txt`
- Start command: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
- Health check path: `/`

## Data
The app downloads `lotto_max_draws.csv` from the Lottizen Canada Lottery Draw History dataset (CC BY 4.0), which documents provincial lottery publications as its source. Verify any result against the official lottery operator. The app validates number ranges, duplicates, ordering and draw-date uniqueness before analysis.

The data format changed:
- Through 2019-05-10: 7/49
- 2019-05-14 through 2026-04-10: 7/50
- From 2026-04-14: 7/52

Historical frequencies do not predict future independent random draws. Every valid combination has the same jackpot probability. This software does not purchase tickets or promise winnings.
