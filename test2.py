import sys
import os

sys.path.insert(0, os.path.abspath('nezuko'))

from nezuko.modes.import_candles_mode.drivers.Dukascopy.DukascopyForex import DukascopyForex
try:
    df = DukascopyForex()
    print("Available:", df.get_available_symbols())
except Exception as e:
    print("Error:", e)
