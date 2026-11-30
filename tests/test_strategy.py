"""Checks that the app's calculations are correct and consistent with the notebook.

Run with:  pytest
The tests use the saved data snapshot, so they do not depend on Yahoo Finance being online.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import strategy as st  # noqa: E402


@pytest.fixture(scope='module')
def raw():
    return st.load_snapshot()


@pytest.fixture(scope='module')
def base(raw):
    return st.run_strategy(raw)


# ---------------------------------------------------------------- consistency with the prospectus
def test_sample_matches_notebook(base):
    assert base['R'].index[0] == pd.Timestamp('2007-02-01')
    assert base['R'].index[-1] == pd.Timestamp('2026-10-01')
    assert len(base['R']) == 237


def test_reproduces_prospectus_table_1(base):
    """Default settings must give the numbers printed in prospectus Tables 1 and 2."""
    p = st.performance(base['net'], base['ew'], base['RF'])
    assert p['Annualised average return'] == pytest.approx(0.0527, abs=5e-5)
    assert p['Annualised volatility'] == pytest.approx(0.0664, abs=5e-5)
    assert round(p['Sharpe ratio'], 2) == 0.57
    assert p['Maximum drawdown'] == pytest.approx(-0.1137, abs=5e-5)
    assert round(p['Final value of 1 USD'], 2) == 2.71
    assert p['Alpha (annualised)'] == pytest.approx(0.0183, abs=5e-5)
    assert round(p['Alpha t-statistic'], 2) == 1.70
    assert round(p['Beta'], 2) == 0.38
    assert round(p['Information ratio'], 2) == -0.14

    bal = st.performance(base['bal'], base['bal'], base['RF'])
    assert round(bal['Sharpe ratio'], 2) == 0.67
    assert bal['Maximum drawdown'] == pytest.approx(-0.2102, abs=5e-5)
    spy = st.performance(base['spy'], base['spy'], base['RF'])
    assert round(spy['Final value of 1 USD'], 2) == 7.54


def test_turnover_and_cost_match_notebook(base):
    years = len(base['net']) / st.PPY
    assert round(base['turnover'].sum() / years, 2) == 1.94        # 194% per year
    assert round(st.TC * base['turnover'].sum() / years, 4) == 0.0019


# ---------------------------------------------------------------- the rule itself
def test_no_look_ahead(raw):
    """Changing a price at month t must not change the weights held in month t or earlier."""
    prices = raw[st.CORE_TICKERS]
    w = st.target_weights(prices, st.SMA_MONTHS, 5)
    shocked = prices.copy()
    t = pd.Timestamp('2015-06-01')
    shocked.loc[t, 'SPY'] *= 0.5
    w2 = st.target_weights(shocked, st.SMA_MONTHS, 5)
    pd.testing.assert_frame_equal(w.loc[:t], w2.loc[:t])
    assert not w.loc[t:].equals(w2.loc[t:])      # but it does change later weights


def test_weights_between_zero_and_one(base):
    total = base['W'].sum(axis=1)
    assert (total >= 0).all() and (total <= 1 + 1e-12).all()
    assert (base['W_cash'] >= -1e-12).all()


def test_zero_cost_gives_gross_return(base):
    gross, net, _ = st.backtest(base['R'], base['W'], base['RF'], 0.0)
    pd.testing.assert_series_equal(gross, net, check_names=False)


def _toy(prices):
    idx = pd.date_range('2010-01-01', periods=len(prices), freq='MS')
    raw = pd.DataFrame({t: prices for t in st.ALL_TICKERS}, index=idx)
    raw[st.RF_TICKER] = 2.0                         # 2% T-bill yield
    return raw


def test_all_assets_rising_equals_one_over_n():
    """If every asset is always above its average, the strategy is the 1/n portfolio."""
    raw = _toy(100 * 1.01 ** np.arange(60))
    out = st.run_strategy(raw, start='2011-01-01', sma_months=3, tc=0.0)
    np.testing.assert_allclose(out['net'].values, out['ew'].values)


def test_all_assets_falling_earns_t_bills():
    """If every asset is always below its average, the whole portfolio earns the T-bill rate."""
    raw = _toy(100 * 0.99 ** np.arange(60))
    out = st.run_strategy(raw, start='2011-01-01', sma_months=3, tc=0.001)
    np.testing.assert_allclose(out['net'].values, out['RF'].values)
    assert (out['W'] == 0).all().all()


# ---------------------------------------------------------------- extra views used by the app
def test_annual_returns_compound_to_total(base):
    """Compounding the calendar-year returns gives the same final value as Table 1."""
    yearly = st.annual_returns(base['net'])
    assert yearly.index[0] == 2007 and yearly.index[-1] == 2026
    assert (1 + yearly).prod() == pytest.approx((1 + base['net']).prod())


def test_rolling_return_matches_manual(base):
    r = base['net']
    roll = st.rolling_return(r, 12)
    assert roll.iloc[:11].isna().all()
    assert roll.iloc[11] == pytest.approx((1 + r.iloc[:12]).prod() - 1)
    assert roll.min() == pytest.approx(-0.1010, abs=5e-4)   # worst 12 months, prospectus Table 3


def test_monthly_table_has_every_month(base):
    t = st.monthly_table(base['net'])
    assert t.notna().sum().sum() == len(base['net'])
    assert t.loc[2008, 10] == pytest.approx(base['net'].loc['2008-10-01'])


def test_loss_profile_matches_prospectus_table_3(base):
    p = st.loss_profile(base['net'])
    assert round(p['Worst 12-month return'], 3) == -0.101
    assert round(p['Worst single month'], 3) == -0.065
    assert round(p['Share of months more than 10% below peak'], 3) == 0.008
    assert p['Longest time under water (months)'] == 33
    assert st.loss_profile(base['bal'])['Longest time under water (months)'] == 28
