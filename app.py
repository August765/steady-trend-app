"""Steady Trend Multi-Asset Portfolio: interactive backtest (Streamlit).

Screens only. All calculations come from strategy.py (same formulas as the notebook);
all charts come from charts.py. Run locally:  streamlit run app.py
"""
import os

import pandas as pd
import streamlit as st

import charts as ch
import strategy as s

st.set_page_config(page_title='Steady Trend Portfolio', page_icon=':material/trending_up:', layout='wide')

GITHUB_URL = 'https://github.com/August765/steady-trend-app'
FIRST_MONTH, LAST_MONTH = pd.Timestamp(s.START), pd.Timestamp('2026-10-01')
MONTHS = {d.strftime('%b %Y'): d for d in pd.date_range(FIRST_MONTH, LAST_MONTH, freq='MS')}  # label -> date
FULL_PERIOD = (f'{FIRST_MONTH:%b %Y}', f'{LAST_MONTH:%b %Y}')
ALL_ASSETS = s.CORE_TICKERS + s.EXTRA_TICKERS
MD_COLOR = {'SPY': 'blue', 'EFA': 'violet', 'IEF': 'green', 'VNQ': 'orange', 'DBC': 'red',
            'GLD': 'yellow', 'LQD': 'gray'}                     # matches charts.ASSET_COLORS (theme)
DEFAULTS = {**{f'use_{t}': t in s.CORE_TICKERS for t in ALL_ASSETS},
            'sma': s.SMA_MONTHS, 'cost_bp': 10, 'amount': 10_000,
            'compare': 'Balanced 40/60'}

BENCH = {'1/n same ETFs': 'ew', 'Balanced 40/60': 'bal', 'S&P 500 (SPY)': 'spy'}
PCT_ROWS = ['Annualised average return', 'Annualised volatility', 'Alpha (annualised)',
            'Tracking error (annualised)', 'Maximum drawdown']
HIGHER_IS_BETTER = {'Annualised average return': True, 'Annualised volatility': False, 'Sharpe ratio': True,
                    'Maximum drawdown': True, 'Final value of 1 USD': True}
GOOD_BG, BAD_BG = 'background-color: rgba(62,158,98,0.20)', 'background-color: rgba(217,83,79,0.18)'


# ------------------------------------------------------------------ data and results (cached)
@st.cache_data(ttl=12 * 3600, show_spinner='Downloading prices from Yahoo Finance...')
def get_data():
    if os.environ.get('STEADY_TREND_OFFLINE'):     # used by the automatic tests: no internet needed
        return s.load_snapshot(), 'snapshot (offline test mode)'
    try:
        return s.download_prices(), 'live'
    except Exception as err:                       # Yahoo down or rate-limited
        return s.load_snapshot(), f'snapshot ({err})'


@st.cache_data(show_spinner=False)
def get_results(raw, assets, sma, tc, start, end):
    return s.run_strategy(raw, tickers=list(assets), sma_months=sma, tc=tc, start=start, end=end)


def reset_to_prospectus():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state.pop('period', None)    # the range slider then returns to its default (full sample)


for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)

raw, source = get_data()


# ------------------------------------------------------------------ sidebar: assumptions
def section(number, title, changed):
    badge = ' :orange-badge[Changed]' if changed else ''
    st.markdown(f'**{number}&nbsp; {title}**{badge}')


with st.sidebar:
    st.markdown('## Assumptions')
    st.caption('Prospectus values are given under each setting. An orange badge marks what you changed.')

    assets = [t for t in ALL_ASSETS if st.session_state[f'use_{t}']]
    with st.container(border=True):
        section('①', 'Portfolio', assets != s.CORE_TICKERS)
        for t in s.CORE_TICKERS:
            st.checkbox(f':{MD_COLOR[t]}[■] **{t}** · {s.NAMES[t]}', key=f'use_{t}')
        st.caption('Optional extra assets (not in the prospectus)')
        for t in s.EXTRA_TICKERS:
            st.checkbox(f':{MD_COLOR[t]}[■] **{t}** · {s.NAMES[t]}', key=f'use_{t}')
        assets = [t for t in ALL_ASSETS if st.session_state[f'use_{t}']]
        if assets:
            st.caption(f'{len(assets)} assets → {1 / len(assets):.0%} each while in an uptrend. '
                       'Prospectus: the five core ETFs, 20% each.')

    with st.container(border=True):
        sma = st.session_state['sma']
        section('②', 'Trend rule', sma != s.SMA_MONTHS)
        sma = st.slider('Moving-average window (months)', 2, 24, key='sma',
                        help='An asset is held only if its month-end price is above this average.')
        st.caption(f'Hold an ETF if its price is above its {sma}-month average. Prospectus: 10 months.')

    with st.container(border=True):
        cost_bp = st.session_state['cost_bp']
        section('③', 'Transaction costs', cost_bp != 10)
        cost_bp = st.slider('Cost per trade (basis points)', 0, 100, step=5, key='cost_bp')
        st.caption(f'{cost_bp} bp = {cost_bp / 100:.2f}% of the value traded. Prospectus: 10 bp.')

    with st.container(border=True):
        section('④', 'Sample period', tuple(st.session_state.get('period', FULL_PERIOD)) != FULL_PERIOD)
        first_lab, last_lab = st.select_slider('First and last month of returns', options=list(MONTHS),
                                               value=FULL_PERIOD, key='period')
        start, end = MONTHS[first_lab], MONTHS[last_lab]
        n_months = len(pd.date_range(start, end, freq='MS'))
        st.caption(f'{n_months} months ({n_months / 12:.1f} years). Prospectus: Feb 2007 – Oct 2026.')

    with st.container(border=True):
        section('⑤', 'Amount invested', False)
        amount = st.number_input('USD', 1_000, 10_000_000, step=1_000, key='amount',
                                 label_visibility='collapsed')
        st.caption('Only changes the dollar figures, not the returns.')

    st.button('Reset to prospectus settings', on_click=reset_to_prospectus, width='stretch',
              icon=':material/restart_alt:')
    if source == 'live':
        st.caption(f':material/cloud_done: Data: Yahoo Finance (yfinance API), monthly, adjusted for '
                   f'dividends. Last month: {raw.index[-1]:%b %Y}.')
    else:
        st.warning('Yahoo Finance did not respond, so the app uses a saved copy of the same data '
                   f'(last month {raw.index[-1]:%b %Y}). Reason: {source}')

# ------------------------------------------------------------------ header
st.markdown('<style>.st-key-kpi_dd [data-testid="stMetricValue"] { color: #E0675F; }'
            '[data-testid="stMetricDelta"] { font-size: 0.85rem; }</style>',
            unsafe_allow_html=True)              # max drawdown is a loss, so its value is always shown in red
st.title('Steady Trend Multi-Asset Portfolio')
st.caption('Each month, hold 1/n in every ETF whose price is above its moving average; the share of assets '
           'in a downtrend sits in 3-month T-bills. Backtested, hypothetical results. '
           'Educational project, not investment advice.')
st.markdown('**How to use:** ① change the assumptions on the left · ② read the key figures and the chart '
            'below · ③ when you change something, a dashed line shows the prospectus rule for comparison.')

if not assets:
    st.error('Choose at least one asset in the sidebar.')
    st.stop()

try:
    res = get_results(raw, tuple(assets), sma, cost_bp / 10_000, start, end)
    # Prospectus rule over exactly the same months as the scenario (a long moving average makes the
    # scenario start later than the chosen first month, so the dates must be taken from `res`)
    base = get_results(raw, tuple(s.CORE_TICKERS), s.SMA_MONTHS, s.TC, res['R'].index[0], res['R'].index[-1])
except ValueError as err:
    st.error(str(err))
    st.stop()

net, RF = res['net'], res['RF']
series = {ch.STRATEGY: net, '1/n same ETFs': res['ew'], 'Balanced 40/60': res['bal'], 'S&P 500 (SPY)': res['spy']}
perf = pd.DataFrame({name: s.performance(r, r, RF) for name, r in series.items()})
rule_changed = assets != s.CORE_TICKERS or sma != s.SMA_MONTHS or cost_bp != 10
period_changed = (start, end) != (FIRST_MONTH, LAST_MONTH)
p_base = s.performance(base['net'], base['net'], base['RF'])
period_txt = f"{res['R'].index[0]:%b %Y} – {res['R'].index[-1]:%b %Y} ({len(net)} months)"

# ------------------------------------------------------------------ scenario banner
if rule_changed or period_changed:
    with st.container(border=True):
        changes = []
        if assets != s.CORE_TICKERS:
            changes.append('assets ' + ', '.join(assets))
        if sma != s.SMA_MONTHS:
            changes.append(f'{sma}-month average')
        if cost_bp != 10:
            changes.append(f'{cost_bp} bp costs')
        if period_changed:
            changes.append(f'period {start:%b %Y} – {end:%b %Y}')
        st.markdown(':orange-badge[:material/tune: Your scenario] ' + ' · '.join(changes))
        if rule_changed:
            pS = perf[ch.STRATEGY]
            parts = []
            for row, name, fmt, mult, unit, up, down in [
                    ('Annualised average return', 'Return', '{:.2%}', 100, ' pp', 'higher', 'lower'),
                    ('Annualised volatility', 'Volatility', '{:.2%}', 100, ' pp', 'higher', 'lower'),
                    ('Sharpe ratio', 'Sharpe', '{:.2f}', 1, '', 'higher', 'lower'),
                    ('Maximum drawdown', 'Max drawdown', '{:.1%}', 100, ' pp', 'smaller loss', 'larger loss')]:
                d = round((pS[row] - p_base[row]) * mult, 2) + 0.0      # + 0.0 turns -0.0 into 0.0
                word = 'unchanged' if d == 0 else f'{abs(d):.2f}{unit} {up if d > 0 else down}'
                parts.append(f'**{name}** {fmt.format(pS[row])} :gray[({word})]')
            st.markdown('Versus the prospectus rule over the same period (dashed line in the charts): '
                        + ' &nbsp;·&nbsp; '.join(parts))
        else:
            st.caption('Only the period differs from the prospectus, so the numbers differ from Table 1 '
                       'because the sample is different, not because the rule is.')

# ------------------------------------------------------------------ key figures (cards)
# Dragging a slider reruns the app many times per second; in an interrupted run the
# benchmark buttons can lose their selection. Fall back to the default instead of crashing.
if st.session_state.get('compare') not in BENCH:
    st.session_state['compare'] = DEFAULTS['compare']
compare = st.segmented_control('Compare Steady Trend with', list(BENCH), key='compare', required=True)
if compare not in BENCH:
    compare = DEFAULTS['compare']
pS, pB = perf[ch.STRATEGY], perf[compare]


def versus(diff, unit, more, less, higher_is_better=True, decimals=2):
    """Difference from the chosen benchmark in plain words, e.g. '1.12 pp below', and the colour of the box:
    green when Steady Trend is better, red when it is worse, grey when they are equal."""
    if round(abs(diff), decimals) == 0:
        return dict(delta='Same as benchmark', delta_color='gray')
    better = (diff > 0) == higher_is_better
    return dict(delta=f'{abs(diff):,.{decimals}f}{unit} {more if diff > 0 else less}',
                delta_color='green' if better else 'red')


card = dict(delta_arrow='off', border=True)
d_ret = (pS['Annualised average return'] - pB['Annualised average return']) * 100
d_vol = (pS['Annualised volatility'] - pB['Annualised volatility']) * 100
d_sr = pS['Sharpe ratio'] - pB['Sharpe ratio']
d_dd = (pS['Maximum drawdown'] - pB['Maximum drawdown']) * 100      # positive = smaller loss
d_usd = amount * (pS['Final value of 1 USD'] - pB['Final value of 1 USD'])
cards = st.columns(5)
cards[0].metric('Return p.a.', f"{pS['Annualised average return']:.2%}", **versus(d_ret, ' pp', 'above', 'below'),
                help='Average yearly return after costs (12 × the average monthly return).', **card)
cards[1].metric('Volatility', f"{pS['Annualised volatility']:.2%}",
                **versus(d_vol, ' pp', 'higher', 'lower', higher_is_better=False),
                help='How much the return moves up and down in a year (√12 × monthly standard deviation). '
                     'Lower means a steadier portfolio, so lower is shown in green.', **card)
cards[2].metric('Sharpe ratio', f"{pS['Sharpe ratio']:.2f}", **versus(d_sr, '', 'higher', 'lower'),
                help='Return above T-bills per unit of risk: E(R − Rf) / σ(R − Rf), annualised. Higher is better.',
                **card)
with cards[3].container(key='kpi_dd'):
    st.metric('Max drawdown', f"{pS['Maximum drawdown']:.1%}",
              **versus(d_dd, ' pp', 'less loss', 'more loss', decimals=1),
              help='The largest fall from a previous peak: the worst loss an investor would have sat through. '
                   'The number is red because it is a loss; the box is green when the loss is smaller than '
                   "the benchmark's.", **card)
usd_box = versus(d_usd, '', 'more', 'less', decimals=0)
if usd_box['delta'] != 'Same as benchmark':                    # write the amount as dollars: '$6,370 less'
    usd_box['delta'] = f"${abs(d_usd):,.0f} {'more' if d_usd > 0 else 'less'}"
cards[4].metric(f'${amount:,.0f} became', f"${amount * pS['Final value of 1 USD']:,.0f}", **usd_box,
                help='What the amount invested in the sidebar would have grown to, after costs.', **card)
st.caption(f'Boxes under each figure: difference from {compare} (green = Steady Trend better, red = worse). '
           f'Sample: {period_txt}. '
           'Strategy net of costs; benchmarks without costs. '
           + ('These are the prospectus settings, so the numbers match Table 1.'
              if not (rule_changed or period_changed) else 'Settings differ from the prospectus.'))


# ------------------------------------------------------------------ table helpers
def styled(table, pct_rows, higher_better, delta_col=None):
    """Format numbers and colour the best (green) and worst (red) value in each row."""
    sty = table.style
    for row in table.index:
        fmt = '{:.2%}' if row in pct_rows else ('{:.0f}' if 'months' in row else '{:.2f}')
        if delta_col is not None:
            sty = sty.format(fmt, subset=pd.IndexSlice[[row], [c for c in table.columns if c != delta_col]],
                             na_rep='–')
            dfmt = '{:+.2%}' if row in pct_rows else '{:+.2f}'
            sty = sty.format(dfmt, subset=pd.IndexSlice[[row], [delta_col]], na_rep='–')
        else:
            sty = sty.format(fmt, subset=pd.IndexSlice[[row], :], na_rep='–')

    def colour(r):
        better = higher_better.get(r.name)
        cols = [c for c in r.index if c != delta_col]
        out = pd.Series('', index=r.index)
        if better is None or r[cols].nunique() < 2:
            return out
        best = r[cols].idxmax() if better else r[cols].idxmin()
        worst = r[cols].idxmin() if better else r[cols].idxmax()
        out[best], out[worst] = GOOD_BG, BAD_BG
        if delta_col is not None and pd.notna(r[delta_col]) and abs(r[delta_col]) > 1e-12:
            good = (r[delta_col] > 0) == better
            out[delta_col] = 'color: #3E9E62; font-weight: 600' if good else 'color: #D9534F; font-weight: 600'
        return out
    return sty.apply(colour, axis=1)


def sign_colour(table, rows):
    """Colour selected rows green when positive and red when negative (alpha, information ratio)."""
    def colour(r):
        if r.name not in rows:
            return pd.Series('', index=r.index)
        return r.map(lambda v: '' if pd.isna(v) else ('color: #3E9E62; font-weight: 600' if v > 0
                                                      else 'color: #D9534F; font-weight: 600'))
    return colour


tab_perf, tab_dd, tab_ret, tab_hold, tab_method = st.tabs([
    ':material/show_chart: Performance', ':material/trending_down: Losses and crises',
    ':material/calendar_month: Returns by year', ':material/donut_large: Holdings',
    ':material/menu_book: Method'])
STRESS_NOTE = ('Shaded areas: stress periods from prospectus Table 3 (financial crisis 2008, COVID crash 2020, '
               'inflation shock 2022). Hover over a shaded area for the exact months.')

# ------------------------------------------------------------------ tab 1: performance
with tab_perf:
    c1, c2, _ = st.columns([1, 1.5, 2.5])
    log = c1.toggle('Log scale', value=False)
    show_stress = c2.toggle('Show stress periods', value=True)
    cum = pd.DataFrame({k: s.cumulative(r) for k, r in series.items()})
    if rule_changed:
        cum.insert(1, ch.PROSPECTUS, s.cumulative(base['net']))
    st.subheader('Growth of 1 USD')
    st.caption('What 1 USD invested at the start would be worth. Hover to see every portfolio in the same '
               'month; click a legend entry to highlight it. ' + (STRESS_NOTE if show_stress else ''))
    st.altair_chart(ch.line_chart(cum, 'Value of 1 USD', '.2f', log=log, stress=show_stress, end_labels=True),
                    width='stretch')

    st.subheader('Return and risk')
    rows = list(HIGHER_IS_BETTER)
    tbl = perf.loc[rows].copy()
    delta_col = None
    if rule_changed:
        delta_col = 'Change vs prospectus rule'
        tbl.insert(1, delta_col, tbl[ch.STRATEGY] - p_base[rows])
    st.dataframe(styled(tbl, PCT_ROWS, HIGHER_IS_BETTER, delta_col), width='stretch')
    st.caption('Green = best and red = worst in each row. For volatility lower is better; for maximum '
               'drawdown the smallest loss is best.')

    st.subheader('Steady Trend measured against each benchmark')
    rel = pd.DataFrame({name: s.performance(net, b, RF) for name, b in series.items() if name != ch.STRATEGY})
    rel_rows = ['Alpha (annualised)', 'Alpha t-statistic', 'Beta', 'Information ratio',
                'Tracking error (annualised)']
    rel = rel.loc[rel_rows]
    rel_sty = rel.style.apply(sign_colour(rel, ['Alpha (annualised)', 'Information ratio']), axis=1)
    for row in rel_rows:
        rel_sty = rel_sty.format('{:.2%}' if row in PCT_ROWS else '{:.2f}', subset=pd.IndexSlice[[row], :])
    st.dataframe(rel_sty, width='stretch')
    st.caption("Alpha and beta: OLS of monthly excess returns on the benchmark's excess returns. "
               'Alpha annualised (× 12), beta not annualised. A |t| below 2 means alpha is not '
               'statistically different from zero. Information ratio = E(R − Rb) / σ(R − Rb), annualised.')

    st.subheader('Trading and costs')
    years = len(net) / s.PPY
    turnover_pa = res['turnover'].sum() / years
    switches = int((res['W'].diff().abs() > 0).sum().sum())     # an ETF moved into or out of the portfolio
    t1, t2, t3 = st.columns(3)
    t1.metric('ETF trading per year (turnover)', f"{turnover_pa:.0%}", border=True,
              help='Each month: sum over the ETFs of |new target weight − weight after prices moved|. '
                   'Moving money into or out of T-bills is not counted (assumed free).')
    t2.metric('Trading cost per year', f"{cost_bp / 10_000 * turnover_pa:.2%}", border=True,
              help='Turnover × cost per trade. Already deducted from the strategy returns.')
    t3.metric('Average share in T-bills', f"{res['W_cash'].mean():.0%}", border=True)
    st.caption(f'Turnover = how much of the portfolio is bought or sold in ETFs per year. Here the rule '
               f'switched an ETF in or out {switches} times in {years:.1f} years ({switches / years:.1f} a year), '
               f'and each switch moves {1 / len(assets):.0%} of the portfolio: {switches / years / len(assets):.0%} '
               f'a year. Small monthly trades back to equal weights make up the rest of the {turnover_pa:.0%}. '
               f'Trading cost = {turnover_pa:.0%} × {cost_bp / 100:.2f}% = {cost_bp / 10_000 * turnover_pa:.2%} a year.')

# ------------------------------------------------------------------ tab 2: drawdowns
with tab_dd:
    dd = pd.DataFrame({k: s.drawdown_series(r) for k, r in series.items()})
    if rule_changed:
        dd.insert(1, ch.PROSPECTUS, s.drawdown_series(base['net']))
    st.subheader('Loss from previous peak (drawdown)')
    st.caption('How far each portfolio was below its highest value so far. ' + STRESS_NOTE)
    st.altair_chart(ch.line_chart(dd, 'Drawdown', '.0%', stress=True), width='stretch')

    stress = s.stress_returns(series)
    if len(stress):
        st.subheader('Cumulative return in stress periods')
        st.dataframe(styled(stress, list(stress.index), {r: True for r in stress.index}), width='stretch')
    else:
        st.info('None of the stress periods lies fully inside the chosen sample.')

    st.subheader('Loss experience')
    losses = pd.DataFrame({k: s.loss_profile(r) for k, r in series.items()})
    loss_better = {'Worst 12-month return': True, 'Worst single month': True,
                   'Share of months more than 10% below peak': False, 'Longest time under water (months)': False}
    st.dataframe(styled(losses, ['Worst 12-month return', 'Worst single month',
                                 'Share of months more than 10% below peak'], loss_better), width='stretch')
    st.caption('As prospectus Table 3. Green = smallest loss and red = largest loss in each row.')

# ------------------------------------------------------------------ tab 3: returns by period
with tab_ret:
    yearly = pd.DataFrame({k: s.annual_returns(r) for k, r in series.items()})
    first, last = net.index[0], net.index[-1]
    partial = {y for y, m in [(first.year, first.month != 1), (last.year, last.month != 12)] if m}
    st.subheader('Return in each calendar year')
    st.altair_chart(ch.annual_bars(yearly, partial), width='stretch')
    if partial:
        st.caption('* Partial year: the sample starts or ends during that year.')

    st.subheader('Rolling 12-month return')
    st.caption('Compounded return over the previous 12 months, for every month. '
               'Shows how steady each portfolio was through time. ' + STRESS_NOTE)
    rolling = pd.DataFrame({k: s.rolling_return(r) for k, r in series.items()}).dropna()
    st.altair_chart(ch.line_chart(rolling, '12-month return', '.0%', stress=True), width='stretch')

    st.subheader('Monthly returns of Steady Trend')
    st.altair_chart(ch.monthly_heatmap(s.monthly_table(net)), width='stretch')

# ------------------------------------------------------------------ tab 4: holdings
with tab_hold:
    alloc = pd.concat([res['W'], res['W_cash'].rename('T-bills')], axis=1)
    st.subheader('Target allocation each month')
    st.caption('Grey is the share held in T-bills. Click a legend entry to highlight one asset.')
    st.altair_chart(ch.allocation_area(alloc), width='stretch')

    last_m = res['R'].index[-1]
    nxt = (last_m + pd.DateOffset(months=1)).strftime('%B %Y')
    st.subheader(f'Signal at the end of {last_m:%B %Y}: what the rule holds in {nxt}')
    sig = res['next_signal'].copy()
    sig['Weight next month'] = sig['In uptrend'].astype(float) / len(sig)
    sig['Distance from average'] = sig['Price'] / sig[f'{sma}m average'] - 1
    sig.index = [f'{t} · {s.NAMES[t]}' for t in sig.index]
    sig_sty = (sig.style
               .format({'Price': '{:.2f}', f'{sma}m average': '{:.2f}', 'Weight next month': '{:.0%}',
                        'Distance from average': '{:+.1%}'})
               .map(lambda v: 'color: #3E9E62; font-weight: 600' if v > 0 else 'color: #D9534F; font-weight: 600',
                    subset=['Distance from average']))
    st.dataframe(sig_sty, width='stretch',
                 column_config={'In uptrend': st.column_config.CheckboxColumn('In uptrend')})
    st.markdown(f"**T-bills next month: {1 - sig['Weight next month'].sum():.0%}** "
                '(the share of the assets that are in a downtrend).')

# ------------------------------------------------------------------ tab 5: method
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

**Your scenario.** When you change the assets, window or costs, the dashed line and the
"Change vs prospectus rule" column show the prospectus rule (five ETFs, 10 months, 10 bp) over the
same period, so the effect of your change can be read directly.

**Consistency with the notebook.** `strategy.py` uses the same functions as the notebook. With the
prospectus settings (SPY, EFA, IEF, VNQ, DBC; 10 months; 10 bp; Feb 2007 – Oct 2026) the app reproduces
prospectus Tables 1 and 3; the automatic tests in `tests/test_strategy.py` check this.
Source code: [{GITHUB_URL}]({GITHUB_URL}).
""")

st.divider()
st.caption(f'Steady Trend Multi-Asset Portfolio · 2270 Financial Modeling, Nova SBE, group CG · '
           f'[Source code]({GITHUB_URL}) · Backtested, hypothetical results. Past performance does not '
           'guarantee future results. Not investment advice.')
