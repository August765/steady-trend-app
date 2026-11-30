"""Refresh data/prices_monthly.csv from Yahoo Finance (same download as the app)."""
import strategy as s

raw = s.download_prices()
raw.index.name = 'Date'
raw.to_csv(s.SNAPSHOT_PATH, float_format='%.10g')
print(f'Saved {raw.shape[0]} months x {raw.shape[1]} tickers to {s.SNAPSHOT_PATH}')
