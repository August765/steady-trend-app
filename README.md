# Steady Trend Multi-Asset Portfolio: interactive backtest

Optional application for the 2270 Financial Modeling group assignment (Nova SBE), Moodle group **CG**.

**Live app:** https://steady-trend-cg.streamlit.app · **Source code:** https://github.com/August765/steady-trend-app

Each month the portfolio holds an equal share (1/n) in each chosen ETF whose month-end price is above its
moving average. The share of any asset in a downtrend is held in 3-month US T-bills. The app compares the
strategy with three benchmarks: 1/n of the same ETFs (always invested), a balanced 40% SPY / 60% AGG
portfolio, and the S&P 500 (SPY).

## What the user can change

| Assumption | Prospectus value | Range in the app |
|---|---|---|
| Assets | SPY, EFA, IEF, VNQ, DBC | any subset, plus GLD (gold) and LQD (corporate bonds) |
| Moving-average window | 10 months | 2 to 24 months |
| Transaction cost | 10 bp (0.10%) of value traded | 0 to 100 bp |
| First month of returns | February 2007 | February 2007 to January 2022 |
| Amount invested | 10,000 USD | any amount (only changes the dollar figures) |

The app shows the cumulative performance against the benchmarks (all starting at 1), the annualised return,
volatility, Sharpe ratio, alpha (with t-statistic), beta, information ratio, tracking error and maximum
drawdown, drawdowns and stress-period returns, the monthly allocation and the signal for the next month.
"Reset to prospectus settings" restores the values used in the prospectus.

## Consistency with the notebook

`strategy.py` contains the same functions as the group notebook (`target_weights`, `backtest`,
`performance`, `max_drawdown`, `cumulative`, `drawdown_series`) and the same assumptions
(sample February 2007 – October 2026, T-bill yield lagged one month, 0.10% cost per unit traded).
With the prospectus settings the app reproduces prospectus Table 1 exactly; `tests/test_strategy.py`
checks this automatically.

## Data

Monthly adjusted closing prices from Yahoo Finance through the `yfinance` API (total returns in USD,
net of ETF fees), and the 13-week T-bill yield `^IRX`. Downloads are cached for 12 hours.
Yahoo Finance often rate-limits shared cloud servers. If the live download fails within about 30 seconds,
the app uses `data/prices_monthly.csv`, a saved copy of the same download, and says so in the sidebar.

## Run locally

Requires Python 3.12.

```bash
pip install -r requirements.txt
streamlit run app.py
```

or, with [uv](https://docs.astral.sh/uv/):

```bash
uv run --no-project --python 3.12 --with-requirements requirements.txt streamlit run app.py
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests check that the default settings reproduce the prospectus numbers, that the signal never uses
future prices (no look-ahead), that weights stay between 0 and 1, and two limiting cases
(all assets rising gives the 1/n portfolio; all assets falling gives the T-bill return).

## Files

```
app.py                 Streamlit screens (inputs, charts, tables)
strategy.py            data download, strategy rule, backtest and performance measures
tests/test_strategy.py automatic checks
data/prices_monthly.csv saved copy of the Yahoo Finance data (fallback and tests)
update_snapshot.py     refreshes the saved copy
requirements.txt       pinned packages for Streamlit Community Cloud
.streamlit/config.toml theme
```

## Disclaimer and AI use

Backtested, hypothetical results. Past performance does not guarantee future results. Educational project,
not investment advice.

The app code was written with the help of Claude Code (Anthropic), as allowed for the optional application.
The group checked it by comparing its output with the notebook (automatic tests and manual comparison
of Tables 1 and 6).
