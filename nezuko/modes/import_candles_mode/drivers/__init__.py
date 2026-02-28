from nezuko.enums import exchanges
from nezuko.modes.import_candles_mode.drivers.Binance.BinanceSpot import BinanceSpot
from nezuko.modes.import_candles_mode.drivers.Binance.BinanceUSSpot import BinanceUSSpot
from nezuko.modes.import_candles_mode.drivers.Binance.BinancePerpetualFutures import BinancePerpetualFutures
from nezuko.modes.import_candles_mode.drivers.Bitfinex.BitfinexSpot import BitfinexSpot
from nezuko.modes.import_candles_mode.drivers.Coinbase.CoinbaseSpot import CoinbaseSpot
from nezuko.modes.import_candles_mode.drivers.Binance.BinancePerpetualFuturesTestnet import BinancePerpetualFuturesTestnet
from nezuko.modes.import_candles_mode.drivers.Bybit.BybitUSDTPerpetual import BybitUSDTPerpetual
from nezuko.modes.import_candles_mode.drivers.Bybit.BybitUSDTPerpetualTestnet import BybitUSDTPerpetualTestnet
from nezuko.modes.import_candles_mode.drivers.Bybit.BybitUSDCPerpetual import BybitUSDCPerpetual
from nezuko.modes.import_candles_mode.drivers.Bybit.BybitUSDCPerpetualTestnet import BybitUSDCPerpetualTestnet
from nezuko.modes.import_candles_mode.drivers.Bybit.BybitSpotTestnet import BybitSpotTestnet
from nezuko.modes.import_candles_mode.drivers.Bybit.BybitSpot import BybitSpot
from nezuko.modes.import_candles_mode.drivers.Apex.ApexOmniPerpetualTestnet import ApexOmniPerpetualTestnet
from nezuko.modes.import_candles_mode.drivers.Apex.ApexOmniPerpetual import ApexOmniPerpetual
from nezuko.modes.import_candles_mode.drivers.Gate.GateUSDTPerpetual import GateUSDTPerpetual
from nezuko.modes.import_candles_mode.drivers.Gate.GateSpot import GateSpot
from nezuko.modes.import_candles_mode.drivers.Hyperliquid.HyperliquidPerpetual import HyperliquidPerpetual
from nezuko.modes.import_candles_mode.drivers.Hyperliquid.HyperliquidPerpetualTestnet import HyperliquidPerpetualTestnet
from nezuko.modes.import_candles_mode.drivers.Dukascopy.DukascopyForex import DukascopyForex
from nezuko.modes.import_candles_mode.drivers.Dukascopy.DukascopyCommodity import DukascopyCommodity


from nezuko.modes.import_candles_mode.drivers.YahooFinance.YahooFinance import YahooFinanceForex, YahooFinanceCommodity

drivers = {
    # Perpetual Futures
    exchanges.BINANCE_PERPETUAL_FUTURES: BinancePerpetualFutures,
    exchanges.BINANCE_PERPETUAL_FUTURES_TESTNET: BinancePerpetualFuturesTestnet,
    exchanges.BITFINEX_SPOT: BitfinexSpot,
    exchanges.COINBASE_SPOT: CoinbaseSpot,
    exchanges.BYBIT_USDT_PERPETUAL: BybitUSDTPerpetual,
    exchanges.BYBIT_USDT_PERPETUAL_TESTNET: BybitUSDTPerpetualTestnet,
    exchanges.BYBIT_USDC_PERPETUAL: BybitUSDCPerpetual,
    exchanges.BYBIT_USDC_PERPETUAL_TESTNET: BybitUSDCPerpetualTestnet,
    exchanges.APEX_OMNI_PERPETUAL_TESTNET: ApexOmniPerpetualTestnet,
    exchanges.APEX_OMNI_PERPETUAL: ApexOmniPerpetual,
    exchanges.GATE_USDT_PERPETUAL: GateUSDTPerpetual,
    exchanges.GATE_SPOT: GateSpot,
    exchanges.HYPERLIQUID_PERPETUAL: HyperliquidPerpetual,
    exchanges.HYPERLIQUID_PERPETUAL_TESTNET: HyperliquidPerpetualTestnet,
    # Spot
    exchanges.BINANCE_SPOT: BinanceSpot,
    exchanges.BINANCE_US_SPOT: BinanceUSSpot,
    exchanges.BYBIT_SPOT_TESTNET: BybitSpotTestnet,
    exchanges.BYBIT_SPOT: BybitSpot,
    # Multi-Asset Markets
    exchanges.DUKASCOPY_FOREX: DukascopyForex,
    exchanges.DUKASCOPY_COMMODITY: DukascopyCommodity,
    exchanges.YAHOO_FINANCE_FOREX: YahooFinanceForex,
    exchanges.YAHOO_FINANCE_COMMODITY: YahooFinanceCommodity,
}


driver_names = list(drivers.keys())

