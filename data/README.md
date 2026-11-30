`prices_monthly.csv` is a saved copy of the same Yahoo Finance download the app normally makes
(monthly adjusted closes, Jan 2006 – Oct 2026, tickers SPY, EFA, IEF, VNQ, DBC, GLD, LQD, AGG and ^IRX).

The app always tries the live yfinance API first. It only uses this file if Yahoo Finance does not
respond (it often rate-limits shared cloud servers), and then shows a warning in the sidebar.
The tests also use it, so they run without internet.

To refresh it: `python update_snapshot.py`
