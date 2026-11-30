"""Steady Trend: data, strategy rule, backtest and performance measures.

This file holds the calculations used by the Streamlit app (app.py). The functions
`target_weights`, `backtest`, `max_drawdown`, `performance`, `cumulative` and
`drawdown_series` are the same as in the group notebook (Steady_Trend_notebook, v7),
so the app reproduces the prospectus numbers with the default settings.
tests/test_strategy.py checks this.
"""
from pathlib import Path
import time

import numpy as np
import pandas as pd
import statsmodels.api as sm

# ============================== ASSUMPTIONS (same as the notebook) ==============================
CORE_TICKERS = ['SPY', 'EFA', 'IEF', 'VNQ', 'DBC']   # the five ETFs in the prospectus
EXTRA_TICKERS = ['GLD', 'LQD']                       # optional extra assets the user can add in the app
NAMES = {'SPY': 'US equities (S&P 500)', 'EFA': 'Developed intl. equities (MSCI EAFE)',
         'IEF': 'US Treasuries 7-10y', 'VNQ': 'US real estate (REITs)',
         'DBC': 'Commodities (DBIQ index)', 'GLD': 'Gold', 'LQD': 'US investment-grade corporate bonds'}
RF_TICKER = '^IRX'           # 13-week US T-bill yield, annual %, used as cash return
BOND_TICKER = 'AGG'          # US aggregate bonds, used only for the balanced benchmark
BAL_EQUITY = 0.40            # balanced benchmark: 40% SPY / 60% AGG

DATA_START = '2006-01-01'    # download start: leaves room for the moving average
START = '2007-02-01'         # first month of strategy returns
END = '2026-11-01'           # download end: last complete month is October 2026

SMA_MONTHS = 10              # trend filter window
TC = 0.001                   # 0.10% of value traded
PPY = 12                     # periods per year (monthly data)
# ===============================================================================================

ALL_TICKERS = CORE_TICKERS + EXTRA_TICKERS + [BOND_TICKER, RF_TICKER]
SNAPSHOT_PATH = Path(__file__).parent / 'data' / 'prices_monthly.csv'


# ------------------------------------------------------------------ data
def _clean_index(df):
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df


def download_prices(tickers=ALL_TICKERS, start=DATA_START, end=END, retries=2, pause=2.0,
                    time_budget=25.0):
    """Monthly adjusted close prices from Yahoo Finance (yfinance), one column per ticker.

    Yahoo sometimes returns empty series when many requests arrive at once (rate limit).
    We therefore try one batch download first, then retry each missing ticker on its own,
    but give up after `time_budget` seconds so a visitor never waits minutes.
    Raises RuntimeError if a ticker is still missing, so the app never runs on half the data.
    """
    import yfinance as yf

    deadline = time.monotonic() + time_budget
    try:
        raw = yf.download(tickers, start=start, end=end, interval='1mo',
                          auto_adjust=True, progress=False, timeout=10)['Close']
        raw = _clean_index(raw.copy())
    except Exception:
        raw = pd.DataFrame()

    for t in tickers:
        if t in raw.columns and raw[t].notna().sum() > 0:
            continue
        for _ in range(retries):
            if time.monotonic() > deadline:
                break
            time.sleep(pause)
            try:
                hist = yf.Ticker(t).history(start=start, end=end, interval='1mo',
                                            auto_adjust=True, timeout=10)
            except Exception:
                continue
            if len(hist):
                raw[t] = _clean_index(hist[['Close']])['Close']
                break

    missing = [t for t in tickers if t not in raw.columns or raw[t].notna().sum() == 0]
    if missing:
        raise RuntimeError(f'Yahoo Finance returned no data for: {", ".join(missing)}')
    return raw[tickers].sort_index()


def load_snapshot(path=SNAPSHOT_PATH):
    """Saved copy of the same Yahoo Finance download, used only if the live download fails."""
    return pd.read_csv(path, index_col=0, parse_dates=True)


# ------------------------------------------------------------------ rule and backtest (as in the notebook)
def target_weights(prices, sma_months, n):
    sma = prices.rolling(sma_months).mean()
    in_trend = (prices > sma).astype(float).where(sma.notna())   # 1 = above SMA, 0 = below
    return (in_trend / n).shift(1)                               # decided at t-1, held during t


def backtest(R, W, RF, tc):
    """Monthly backtest with drifting weights, monthly rebalancing and proportional costs."""
    w_cash = 1 - W.sum(axis=1)
    gross = (W * R).sum(axis=1) + w_cash * RF
    turnover = pd.Series(0.0, index=R.index)
    drifted = None
    for i, date in enumerate(R.index):
        target = W.iloc[i].values
        if drifted is not None:
            turnover.iloc[i] = np.abs(target - drifted).sum()
        drifted = target * (1 + R.iloc[i].values) / (1 + gross.iloc[i])
    net = gross - tc * turnover
    return gross.rename('gross'), net.rename('net'), turnover.rename('turnover')


def max_drawdown(r):
    c = (1 + r).cumprod()
    return (c / c.cummax() - 1).min()


def performance(r, b, rf, k=PPY):
    ex, bex = r - rf, b - rf
    reg = sm.OLS(ex, sm.add_constant(bex.rename('bench'))).fit()
    active = r - b
    te = active.std()
    return pd.Series({
        'Annualised average return': k * r.mean(),
        'Annualised volatility': np.sqrt(k) * r.std(),
        'Sharpe ratio': (k * ex.mean()) / (np.sqrt(k) * ex.std()),
        'Alpha (annualised)': k * reg.params['const'],
        'Alpha t-statistic': reg.tvalues['const'],
        'Beta': reg.params['bench'],
        'Information ratio': (k * active.mean()) / (np.sqrt(k) * te) if te > 1e-12 else np.nan,
        'Tracking error (annualised)': np.sqrt(k) * te,
        'Maximum drawdown': max_drawdown(r),
        'Final value of 1 USD': (1 + r).prod(),
    })


def cumulative(r):
    c = (1 + r).cumprod()
    start = c.index[0] - pd.DateOffset(months=1)        # value 1 at the end of the month before
    return pd.concat([pd.Series(1.0, index=[start]), c])


def drawdown_series(r):
    c = cumulative(r)
    return c / c.cummax() - 1


# ------------------------------------------------------------------ one full run (used by the app)
def run_strategy(raw, tickers=CORE_TICKERS, sma_months=SMA_MONTHS, tc=TC, start=START, end=None):
    """Run the strategy and the three benchmarks on the evaluation sample [start, end].

    Same steps as notebook Sections 3 and 4. Returns a dict of monthly series.
    """
    tickers = list(tickers)
    n = len(tickers)
    prices = raw[tickers]
    asset_rets = prices.pct_change()
    irx = raw[RF_TICKER].ffill()            # as notebook v7: a missing T-bill yield uses the previous month
    rf = ((1 + irx / 100) ** (1 / 12) - 1).shift(1).rename('rf')               # known at t-1
    weights = target_weights(prices, sma_months, n)

    sample = pd.concat([asset_rets, rf, weights.add_suffix('_w')], axis=1).loc[start:end].dropna()
    if len(sample) < 24:
        raise ValueError('Fewer than 24 months in the sample. Choose an earlier start date '
                         'or a shorter moving-average window.')
    R = sample[tickers]
    RF = sample['rf']
    W = sample[[t + '_w' for t in tickers]].set_axis(tickers, axis=1)

    gross, net, turnover = backtest(R, W, RF, tc)

    spy = raw['SPY'].pct_change().reindex(R.index).rename('spy')          # S&P 500 benchmark
    ew = (R / n).sum(axis=1).rename('ew')                                # 1/n of the same ETFs
    agg = raw[BOND_TICKER].pct_change().reindex(R.index)
    bal = (BAL_EQUITY * spy + (1 - BAL_EQUITY) * agg).rename('bal')      # balanced 40/60
    if spy.isna().any() or agg.isna().any():
        raise ValueError('Benchmark data missing in the sample.')

    # The signal for the NEXT month (decided at the last month-end in the sample)
    sma = prices.rolling(sma_months).mean()
    last = R.index[-1]
    next_signal = pd.DataFrame({'Price': prices.loc[last], f'{sma_months}m average': sma.loc[last],
                                'In uptrend': prices.loc[last] > sma.loc[last]})

    return {'R': R, 'RF': RF, 'W': W, 'W_cash': 1 - W.sum(axis=1), 'gross': gross, 'net': net,
            'turnover': turnover, 'ew': ew, 'bal': bal, 'spy': spy, 'next_signal': next_signal}


STRESS_PERIODS = {
    'Global financial crisis (Nov 2007 – Feb 2009)': ('2007-11', '2009-02'),
    'COVID crash (Feb – Mar 2020)': ('2020-02', '2020-03'),
    '2022 inflation shock (Jan – Dec 2022)': ('2022-01', '2022-12'),
}


def stress_returns(series):
    """Cumulative return of each series in each stress period (notebook Section 8).
    Periods that fall outside the chosen sample are left out."""
    rows = {}
    for name, (a, b) in STRESS_PERIODS.items():
        first = next(iter(series.values()))
        if first.loc[a:b].empty or first.index[0] > pd.Timestamp(a):
            continue
        rows[name] = {k: (1 + s.loc[a:b]).prod() - 1 for k, s in series.items()}
    return pd.DataFrame(rows).T


# ------------------------------------------------------------------ extra views for the app (not in the notebook)
# These only re-express the same monthly returns; they never change the strategy or its measures.
def annual_returns(r):
    """Compounded return in each calendar year (the first and last year may be partial)."""
    return (1 + r).groupby(r.index.year).prod() - 1


def rolling_return(r, months=12):
    """Compounded return over the last `months` months, for every month (empty for the first ones)."""
    return (1 + r).rolling(months).apply(np.prod, raw=True) - 1


def monthly_table(r):
    """Monthly returns as a table: one row per year, one column per month (Jan ... Dec)."""
    t = pd.DataFrame({'Year': r.index.year, 'Month': r.index.month, 'Return': r.values})
    return t.pivot(index='Year', columns='Month', values='Return')


# ------------------------------------------------------------------ loss experience (as notebook Section 11c)
DEEP_LOSS = -0.10            # a drawdown deeper than this counts as a deep loss


def longest_under_water(r):
    """Longest run of consecutive months below a previous peak."""
    d = drawdown_series(r)
    longest = run = 0
    for v in d.values:
        run = run + 1 if v < 0 else 0
        longest = max(longest, run)
    return longest


def worst_12_months(r):
    """Worst compounded return over any 12 consecutive months."""
    worst = 0.0
    for i in range(12, len(r) + 1):
        ret_12m = (1 + r.iloc[i - 12:i]).prod() - 1
        worst = min(worst, ret_12m)
    return worst


def loss_profile(r):
    d = drawdown_series(r)
    return pd.Series({'Worst 12-month return': worst_12_months(r),
                      'Worst single month': r.min(),
                      f'Share of months more than {-DEEP_LOSS:.0%} below peak': (d < DEEP_LOSS).mean(),
                      'Longest time under water (months)': longest_under_water(r)})
