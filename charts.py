"""Charts for the Steady Trend app (Altair).

Visual code only: every function takes results that strategy.py has already computed
and returns a chart. Nothing here changes a number.
"""
import altair as alt
import numpy as np
import pandas as pd

# One palette that is readable on both a white and a black background.
STRATEGY = 'Steady Trend (net)'
PROSPECTUS = 'Prospectus rule, same period'
SERIES_COLORS = {STRATEGY: '#4A90E2', PROSPECTUS: '#9CC3EE', '1/n same ETFs': '#E3A857',
                 'Balanced 40/60': '#3E9E62', 'S&P 500 (SPY)': '#8C8C8C'}
ASSET_COLORS = {'SPY': '#4A90E2', 'EFA': '#8E6CC9', 'IEF': '#3E9E62', 'VNQ': '#E3A857',
                'DBC': '#E0675F', 'GLD': '#C9A227', 'LQD': '#8A94A3', 'T-bills': '#3A4454'}
# Stress periods from prospectus Table 3: (label on the chart, full name, first month, last month)
STRESS = [('Financial crisis 2008', 'Global financial crisis, Nov 2007 – Feb 2009', '2007-11-01', '2009-02-01'),
          ('COVID crash 2020', 'COVID crash, Feb – Mar 2020', '2020-02-01', '2020-03-01'),
          ('Inflation shock 2022', '2022 inflation shock, Jan – Dec 2022', '2022-01-01', '2022-12-01')]
STRESS_BAND, STRESS_TEXT = '#9AA3AC', '#AAB2BA'          # muted grey: context, not an alarm


def _stress_layer(first, last):
    """Shaded bands behind the chart for the stress periods. A period that is only partly inside the
    chart (for example the financial crisis in a chart that starts in 2008) is drawn for the visible part."""
    rows = []
    for i, (lab, full, a, b) in enumerate(STRESS):
        start, end = max(pd.Timestamp(a), first), min(pd.Timestamp(b) + pd.offsets.MonthEnd(0), last)
        if start < end:
            rows.append({'label': lab, 'name': full, 'start': start, 'end': end, 'dy': 4 + 13 * (i % 2)})
    if not rows:
        return None
    df = pd.DataFrame(rows)
    bands = alt.Chart(df).mark_rect(opacity=0.12, color=STRESS_BAND, clip=True).encode(
        x='start:T', x2='end:T', tooltip=[alt.Tooltip('name:N', title='Stress period')])
    text = alt.Chart(df).mark_text(align='left', baseline='top', dx=3, fontSize=10, color=STRESS_TEXT,
                                   clip=True).encode(x='start:T', y=alt.Y('dy:Q', scale=None, axis=None),
                                                     text='label:N')
    return bands + text


def _spread(values, min_gap):
    """Move end labels apart vertically so they do not overlap."""
    order = np.argsort(values)
    out = np.array(values, dtype=float)
    for k in range(1, len(order)):
        lo, hi = order[k - 1], order[k]
        if out[hi] - out[lo] < min_gap:
            out[hi] = out[lo] + min_gap
    return out


def line_chart(wide, y_title, y_format, log=False, stress=True, end_labels=False, overview=True,
               height=360):
    """Line chart of several series (columns of `wide`, dates as index) with:
    hover crosshair showing every series at that month, clickable legend, stress-period bands,
    optional end-of-line labels and an overview strip below to zoom into a period."""
    names = list(wide.columns)
    safe = {n: f's{i}' for i, n in enumerate(names)}                 # Vega-safe field names
    w = wide.rename(columns=safe).reset_index(names='Date')
    long = wide.reset_index(names='Date').melt('Date', var_name='Portfolio', value_name='Value')

    cscale = alt.Scale(domain=names, range=[SERIES_COLORS[n] for n in names])
    color = alt.Color('Portfolio:N', scale=cscale,
                      legend=alt.Legend(orient='bottom', title=None, symbolType='stroke', symbolStrokeWidth=3,
                                        labelLimit=260))
    dash = alt.StrokeDash('Portfolio:N', legend=None,
                          scale=alt.Scale(domain=names, range=[[6, 4] if n == PROSPECTUS else [1, 0] for n in names]))
    width = alt.StrokeWidth('Portfolio:N', legend=None,
                            scale=alt.Scale(domain=names, range=[2.8 if n == STRATEGY else 1.6 for n in names]))
    y_scale = alt.Scale(type='log') if log else alt.Scale(zero=False)

    brush = alt.selection_interval(encodings=['x'])
    years = alt.Axis(format='%Y', labelOverlap=True,          # one tick per year, none after the data ends
                     values=[alt.DateTime(year=y) for y in range(wide.index[0].year, wide.index[-1].year + 1)])
    x = alt.X('Date:T', title=None, scale=alt.Scale(domain=brush) if overview else alt.Undefined, axis=years)
    legend_pick = alt.selection_point(fields=['Portfolio'], bind='legend')
    hover = alt.selection_point(fields=['Date'], nearest=True, on='pointerover', empty=False,
                                clear='pointerout')

    lines = alt.Chart(long).mark_line(clip=True).encode(
        x=x, y=alt.Y('Value:Q', title=y_title, scale=y_scale, axis=alt.Axis(format=y_format)),
        color=color, strokeDash=dash, strokeWidth=width,
        opacity=alt.condition(legend_pick, alt.value(1), alt.value(0.15)),
    ).add_params(legend_pick)
    tooltip = ([alt.Tooltip('Date:T', format='%b %Y', title='Month')]
               + [alt.Tooltip(f'{safe[n]}:Q', title=n, format=y_format) for n in names])
    # Invisible points under the pointer: they pick the nearest month and carry the tooltip
    catcher = alt.Chart(w).mark_point(opacity=0, size=400).encode(x=x, tooltip=tooltip).add_params(hover)
    rule = alt.Chart(w).mark_rule(color='#888', strokeDash=[3, 3], clip=True).encode(
        x=x, opacity=alt.condition(hover, alt.value(0.9), alt.value(0)))
    dots = alt.Chart(long).mark_circle(size=50, clip=True).encode(
        x=x, y='Value:Q', color=alt.Color('Portfolio:N', scale=cscale, legend=None),
    ).transform_filter(hover)

    layers = [lines, catcher, rule, dots]
    band = _stress_layer(wide.index[0], wide.index[-1]) if stress else None
    if band is not None:
        layers.insert(0, band)

    if end_labels:
        last = wide.iloc[-1]
        vals = np.log10(last.values) if log else last.values
        span = (np.log10(wide.max().max()) - np.log10(wide.min().min())) if log else (wide.max().max() - wide.min().min())
        ys = _spread(vals, 0.055 * span)
        ys = 10 ** ys if log else ys
        lab = pd.DataFrame({'Date': wide.index[-1], 'Value': ys, 'Portfolio': names,
                            'text': [f'{v:.2f}' for v in last.values]})
        pad = pd.DataFrame({'Date': [wide.index[-1] + pd.DateOffset(months=14)], 'Value': [last.values[0]]})
        layers.append(alt.Chart(lab).mark_text(align='left', dx=6, fontSize=11, fontWeight='bold', clip=True)
                      .encode(x=x, y='Value:Q', text='text:N', color=alt.Color('Portfolio:N', scale=cscale,
                                                                                     legend=None)))
        layers.append(alt.Chart(pad).mark_point(opacity=0).encode(x=x, y='Value:Q'))

    main = alt.layer(*layers).properties(height=height)
    if not overview:
        return main

    strip = alt.Chart(long).mark_line(strokeWidth=1).encode(
        x=alt.X('Date:T', title=None, axis=years),
        y=alt.Y('Value:Q', title=None, scale=y_scale, axis=None),
        color=alt.Color('Portfolio:N', scale=cscale, legend=None),
    ).add_params(brush)
    if end_labels:                                  # same x range as the main chart (room for the labels)
        strip = strip + alt.Chart(pad).mark_point(opacity=0).encode(x='Date:T', y='Value:Q')
    strip = strip.properties(height=55, title=alt.TitleParams(
        'Drag here to zoom into a period · double-click to reset', fontSize=10, fontWeight='normal',
        color='#888', anchor='start'))
    return alt.vconcat(main, strip, spacing=6).resolve_scale(color='shared')


def annual_bars(yearly, partial_years):
    """Grouped bars: calendar-year return of each portfolio."""
    names = list(yearly.columns)
    df = yearly.copy()
    df.index = [f'{y}*' if y in partial_years else str(y) for y in df.index]
    long = df.reset_index(names='Year').melt('Year', var_name='Portfolio', value_name='Return')
    pick = alt.selection_point(fields=['Portfolio'], bind='legend')
    return alt.Chart(long).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=alt.X('Year:N', title=None, sort=list(df.index), axis=alt.Axis(labelAngle=0, labelOverlap=True)),
        xOffset=alt.XOffset('Portfolio:N', sort=names),
        y=alt.Y('Return:Q', title='Calendar-year return', axis=alt.Axis(format='%')),
        color=alt.Color('Portfolio:N', scale=alt.Scale(domain=names, range=[SERIES_COLORS[n] for n in names]),
                        legend=alt.Legend(orient='bottom', title=None)),
        opacity=alt.condition(pick, alt.value(1), alt.value(0.15)),
        tooltip=['Year:N', 'Portfolio:N', alt.Tooltip('Return:Q', format='.1%')],
    ).add_params(pick).properties(height=320)


def monthly_heatmap(table):
    """Year x month grid of the strategy's monthly returns (green = gain, red = loss)."""
    months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    t = table.copy()
    t.columns = [months[m - 1] for m in t.columns]
    long = t.reset_index().melt('Year', var_name='Month', value_name='Return').dropna()
    long['Year'] = long['Year'].astype(str)
    base = alt.Chart(long).encode(
        x=alt.X('Month:N', sort=months, title=None, axis=alt.Axis(orient='top', labelAngle=0)),
        y=alt.Y('Year:N', title=None, sort='descending', axis=alt.Axis(labelOverlap=False)))
    cells = base.mark_rect(cornerRadius=2, stroke='white', strokeWidth=0.5).encode(
        color=alt.Color('Return:Q', legend=None,
                        scale=alt.Scale(scheme='redyellowgreen', domain=[-0.05, 0.05], domainMid=0, clamp=True)),
        tooltip=['Year:N', 'Month:N', alt.Tooltip('Return:Q', format='.2%')])
    text = base.mark_text(fontSize=9, color='#1B2430').encode(text=alt.Text('Return:Q', format='.1%'))
    return (cells + text).properties(height=22 * long['Year'].nunique())


def allocation_area(alloc):
    """Stacked target weights each month (assets plus T-bills)."""
    order = list(alloc.columns)
    long = alloc.reset_index(names='Date').melt('Date', var_name='Asset', value_name='Weight')
    long['order'] = long['Asset'].map({a: i for i, a in enumerate(order)})
    pick = alt.selection_point(fields=['Asset'], bind='legend')
    return alt.Chart(long).mark_area(interpolate='step-after').encode(
        x=alt.X('Date:T', title=None, axis=alt.Axis(format='%Y', tickCount='year', labelOverlap=True)),
        y=alt.Y('Weight:Q', stack='zero', title='Target weight', axis=alt.Axis(format='%'),
                scale=alt.Scale(domain=[0, 1])),
        color=alt.Color('Asset:N', sort=order, legend=alt.Legend(orient='bottom', title=None),
                        scale=alt.Scale(domain=order, range=[ASSET_COLORS.get(a, '#999') for a in order])),
        order=alt.Order('order:Q'),
        opacity=alt.condition(pick, alt.value(1), alt.value(0.2)),
        tooltip=[alt.Tooltip('Date:T', format='%b %Y', title='Month'), 'Asset:N',
                 alt.Tooltip('Weight:Q', format='.0%')],
    ).add_params(pick).properties(height=300)
