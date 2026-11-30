"""Steady Trend Multi-Asset Portfolio: interactive backtest (Streamlit).

Screens only. All calculations come from strategy.py, which uses the same formulas as the notebook.
Run locally:  streamlit run app.py
"""
import altair as alt
import pandas as pd
import streamlit as st

import strategy as s

st.set_page_config(page_title='Steady Trend Portfolio', page_icon='📈', layout='wide')

COLORS = {'Steady Trend (net)': '#1f4e79', '1/n same ETFs': '#e3a857',
          'Balanced 40/60': '#7fb77e', 'S&P 500 (SPY)': '#9a9a9a'}
DEFAULTS = {'assets': s.CORE_TICKERS, 'sma': s.SMA_MONTHS, 'cost_bp': 10,
            'start': pd.Timestamp(s.START), 'amount': 10_000}


# ------------------------------------------------------------------ data (cached for 12 hours)
@st.cache_data(ttl=12 * 3600, show_spinner='Downloading prices from Yahoo Finance...')
def get_data():
    try:
        return s.download_prices(), 'live'
    except Exception as err:                       # Yahoo down or rate-limited
        return s.load_snapshot(), f'snapshot ({err})'


@st.cache_data(show_spinner=False)
def get_results(raw, assets, sma, tc, start):
    return s.run_strategy(raw, tickers=list(assets), sma_months=sma, tc=tc, start=start)


def reset_to_prospectus():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)

raw, source = get_data()

# ------------------------------------------------------------------ sidebar: assumptions
with st.sidebar:
    st.header('Assumptions')
    assets = st.multiselect('Assets (equal weight 1/n each)', s.CORE_TICKERS + s.EXTRA_TICKERS,
                            key='assets', format_func=lambda t: f'{t} – {s.NAMES[t]}',
                            help='Each chosen ETF gets 1/n of the portfolio when it is in an uptrend.')
    sma = st.slider('Moving-average window (months)', 2, 24, key='sma',
                    help='An asset is held only if its month-end price is above this average.')
    cost_bp = st.slider('Transaction cost (basis points of value traded)', 0, 100, step=5, key='cost_bp',
                        help='10 bp = 0.10%, the prospectus base case.')
    months = pd.date_range('2007-02-01', '2022-01-01', freq='MS')
    start = st.select_slider('First month of returns', options=list(months), key='start',
                             format_func=lambda d: d.strftime('%b %Y'))
    amount = st.number_input('Amount invested (USD)', 1_000, 10_000_000, step=1_000, key='amount')
    st.button('Reset to prospectus settings', on_click=reset_to_prospectus, width='stretch')
    st.divider()
    if source == 'live':
        st.caption(f'Data: Yahoo Finance (yfinance API), monthly, adjusted for dividends. '
                   f'Last month: {raw.index[-1]:%b %Y}.')
    else:
        st.warning('Yahoo Finance did not respond, so the app uses a saved copy of the same data '
                   f'(last month {raw.index[-1]:%b %Y}). Reason: {source}')

st.title('Steady Trend Multi-Asset Portfolio')
st.caption('Each month, hold 1/n in every ETF whose price is above its moving average; '
           'the share of assets in a downtrend sits in 3-month T-bills. '
           'Backtested, hypothetical results. Educational project, not investment advice.')

if not assets:
    st.error('Choose at least one asset in the sidebar.')
    st.stop()

try:
    res = get_results(raw, tuple(assets), sma, cost_bp / 10_000, start)
except ValueError as err:
    st.error(str(err))
    st.stop()

net, ew, bal, spy, RF = res['net'], res['ew'], res['bal'], res['spy'], res['RF']
series = {'Steady Trend (net)': net, '1/n same ETFs': ew, 'Balanced 40/60': bal, 'S&P 500 (SPY)': spy}
perf = pd.DataFrame({name: s.performance(r, r, RF) for name, r in series.items()})
period = f"{res['R'].index[0]:%b %Y} – {res['R'].index[-1]:%b %Y} ({len(net)} months)"
is_default = (list(assets) == s.CORE_TICKERS and sma == s.SMA_MONTHS and cost_bp == 10
              and start == pd.Timestamp(s.START))

# ------------------------------------------------------------------ headline numbers
c1, c2, c3, c4, c5 = st.columns(5)
pS, pB = perf['Steady Trend (net)'], perf['Balanced 40/60']
c1.metric('Annualised return', f"{pS['Annualised average return']:.2%}",
          f"{(pS['Annualised average return'] - pB['Annualised average return']) * 100:+.2f} pp vs 40/60")
c2.metric('Volatility', f"{pS['Annualised volatility']:.2%}",
          f"{(pS['Annualised volatility'] - pB['Annualised volatility']) * 100:+.2f} pp vs 40/60",
          delta_color='inverse')
c3.metric('Sharpe ratio', f"{pS['Sharpe ratio']:.2f}",
          f"{pS['Sharpe ratio'] - pB['Sharpe ratio']:+.2f} vs 40/60")
c4.metric('Maximum drawdown', f"{pS['Maximum drawdown']:.1%}",
          f"{(pS['Maximum drawdown'] - pB['Maximum drawdown']) * 100:+.1f} pp vs 40/60")
c5.metric(f'{amount:,.0f} USD became', f"{amount * pS['Final value of 1 USD']:,.0f} USD",
          f"40/60: {amount * pB['Final value of 1 USD']:,.0f} USD", delta_color='off')
st.caption(f'Sample: {period}. Strategy net of costs; benchmarks without costs. '
           + ('These are the prospectus settings, so the numbers match Table 1.' if is_default
              else 'Settings differ from the prospectus.'))

tab_perf, tab_dd, tab_hold, tab_method = st.tabs(
    ['Performance', 'Drawdowns and stress periods', 'Holdings and current signal', 'Method'])


def fmt_table(t, pct_rows):
    out = t.copy().astype(object)
    for row in t.index:
        for col in t.columns:
            v = t.loc[row, col]
            out.loc[row, col] = '–' if pd.isna(v) else (f'{v:.2%}' if row in pct_rows else f'{v:.2f}')
    return out


def line_chart(df, y_title, y_format, log=False):
    long = df.reset_index(names='Date').melt('Date', var_name='Portfolio', value_name='v')
    return alt.Chart(long).mark_line().encode(
        x=alt.X('Date:T', title=None),
        y=alt.Y('v:Q', title=y_title, axis=alt.Axis(format=y_format),
                scale=alt.Scale(type='log') if log else alt.Scale()),
        color=alt.Color('Portfolio:N', scale=alt.Scale(domain=list(COLORS), range=list(COLORS.values())),
                        legend=alt.Legend(orient='bottom', title=None)),
        strokeWidth=alt.condition(alt.datum.Portfolio == 'Steady Trend (net)', alt.value(2.6), alt.value(1.5)),
        tooltip=[alt.Tooltip('Date:T', format='%b %Y'), 'Portfolio:N', alt.Tooltip('v:Q', format=y_format)],
    ).properties(height=380).interactive(bind_y=False)


# ------------------------------------------------------------------ tab 1: performance
with tab_perf:
    log = st.toggle('Log scale', value=False)
    cum = pd.DataFrame({k: s.cumulative(r) for k, r in series.items()})
    st.subheader('Growth of 1 USD (all series start at 1)')
    st.altair_chart(line_chart(cum, 'Value of 1 USD', '.2f', log), width='stretch')

    st.subheader('Return and risk')
    rows = ['Annualised average return', 'Annualised volatility', 'Sharpe ratio',
            'Maximum drawdown', 'Final value of 1 USD']
    st.dataframe(fmt_table(perf.loc[rows], ['Annualised average return', 'Annualised volatility',
                                            'Maximum drawdown']), width='stretch')

    st.subheader('Steady Trend measured against each benchmark')
    rel = pd.DataFrame({name: s.performance(net, b, RF) for name, b in series.items()
                        if name != 'Steady Trend (net)'})
    rel_rows = ['Alpha (annualised)', 'Alpha t-statistic', 'Beta', 'Information ratio',
                'Tracking error (annualised)']
    st.dataframe(fmt_table(rel.loc[rel_rows], ['Alpha (annualised)', 'Tracking error (annualised)']),
                 width='stretch')
    st.caption('Alpha and beta: OLS of monthly excess returns on the benchmark\'s excess returns. '
               'Alpha annualised (× 12), beta not annualised. A |t| below 2 means alpha is not '
               'statistically different from zero. Information ratio = E(R − Rb) / σ(R − Rb), annualised.')

    years = len(net) / s.PPY
    t1, t2, t3 = st.columns(3)
    t1.metric('Turnover per year', f"{res['turnover'].sum() / years:.0%}")
    t2.metric('Cost drag per year', f"{cost_bp / 10_000 * res['turnover'].sum() / years:.2%}")
    t3.metric('Average weight in T-bills', f"{res['W_cash'].mean():.0%}")

# ------------------------------------------------------------------ tab 2: drawdowns
with tab_dd:
    dd = pd.DataFrame({k: s.drawdown_series(r) for k, r in series.items()})
    st.subheader('Loss from previous peak')
    st.altair_chart(line_chart(dd, 'Drawdown', '.0%'), width='stretch')
    stress = s.stress_returns(series)
    if len(stress):
        st.subheader('Cumulative return in stress periods')
        st.dataframe(stress.map(lambda v: f'{v:.1%}'), width='stretch')
    else:
        st.info('None of the stress periods lies fully inside the chosen sample.')

# ------------------------------------------------------------------ tab 3: holdings
with tab_hold:
    alloc = pd.concat([res['W'], res['W_cash'].rename('T-bills')], axis=1)
    long = alloc.reset_index(names='Date').melt('Date', var_name='Asset', value_name='Weight')
    order = list(res['W'].columns) + ['T-bills']
    palette = ['#1f4e79', '#4a90c2', '#7fb77e', '#e3a857', '#b55d4c', '#8c6bb1', '#c9a227'][:len(order) - 1]
    st.subheader('Target allocation each month')
    st.altair_chart(alt.Chart(long).mark_area(interpolate='step-after').encode(
        x=alt.X('Date:T', title=None),
        y=alt.Y('Weight:Q', stack='zero', axis=alt.Axis(format='%'), scale=alt.Scale(domain=[0, 1])),
        color=alt.Color('Asset:N', sort=order, scale=alt.Scale(domain=order, range=palette + ['#d9d9d9']),
                        legend=alt.Legend(orient='bottom', title=None)),
        order=alt.Order('order:Q'),
        tooltip=[alt.Tooltip('Date:T', format='%b %Y'), 'Asset:N', alt.Tooltip('Weight:Q', format='.0%')],
    ).transform_calculate(order=f"indexof({order}, datum.Asset)").properties(height=320),
        width='stretch')

    last = res['R'].index[-1]
    nxt = (last + pd.DateOffset(months=1)).strftime('%B %Y')
    st.subheader(f'Signal at the end of {last:%B %Y}: what the rule holds in {nxt}')
    sig = res['next_signal'].copy()
    sig['Weight next month'] = sig['In uptrend'].astype(float) / len(sig)
    st.dataframe(sig.style.format({'Price': '{:.2f}', f'{sma}m average': '{:.2f}',
                                   'Weight next month': '{:.0%}'}), width='stretch')
    st.markdown(f"**T-bills next month: {1 - sig['Weight next month'].sum():.0%}** "
                f"(the share of the assets that are in a downtrend).")

# ------------------------------------------------------------------ tab 4: method
with tab_method:
    st.markdown(f"""
**Data.** Monthly adjusted closing prices from Yahoo Finance through the `yfinance` API
(prices adjusted for splits and distributions, so returns are total returns in USD, net of ETF fees).
Cash earns the 3-month T-bill yield (`^IRX`) observed at the previous month-end.

**Rule.** At the end of month *t−1*, each chosen ETF is compared with its average month-end price over
the last {sma} months. If the price is above the average, the ETF gets 1/n of the portfolio during month *t*;
otherwise that share is held in T-bills. Weights use only prices known at the end of *t−1*.

**Costs.** Turnover = Σ |new target weight − drifted weight| on the ETFs; cost = turnover × cost per unit
traded. Moving money into or out of T-bills is free; benchmarks carry no costs.

**Measures.** Annualised return = 12 × mean monthly return; volatility = √12 × monthly standard deviation;
Sharpe = E(R − Rf) / σ(R − Rf), annualised; alpha and beta from an OLS regression of excess returns;
information ratio = E(R − Rb) / σ(R − Rb), annualised; maximum drawdown = largest fall from a previous peak.

**Benchmarks.** 1/n of the same ETFs (always invested, rebalanced monthly), balanced 40% SPY / 60% AGG
(rebalanced monthly), and the S&P 500 (SPY).

**Consistency with the notebook.** `strategy.py` uses the same functions as the notebook. With the
prospectus settings (SPY, EFA, IEF, VNQ, DBC; 10 months; 10 bp; Feb 2007 – Oct 2026) the app reproduces
prospectus Table 1; the automatic tests in `tests/test_strategy.py` check this.
""")
