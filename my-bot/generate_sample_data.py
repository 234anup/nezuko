#!/usr/bin/env python3
"""
Generate & Import Sample Forex/Commodity Data for Nezuko Backtesting
====================================================================

This script downloads historical candle data from Yahoo Finance for 
forex pairs and commodities, then imports it directly into the Nezuko
database for backtesting.

Usage:
    cd /Users/anupthapa/Downloads/nezuko/my-bot
    python generate_sample_data.py

Requirements:
    pip install yfinance
"""

import os
import sys
import csv
import io
from datetime import datetime, timedelta

# Ensure nezuko is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    import yfinance as yf
except ImportError:
    print("ERROR: yfinance is not installed. Run: pip install yfinance>=0.2.36")
    sys.exit(1)

import numpy as np


# ── Configuration ────────────────────────────────────────────────

# Symbols to import and their Yahoo Finance tickers
FOREX_SYMBOLS = {
    'EUR-USD': 'EURUSD=X',
    'GBP-USD': 'GBPUSD=X',
    'USD-JPY': 'USDJPY=X',
    'AUD-USD': 'AUDUSD=X',
}

COMMODITY_SYMBOLS = {
    'GOLD-USD': 'GC=F',
    'SILVER-USD': 'SI=F',
    'OIL-USD': 'CL=F',
    'COPPER-USD': 'HG=F',
}

# How many days of daily data to fetch (for longer backtests)
DAILY_LOOKBACK_DAYS = 365 * 2  # 2 years

# Output directory for CSV files
CSV_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'storage', 'sample_data')


# ── Helper Functions ─────────────────────────────────────────────

def fetch_data(ticker_symbol: str, period: str = '2y', interval: str = '1d') -> 'pd.DataFrame':
    """Fetch OHLCV data from Yahoo Finance."""
    print(f"  Fetching {ticker_symbol} ({interval} interval, {period} period)...")
    ticker = yf.Ticker(ticker_symbol)
    df = ticker.history(period=period, interval=interval)
    if df is None or df.empty:
        print(f"  ⚠ No data returned for {ticker_symbol}")
        return None
    print(f"  ✓ Got {len(df)} candles ({df.index[0].strftime('%Y-%m-%d')} to {df.index[-1].strftime('%Y-%m-%d')})")
    return df


def df_to_csv_string(df, symbol: str) -> str:
    """Convert a pandas DataFrame to CSV string in Nezuko format."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    
    for idx, row in df.iterrows():
        timestamp = int(idx.timestamp() * 1000)
        writer.writerow([
            timestamp,
            round(float(row['Open']), 6),
            round(float(row['High']), 6),
            round(float(row['Low']), 6),
            round(float(row['Close']), 6),
            round(float(row.get('Volume', 0)), 2),
        ])
    
    return output.getvalue()


def save_csv(csv_content: str, filename: str):
    """Save CSV content to a file."""
    os.makedirs(CSV_OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(CSV_OUTPUT_DIR, filename)
    with open(filepath, 'w') as f:
        f.write(csv_content)
    print(f"  💾 Saved to {filepath}")
    return filepath


def import_to_db(csv_content: str, exchange: str, symbol: str, timeframe: str = '1m'):
    """Import CSV data directly into the Nezuko database."""
    try:
        from nezuko.services.upload_candles import import_candles_from_csv
        from nezuko.services.db import database
        
        if database.is_closed():
            database.open_connection()
        
        # For daily data, use '1D' timeframe
        result = import_candles_from_csv(
            content=csv_content,
            exchange=exchange,
            symbol=symbol,
            timeframe=timeframe,
            on_conflict='ignore'
        )
        
        print(f"  ✓ DB Import: {result['message']}")
        return True
    except Exception as e:
        print(f"  ✗ DB Import failed: {e}")
        print(f"    (CSV files are still saved - you can import them manually via the dashboard)")
        return False


# ── Main ─────────────────────────────────────────────────────────

def main():
    print("=" * 70)
    print("  Nezuko - Forex & Commodity Data Importer")
    print("=" * 70)
    print()
    
    # Track results
    results = {'success': [], 'failed': []}
    
    # ── Forex ──
    print("━" * 40)
    print("📈 FOREX DATA")
    print("━" * 40)
    
    for symbol, ticker in FOREX_SYMBOLS.items():
        print(f"\n▸ {symbol} ({ticker})")
        
        # Fetch daily data (2 years)
        df = fetch_data(ticker, period='2y', interval='1d')
        if df is not None and not df.empty:
            csv_content = df_to_csv_string(df, symbol)
            filename = f"forex_{symbol.replace('-', '_').lower()}_1d.csv"
            save_csv(csv_content, filename)
            
            if import_to_db(csv_content, 'Forex', symbol, timeframe='1D'):
                results['success'].append(f"Forex:{symbol} (daily)")
            else:
                results['failed'].append(f"Forex:{symbol} (daily)")
        else:
            results['failed'].append(f"Forex:{symbol} (daily - no data)")
        
        # Also fetch hourly data (last 60 days - Yahoo's limit for 1h)
        df_hourly = fetch_data(ticker, period='60d', interval='1h')
        if df_hourly is not None and not df_hourly.empty:
            csv_content_h = df_to_csv_string(df_hourly, symbol)
            filename_h = f"forex_{symbol.replace('-', '_').lower()}_1h.csv"
            save_csv(csv_content_h, filename_h)
            
            if import_to_db(csv_content_h, 'Forex', symbol, timeframe='1h'):
                results['success'].append(f"Forex:{symbol} (hourly)")
            else:
                results['failed'].append(f"Forex:{symbol} (hourly)")
    
    print()
    
    # ── Commodities ──
    print("━" * 40)
    print("🛢️  COMMODITY DATA")
    print("━" * 40)
    
    for symbol, ticker in COMMODITY_SYMBOLS.items():
        print(f"\n▸ {symbol} ({ticker})")
        
        # Fetch daily data (2 years)
        df = fetch_data(ticker, period='2y', interval='1d')
        if df is not None and not df.empty:
            csv_content = df_to_csv_string(df, symbol)
            filename = f"commodity_{symbol.replace('-', '_').lower()}_1d.csv"
            save_csv(csv_content, filename)
            
            if import_to_db(csv_content, 'Commodity', symbol, timeframe='1D'):
                results['success'].append(f"Commodity:{symbol} (daily)")
            else:
                results['failed'].append(f"Commodity:{symbol} (daily)")
        else:
            results['failed'].append(f"Commodity:{symbol} (daily - no data)")
        
        # Also fetch hourly data
        df_hourly = fetch_data(ticker, period='60d', interval='1h')
        if df_hourly is not None and not df_hourly.empty:
            csv_content_h = df_to_csv_string(df_hourly, symbol)
            filename_h = f"commodity_{symbol.replace('-', '_').lower()}_1h.csv"
            save_csv(csv_content_h, filename_h)
            
            if import_to_db(csv_content_h, 'Commodity', symbol, timeframe='1h'):
                results['success'].append(f"Commodity:{symbol} (hourly)")
            else:
                results['failed'].append(f"Commodity:{symbol} (hourly)")
    
    # ── Summary ──
    print()
    print("=" * 70)
    print("  IMPORT SUMMARY")
    print("=" * 70)
    print(f"  ✓ Successful: {len(results['success'])}")
    for s in results['success']:
        print(f"    • {s}")
    if results['failed']:
        print(f"  ✗ Failed: {len(results['failed'])}")
        for f in results['failed']:
            print(f"    • {f}")
    print()
    print("  CSV files saved to: " + CSV_OUTPUT_DIR)
    print("  You can also import them via the Nezuko dashboard → Candles → Upload CSV")
    print()


if __name__ == '__main__':
    main()
