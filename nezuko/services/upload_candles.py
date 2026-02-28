import csv
import io
from typing import Tuple, List, Dict, Optional
import numpy as np
import arrow
import nezuko.helpers as nh
from nezuko.repositories import candle_repository
from nezuko.services.db import database


# Column name mappings (case-insensitive)
TIMESTAMP_ALIASES = {'timestamp', 'time', 'date', 'datetime', 'unix', 'unix_timestamp', 't'}
OPEN_ALIASES = {'open', 'o'}
HIGH_ALIASES = {'high', 'h'}
LOW_ALIASES = {'low', 'l'}
CLOSE_ALIASES = {'close', 'c'}
VOLUME_ALIASES = {'volume', 'vol', 'v'}


def _find_column(headers: List[str], aliases: set) -> Optional[int]:
    """Find column index by matching against known aliases (case-insensitive)."""
    for i, h in enumerate(headers):
        if h.strip().lower() in aliases:
            return i
    return None


def _parse_timestamp(value: str) -> int:
    """
    Parse a timestamp value into milliseconds.
    Supports:
    - Unix timestamp in seconds (10 digits)
    - Unix timestamp in milliseconds (13 digits)
    - ISO 8601 / date strings (parsed by arrow)
    """
    value = value.strip()

    # Try numeric first
    try:
        numeric = float(value)
        if numeric > 1e12:
            # Already in milliseconds
            return int(numeric)
        else:
            # Assume seconds
            return int(numeric * 1000)
    except ValueError:
        pass

    # Try parsing as date string
    try:
        parsed = arrow.get(value)
        return parsed.int_timestamp * 1000
    except Exception:
        pass

    raise ValueError(f"Cannot parse timestamp: '{value}'")


def parse_csv_candles(content: str) -> Tuple[np.ndarray, dict]:
    """
    Parse CSV content into a numpy array of candles.

    Returns:
        Tuple of (candles_array, info_dict)
        - candles_array: np.ndarray with shape (N, 6) where columns are
          [timestamp, open, close, high, low, volume]
        - info_dict: metadata about the parsed data (count, date range, etc.)

    Raises:
        ValueError: If the CSV format is invalid or required columns are missing.
    """
    if not content or not content.strip():
        raise ValueError("CSV file is empty")

    # Auto-detect delimiter (tab, semicolon, comma)
    first_line = content.strip().split('\n')[0]
    delimiter = ','
    try:
        dialect = csv.Sniffer().sniff(first_line, delimiters=',\t;|')
        delimiter = dialect.delimiter
    except csv.Error:
        # Fallback: manual detection
        if '\t' in first_line:
            delimiter = '\t'
        elif ';' in first_line:
            delimiter = ';'

    reader = csv.reader(io.StringIO(content), delimiter=delimiter)

    # Read header
    try:
        headers = next(reader)
    except StopIteration:
        raise ValueError("CSV file is empty")

    # Find column indices
    ts_idx = _find_column(headers, TIMESTAMP_ALIASES)
    open_idx = _find_column(headers, OPEN_ALIASES)
    high_idx = _find_column(headers, HIGH_ALIASES)
    low_idx = _find_column(headers, LOW_ALIASES)
    close_idx = _find_column(headers, CLOSE_ALIASES)
    vol_idx = _find_column(headers, VOLUME_ALIASES)

    missing = []
    if ts_idx is None:
        missing.append('timestamp')
    if open_idx is None:
        missing.append('open')
    if high_idx is None:
        missing.append('high')
    if low_idx is None:
        missing.append('low')
    if close_idx is None:
        missing.append('close')
    if vol_idx is None:
        missing.append('volume')

    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}. "
            f"Found columns: {', '.join(h.strip() for h in headers)}"
        )

    # Parse rows
    rows = []
    line_num = 1  # header was line 1
    for row in reader:
        line_num += 1
        if not row or all(cell.strip() == '' for cell in row):
            continue  # skip empty rows

        try:
            timestamp = _parse_timestamp(row[ts_idx])
            open_price = float(row[open_idx])
            close_price = float(row[close_idx])
            high_price = float(row[high_idx])
            low_price = float(row[low_idx])
            volume = float(row[vol_idx])
        except (ValueError, IndexError) as e:
            raise ValueError(f"Error parsing row {line_num}: {e}")

        # Candle format: [timestamp, open, close, high, low, volume]
        rows.append([timestamp, open_price, close_price, high_price, low_price, volume])

    if not rows:
        raise ValueError("CSV file contains no data rows")

    # Convert to numpy array
    candles = np.array(rows, dtype=np.float64)

    # Sort by timestamp
    candles = candles[candles[:, 0].argsort()]

    # Check for duplicate timestamps
    unique_timestamps = np.unique(candles[:, 0])
    if len(unique_timestamps) < len(candles):
        # Remove duplicates, keeping last occurrence
        _, unique_indices = np.unique(candles[:, 0], return_index=True)
        candles = candles[unique_indices]

    info = {
        'count': len(candles),
        'start_date': nh.timestamp_to_date(int(candles[0][0])),
        'end_date': nh.timestamp_to_date(int(candles[-1][0])),
        'start_timestamp': int(candles[0][0]),
        'end_timestamp': int(candles[-1][0]),
    }

    return candles, info


def import_candles_from_csv(
    content: str,
    exchange: str,
    symbol: str,
    timeframe: str = '1m',
    on_conflict: str = 'ignore'
) -> dict:
    """
    Parse CSV content and import candles directly into the database.

    Args:
        content: CSV file content as string
        exchange: Exchange name (e.g., 'Binance Perpetual Futures')
        symbol: Trading pair symbol (e.g., 'BTC-USDT')
        timeframe: Candle timeframe (default '1m')
        on_conflict: How to handle duplicate timestamps ('ignore', 'replace', 'error')

    Returns:
        dict with import summary info
    """
    candles, info = parse_csv_candles(content)

    # Ensure database connection is open
    if database.is_closed():
        database.open_connection()

    # Store candles in batches to avoid memory issues with very large files
    batch_size = 1000
    total_stored = 0

    for i in range(0, len(candles), batch_size):
        batch = candles[i:i + batch_size]
        candle_repository.store_candles_into_db(
            exchange=exchange,
            symbol=symbol,
            timeframe=timeframe,
            candles=batch,
            on_conflict=on_conflict
        )
        total_stored += len(batch)

    return {
        'success': True,
        'exchange': exchange,
        'symbol': symbol,
        'timeframe': timeframe,
        'total_candles': total_stored,
        'start_date': info['start_date'],
        'end_date': info['end_date'],
        'message': f"Successfully imported {total_stored} candles for {symbol} on {exchange} ({info['start_date']} to {info['end_date']})"
    }
