#!/usr/bin/env python3
"""
🔥 SIMPLE BINANCE CONNECTOR
===========================
Simplified, reliable Binance WebSocket connector
Focuses on stability and error handling
"""

import asyncio
import aiohttp
import websockets
import json
import time
import hmac
import hashlib
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass
from urllib.parse import urlencode
from decimal import Decimal, getcontext, ROUND_DOWN
import sys
from pathlib import Path
from collections import defaultdict, deque
from datetime import datetime, timedelta

# Optional binance imports for MTF analysis
try:
    from binance.client import Client
    from binance.exceptions import BinanceAPIException
    BINANCE_AVAILABLE = True
except ImportError:
    BINANCE_AVAILABLE = False
    Client = None
    BinanceAPIException = None

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Set high precision
getcontext().prec = 18

# Import precision handler
try:
    from utils.precision_handler import PrecisionHandler
    PRECISION_HANDLER_AVAILABLE = True
except ImportError:
    PRECISION_HANDLER_AVAILABLE = False
    print("⚠️ PrecisionHandler not available - using fallback precision")

@dataclass
class SimpleTick:
    """Simple tick data structure"""
    symbol: str
    price: float
    volume: float
    timestamp: int
    change_24h: float = 0.0
    high_24h: float = 0.0
    low_24h: float = 0.0

class SimpleBinanceConnector:
    """Simplified REAL Binance connector with better error handling"""
    
    def __init__(self, api_key: str, api_secret: str, testnet: bool = True):
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        
        # Initialize precision handler
        if PRECISION_HANDLER_AVAILABLE:
            self.precision_handler = PrecisionHandler()
        else:
            self.precision_handler = None
        
        # Binance endpoints
        if testnet:
            self.base_url = "https://testnet.binancefuture.com"
            self.ws_base = "wss://stream.binancefuture.com"
        else:
            self.base_url = "https://fapi.binance.com"
            self.ws_base = "wss://fstream.binance.com"
        
        self.session = None
        self.is_connected = False
        self.tick_callback = None
        
        # Connection tracking
        self.connection_count = 0
        self.last_message_time = {}
        
        self.logger = logging.getLogger(__name__)
    
    async def initialize(self):
        """Initialize connection"""
        self.logger.info("🚀 Initializing Simple Binance connector...")
        
        # Create session
        timeout = aiohttp.ClientTimeout(total=30)
        self.session = aiohttp.ClientSession(
            timeout=timeout,
            headers={'X-MBX-APIKEY': self.api_key}
        )
        
        # Test connectivity
        await self._test_ping()
        self.logger.info("✅ Simple Binance connector ready")
    
    async def _test_ping(self):
        """Test basic connectivity and load precision data"""
        try:
            url = f"{self.base_url}/fapi/v1/ping"
            async with self.session.get(url) as response:
                if response.status != 200:
                    raise Exception(f"Ping failed: {response.status}")
                self.logger.info("✅ Binance API ping successful")
                
                # Load exchange info for precision data
                if self.precision_handler:
                    await self._load_exchange_info()
        except Exception as e:
            self.logger.error(f"❌ Ping failed: {e}")
            raise
    
    async def _load_exchange_info(self):
        """Load exchange info for precision data"""
        try:
            url = f"{self.base_url}/fapi/v1/exchangeInfo"
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if self.precision_handler:
                        self.precision_handler.load_symbol_info(data)
                        self.logger.info(f"✅ Precision data loaded for all symbols")
                else:
                    self.logger.warning(f"⚠️ Could not load exchange info: {response.status}")
        except Exception as e:
            self.logger.warning(f"⚠️ Error loading exchange info: {e}")
    
    def _create_signature(self, params: Dict) -> str:
        """Create HMAC signature"""
        query_string = urlencode(params)
        return hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
    
    async def get_account_balance(self) -> float:
        """Get account balance"""
        try:
            params = {'timestamp': int(time.time() * 1000)}
            params['signature'] = self._create_signature(params)
            
            url = f"{self.base_url}/fapi/v2/account"
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return float(data['totalWalletBalance'])
                else:
                    error = await response.json()
                    raise Exception(f"Balance request failed: {error}")
        except Exception as e:
            self.logger.error(f"❌ Error getting balance: {e}")
            raise
    
    async def place_market_order(self, symbol: str, side: str, quantity: float):
        """Place market order with AUTOMATIC precision handling for ALL coins"""
        try:
            # Use precision handler if available
            if self.precision_handler and self.precision_handler.has_symbol(symbol):
                try:
                    # Round quantity using precision handler
                    rounded_quantity = self.precision_handler.round_quantity(symbol, quantity)
                    
                    # Convert to string - simple and reliable
                    quantity_final = str(float(rounded_quantity))
                    
                    # Validate order (but don't fail if validation has issues)
                    try:
                        validation = self.precision_handler.validate_order(
                            symbol=symbol,
                            quantity=float(rounded_quantity),
                            price=None
                        )
                        
                        if not validation['valid']:
                            self.logger.debug(f"⚠️ Validation warning for {symbol}: {validation['errors']}")
                    except Exception:
                        pass  # Ignore validation errors, proceed with order
                    
                    self.logger.debug(f"📏 {symbol}: {quantity} -> {quantity_final} (precision handler)")
                    
                except Exception as e:
                    # Fallback if precision handler fails - use 1 decimal (safer for most coins)
                    self.logger.warning(f"⚠️ Precision handler error for {symbol}: {type(e).__name__}, using fallback")
                    qty_decimal = Decimal(str(quantity))
                    # Use 1 decimal for fallback - safer than 3
                    quantity_final = str(float(qty_decimal.quantize(Decimal('0.1'), rounding=ROUND_DOWN)))
                    self.logger.debug(f"📏 {symbol}: {quantity} -> {quantity_final} (fallback 1 decimal)")
                
            else:
                # Fallback precision handling - 1 decimal is safer default
                self.logger.warning(f"⚠️ No precision data for {symbol}, using fallback")
                qty_decimal = Decimal(str(quantity))
                quantity_final = str(float(qty_decimal.quantize(Decimal('0.1'), rounding=ROUND_DOWN)))
                self.logger.debug(f"📏 {symbol}: {quantity} -> {quantity_final} (fallback 1 decimal)")
            
            params = {
                'symbol': symbol,
                'side': side.upper(),
                'type': 'MARKET',
                'quantity': quantity_final,
                'timestamp': int(time.time() * 1000)
            }
            
            params['signature'] = self._create_signature(params)
            
            url = f"{self.base_url}/fapi/v1/order"
            
            # Retry logic for server errors
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    async with self.session.post(url, data=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            self.logger.info(f"✅ Order executed: {symbol} {side} {quantity_final}")
                            return data
                        elif response.status == 502:
                            if attempt < max_retries - 1:
                                self.logger.warning(f"Server error (502), retrying... attempt {attempt + 1}")
                                await asyncio.sleep(1)
                                continue
                            else:
                                raise Exception("Server error after retries")
                        else:
                            try:
                                error = await response.json()
                                error_msg = error.get('msg', 'Unknown error')
                                
                                if 'PERCENT_PRICE' in error_msg:
                                    self.logger.warning(f"Price filter error - skipping: {error_msg}")
                                    return None
                                elif 'LOT_SIZE' in error_msg or 'Precision' in error_msg:
                                    raise Exception(f"Precision error: {error_msg}")
                                else:
                                    raise Exception(f"Order failed: {error}")
                            except Exception as json_error:
                                raise Exception(f"HTTP {response.status}: {await response.text()}")
                                
                except asyncio.TimeoutError:
                    if attempt < max_retries - 1:
                        self.logger.warning(f"Timeout, retrying... attempt {attempt + 1}")
                        await asyncio.sleep(1)
                        continue
                    else:
                        raise Exception("Request timeout after retries")
                        
        except Exception as e:
            self.logger.error(f"❌ Order execution failed: {e}")
            return None
    
    async def get_order_book(self, symbol: str, limit: int = 10) -> Optional[Dict]:
        """Get real-time order book data for order book imbalance calculation"""
        try:
            url = f"{self.base_url}/fapi/v1/depth"
            params = {
                'symbol': symbol,
                'limit': limit
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        'bids': [[float(bid[0]), float(bid[1])] for bid in data.get('bids', [])],
                        'asks': [[float(ask[0]), float(ask[1])] for ask in data.get('asks', [])],
                        'timestamp': data.get('lastUpdateId', 0)
                    }
                else:
                    self.logger.warning(f"Failed to get order book for {symbol}: {response.status}")
                    return None
                    
        except Exception as e:
            self.logger.error(f"Error getting order book for {symbol}: {e}")
            return None
    
    async def get_ticker(self, symbol: str) -> Optional[Dict]:
        """Get real-time ticker data for bid-ask spread calculation"""
        try:
            url = f"{self.base_url}/fapi/v1/ticker/bookTicker"
            params = {'symbol': symbol}
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        'bid': float(data.get('bidPrice', 0)),
                        'ask': float(data.get('askPrice', 0)),
                        'bid_qty': float(data.get('bidQty', 0)),
                        'ask_qty': float(data.get('askQty', 0))
                    }
                else:
                    self.logger.warning(f"Failed to get ticker for {symbol}: {response.status}")
                    return None
                    
        except Exception as e:
            self.logger.error(f"Error getting ticker for {symbol}: {e}")
            return None


    async def start_simple_stream(self, symbols: List[str]):
        """Start simple multi-symbol stream"""
        # Create stream names
        streams = [f"{symbol.lower()}@ticker" for symbol in symbols]
        stream_url = f"{self.ws_base}/stream?streams={'/'.join(streams)}"
        
        self.logger.info(f"🔗 Starting simple stream for {len(symbols)} symbols")
        
        while self.is_connected:
            try:
                async with websockets.connect(
                    stream_url, 
                    ping_interval=20,
                    ping_timeout=10,
                    close_timeout=10
                ) as ws:
                    
                    self.connection_count += 1
                    self.logger.info(f"✅ WebSocket connected (attempt #{self.connection_count})")
                    
                    async for message in ws:
                        if not self.is_connected:
                            break
                        
                        try:
                            # Parse message
                            if isinstance(message, bytes):
                                message = message.decode('utf-8')
                            
                            data = json.loads(message)
                            
                            # Handle stream data format
                            if 'stream' in data and 'data' in data:
                                stream_name = data['stream']
                                tick_data = data['data']
                                
                                # Extract symbol from stream name
                                symbol = stream_name.split('@')[0].upper()
                                
                                # Create simple tick
                                tick = SimpleTick(
                                    symbol=symbol,
                                    price=float(tick_data.get('c', 0)),
                                    volume=float(tick_data.get('v', 0)),
                                    timestamp=int(time.time() * 1000),
                                    change_24h=float(tick_data.get('P', 0)),
                                    high_24h=float(tick_data.get('h', 0)),
                                    low_24h=float(tick_data.get('l', 0))
                                )
                                
                                # Track message timing
                                self.last_message_time[symbol] = time.time()
                                
                                # Send to callback
                                if self.tick_callback:
                                    await self.tick_callback(tick)
                                    
                            else:
                                # Handle single symbol format
                                if 's' in data and 'c' in data:
                                    tick = SimpleTick(
                                        symbol=data['s'],
                                        price=float(data['c']),
                                        volume=float(data.get('v', 0)),
                                        timestamp=int(time.time() * 1000),
                                        change_24h=float(data.get('P', 0)),
                                        high_24h=float(data.get('h', 0)),
                                        low_24h=float(data.get('l', 0))
                                    )
                                    
                                    if self.tick_callback:
                                        await self.tick_callback(tick)
                                        
                        except (json.JSONDecodeError, KeyError, ValueError) as e:
                            self.logger.debug(f"Message parse error: {e}")
                            continue
                        except Exception as e:
                            self.logger.error(f"❌ Message processing error: {e}")
                            continue
                            
            except websockets.exceptions.ConnectionClosed:
                if self.is_connected:
                    self.logger.warning("⚠️ WebSocket connection closed, reconnecting...")
                    await asyncio.sleep(3)
            except websockets.exceptions.InvalidURI:
                self.logger.error("❌ Invalid WebSocket URI")
                break
            except Exception as e:
                if self.is_connected:
                    self.logger.error(f"❌ WebSocket error: {e}")
                    await asyncio.sleep(5)
    
    async def close(self):
        """Close connections"""
        self.is_connected = False
        if self.session:
            await self.session.close()
        self.logger.info("🔒 Simple Binance connector closed")

@dataclass
class TimeframeData:
    """Data for a specific timeframe"""
    timeframe: str
    trend: str  # 'BULLISH', 'BEARISH', 'NEUTRAL'
    strength: float  # 0-1
    rsi: float
    macd_signal: str  # 'BUY', 'SELL', 'NEUTRAL'
    volume_trend: str  # 'INCREASING', 'DECREASING', 'STABLE'
    last_update: float

class MultiTimeframeAnalyzer:
    """Multi-timeframe analysis with API rate limiting"""
    
    def __init__(self, client, use_testnet: bool = True):
        if not BINANCE_AVAILABLE:
            raise ImportError("binance module not available. Install with: pip install python-binance")
        
        self.client = client
        self.use_testnet = use_testnet
        self.logger = logging.getLogger(__name__)
        
        # Rate limiting: Binance allows 1200 requests/minute = 20/second
        # We'll be conservative: 10 requests/second
        self.rate_limit_delay = 0.1  # 100ms between requests
        self.last_request_time = 0
        
        # Cache with TTL
        self.cache = {}  # {symbol_timeframe: (data, timestamp)}
        self.cache_ttl = {
            '1m': 30,   # 30 seconds cache for 1-minute data
            '5m': 120,  # 2 minutes cache for 5-minute data
            '15m': 300  # 5 minutes cache for 15-minute data
        }
        
        # Request queue for rate limiting
        self.request_queue = asyncio.Queue()
        self.processing_requests = False
        
    async def _rate_limited_request(self, func, *args, **kwargs):
        """Execute request with rate limiting"""
        # Wait for rate limit
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - time_since_last)
        
        try:
            result = await asyncio.get_event_loop().run_in_executor(
                None, func, *args, **kwargs
            )
            self.last_request_time = time.time()
            return result
        except Exception as e:
            self.logger.error(f"Rate limited request failed: {e}")
            return None
    
    def _get_cache_key(self, symbol: str, timeframe: str) -> str:
        """Generate cache key"""
        return f"{symbol}_{timeframe}"
    
    def _is_cache_valid(self, symbol: str, timeframe: str) -> bool:
        """Check if cache is still valid"""
        cache_key = self._get_cache_key(symbol, timeframe)
        if cache_key not in self.cache:
            return False
        
        data, timestamp = self.cache[cache_key]
        age = time.time() - timestamp
        return age < self.cache_ttl.get(timeframe, 60)
    
    async def get_klines(self, symbol: str, interval: str, limit: int = 100) -> Optional[List]:
        """Get klines with caching and rate limiting"""
        # Check cache first
        if self._is_cache_valid(symbol, interval):
            data, _ = self.cache[self._get_cache_key(symbol, interval)]
            return data
        
        # Fetch from API with rate limiting
        try:
            klines = await self._rate_limited_request(
                self.client.get_klines,
                symbol=symbol,
                interval=interval,
                limit=limit
            )
            
            if klines:
                # Cache the result
                cache_key = self._get_cache_key(symbol, interval)
                self.cache[cache_key] = (klines, time.time())
                return klines
        except Exception as e:
            self.logger.debug(f"Failed to fetch klines for {symbol} {interval}: {e}")
        
        return None
    
    def _calculate_rsi(self, prices: List[float], period: int = 14) -> float:
        """Calculate RSI"""
        if len(prices) < period + 1:
            return 50.0
        
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    def _calculate_macd(self, prices: List[float]) -> tuple:
        """Calculate MACD (simplified)"""
        if len(prices) < 26:
            return 0.0, 0.0, 'NEUTRAL'
        
        # EMA calculation
        def ema(data, period):
            multiplier = 2 / (period + 1)
            ema_val = data[0]
            for price in data[1:]:
                ema_val = (price * multiplier) + (ema_val * (1 - multiplier))
            return ema_val
        
        ema_12 = ema(prices[-26:], 12)
        ema_26 = ema(prices[-26:], 26)
        macd_line = ema_12 - ema_26
        signal_line = ema([macd_line], 9)
        
        if macd_line > signal_line:
            signal = 'BUY'
        elif macd_line < signal_line:
            signal = 'SELL'
        else:
            signal = 'NEUTRAL'
        
        return macd_line, signal_line, signal
    
    async def analyze_timeframe(self, symbol: str, interval: str) -> Optional[TimeframeData]:
        """Analyze a single timeframe"""
        klines = await self.get_klines(symbol, interval, limit=100)
        if not klines:
            return None
        
        try:
            # Extract prices and volumes
            closes = [float(k[4]) for k in klines]  # Close prices
            volumes = [float(k[5]) for k in klines]  # Volumes
            
            # Calculate indicators
            rsi = self._calculate_rsi(closes)
            macd_line, signal_line, macd_signal = self._calculate_macd(closes)
            
            # Determine trend
            sma_20 = sum(closes[-20:]) / 20
            sma_50 = sum(closes[-50:]) / min(50, len(closes))
            current_price = closes[-1]
            
            if current_price > sma_20 > sma_50:
                trend = 'BULLISH'
                strength = min((current_price - sma_50) / sma_50 * 10, 1.0)
            elif current_price < sma_20 < sma_50:
                trend = 'BEARISH'
                strength = min((sma_50 - current_price) / sma_50 * 10, 1.0)
            else:
                trend = 'NEUTRAL'
                strength = 0.5
            
            # Volume trend
            recent_vol = sum(volumes[-10:]) / 10
            older_vol = sum(volumes[-30:-10]) / 20
            if recent_vol > older_vol * 1.2:
                volume_trend = 'INCREASING'
            elif recent_vol < older_vol * 0.8:
                volume_trend = 'DECREASING'
            else:
                volume_trend = 'STABLE'
            
            return TimeframeData(
                timeframe=interval,
                trend=trend,
                strength=strength,
                rsi=rsi,
                macd_signal=macd_signal,
                volume_trend=volume_trend,
                last_update=time.time()
            )
        
        except Exception as e:
            self.logger.error(f"Error analyzing {symbol} {interval}: {e}")
            return None
    
    async def get_multi_timeframe_analysis(self, symbol: str) -> Dict[str, TimeframeData]:
        """Get analysis for multiple timeframes"""
        timeframes = ['1m', '5m', '15m']
        results = {}
        
        for interval in timeframes:
            data = await self.analyze_timeframe(symbol, interval)
            if data:
                results[interval] = data
        
        return results
    
    def get_combined_signal(self, mtf_data: Dict[str, TimeframeData]) -> Dict[str, Any]:
        """Combine multi-timeframe data into a single signal"""
        if not mtf_data:
            return {'signal': 'NEUTRAL', 'strength': 0.0, 'confidence': 0.0}
        
        # Weight timeframes: 15m (50%), 5m (30%), 1m (20%)
        weights = {'15m': 0.5, '5m': 0.3, '1m': 0.2}
        
        bullish_score = 0.0
        bearish_score = 0.0
        total_weight = 0.0
        
        for tf, data in mtf_data.items():
            weight = weights.get(tf, 0.2)
            total_weight += weight
            
            if data.trend == 'BULLISH':
                bullish_score += weight * data.strength
            elif data.trend == 'BEARISH':
                bearish_score += weight * data.strength
            
            # RSI confirmation
            if data.rsi < 30:  # Oversold
                bullish_score += weight * 0.3
            elif data.rsi > 70:  # Overbought
                bearish_score += weight * 0.3
            
            # MACD confirmation
            if data.macd_signal == 'BUY':
                bullish_score += weight * 0.2
            elif data.macd_signal == 'SELL':
                bearish_score += weight * 0.2
        
        # Normalize scores
        if total_weight > 0:
            bullish_score /= total_weight
            bearish_score /= total_weight
        
        # Determine signal
        if bullish_score > bearish_score and bullish_score > 0.6:
            signal = 'BUY'
            strength = bullish_score
        elif bearish_score > bullish_score and bearish_score > 0.6:
            signal = 'SELL'
            strength = bearish_score
        else:
            signal = 'NEUTRAL'
            strength = 0.5
        
        # Calculate confidence based on agreement across timeframes
        trends = [data.trend for data in mtf_data.values()]
        agreement = trends.count(trends[0]) / len(trends) if trends else 0
        confidence = agreement * strength
        
        return {
            'signal': signal,
            'strength': strength,
            'confidence': confidence,
            'timeframes': {tf: {'trend': data.trend, 'rsi': data.rsi} for tf, data in mtf_data.items()}
        }

class SimpleScalpingSignals:
    """Simple but effective scalping signal generator"""
    
    def __init__(self, ai_engine=None, trading_system=None, mtf_analyzer=None):
        self.price_history = {}
        self.volume_history = {}
        self.signal_count = 0
        self.last_signal_time = {}
        self.ai_engine = ai_engine  # AI engine for dynamic stop loss/take profit
        self.trading_system = trading_system  # Trading system for configurable SL/TP
        self.mtf_analyzer = mtf_analyzer  # Multi-timeframe analyzer
        
        # Optimized for balanced scalping - quality with reasonable frequency
        self.min_signal_interval = 10.0  # 10 seconds between signals per symbol
        self.momentum_threshold = 0.001  # 0.1% momentum (balanced)
        self.volume_threshold = 1.3  # 30% above average (balanced confirmation)
        
        # Multi-timeframe check interval (faster for scalping)
        self.last_mtf_check = {}
        self.mtf_check_interval = 30.0  # 30 seconds (faster MTF checks)
        
        self.logger = logging.getLogger(__name__)
    
    def _get_fallback_sl_tp(self, price: float, signal_type: str) -> tuple:
        """Get stop loss and take profit from dashboard settings or defaults"""
        # Try to get from trading system dashboard settings
        if self.trading_system and hasattr(self.trading_system, 'stop_loss_pct'):
            stop_pct = self.trading_system.stop_loss_pct
            take_pct = self.trading_system.take_profit_pct
        else:
            # Safe defaults (0.8% stop, 1.5% profit)
            stop_pct = 0.008
            take_pct = 0.015
        
        if signal_type == 'BUY':
            stop_loss = price * (1 - stop_pct)
            take_profit = price * (1 + take_pct)
        else:  # SELL
            stop_loss = price * (1 + stop_pct)
            take_profit = price * (1 - take_pct)
        
        return stop_loss, take_profit
    
    async def check_mtf_alignment(self, symbol: str, signal_type: str) -> tuple:
        """Check if multi-timeframe analysis aligns with signal"""
        if not self.mtf_analyzer:
            return True, 1.0  # No MTF analyzer, allow signal
        
        current_time = time.time()
        
        # Rate limit MTF checks (once per minute per symbol)
        if symbol in self.last_mtf_check:
            if current_time - self.last_mtf_check[symbol] < self.mtf_check_interval:
                return True, 1.0  # Use cached result
        
        try:
            # Get multi-timeframe analysis
            mtf_data = await self.mtf_analyzer.get_multi_timeframe_analysis(symbol)
            
            if not mtf_data:
                return True, 1.0  # No data, allow signal
            
            # Get combined signal
            combined = self.mtf_analyzer.get_combined_signal(mtf_data)
            
            self.last_mtf_check[symbol] = current_time
            
            # Check alignment
            mtf_signal = combined['signal']
            mtf_confidence = combined['confidence']
            
            # Log MTF analysis
            self.logger.info(f"📊 MTF Analysis for {symbol}:")
            for tf, data in combined['timeframes'].items():
                self.logger.info(f"   {tf}: {data['trend']} (RSI: {data['rsi']:.1f})")
            self.logger.info(f"   Combined: {mtf_signal} (confidence: {mtf_confidence:.2f})")
            
            # Check if MTF aligns with our signal
            if signal_type == 'BUY' and mtf_signal == 'BUY':
                return True, mtf_confidence  # Aligned, boost confidence
            elif signal_type == 'SELL' and mtf_signal == 'SELL':
                return True, mtf_confidence  # Aligned, boost confidence
            elif mtf_signal == 'NEUTRAL':
                return True, 0.8  # Neutral is okay, slight penalty
            else:
                # Conflicting signals - reject
                self.logger.warning(f"⚠️ MTF conflict for {symbol}: Signal={signal_type}, MTF={mtf_signal}")
                return False, 0.0
        
        except Exception as e:
            self.logger.debug(f"MTF check error for {symbol}: {e}")
            return True, 1.0  # Error, allow signal
    
    def process_tick(self, tick: SimpleTick) -> Optional[Dict]:
        """Process tick and generate signals"""
        symbol = tick.symbol
        price = tick.price
        volume = tick.volume
        current_time = time.time()
        
        # Rate limiting
        if current_time - self.last_signal_time.get(symbol, 0) < self.min_signal_interval:
            return None
        
        # Initialize history
        if symbol not in self.price_history:
            self.price_history[symbol] = []
            self.volume_history[symbol] = []
        
        # Store data
        self.price_history[symbol].append(price)
        self.volume_history[symbol].append(volume)
        
        # Keep last 20 points
        if len(self.price_history[symbol]) > 20:
            self.price_history[symbol].pop(0)
            self.volume_history[symbol].pop(0)
        
        # Need at least 10 points
        if len(self.price_history[symbol]) < 10:
            return None
        
        # Simple momentum calculation
        prices = self.price_history[symbol]
        volumes = self.volume_history[symbol]
        
        # Price momentum (current vs 5 periods ago)
        momentum = (prices[-1] - prices[-5]) / prices[-5] if len(prices) >= 5 else 0
        
        # Volume analysis
        avg_volume = sum(volumes[-5:]) / min(5, len(volumes))
        volume_ratio = volume / avg_volume if avg_volume > 0 else 1
        
        # Simple moving averages
        sma_short = sum(prices[-3:]) / 3 if len(prices) >= 3 else price
        sma_long = sum(prices[-10:]) / 10 if len(prices) >= 10 else price
        
        # Generate signal with BALANCED criteria (quality + quantity)
        signal_strength = 0.0
        signal_type = None
        reasoning = []
        
        # Momentum signal (primary driver)
        if momentum > self.momentum_threshold:
            signal_strength += 0.4
            signal_type = 'BUY'
            reasoning.append(f'Positive momentum: {momentum:.4f}')
        elif momentum < -self.momentum_threshold:
            signal_strength += 0.4
            signal_type = 'SELL'
            reasoning.append(f'Negative momentum: {momentum:.4f}')
        
        # Moving average signal (important confirmation)
        if price > sma_short > sma_long and signal_type == 'BUY':
            signal_strength += 0.25
            reasoning.append('MA bullish alignment')
        elif price < sma_short < sma_long and signal_type == 'SELL':
            signal_strength += 0.25
            reasoning.append('MA bearish alignment')
        
        # Volume confirmation (nice to have, not required)
        if volume_ratio > self.volume_threshold:
            signal_strength += 0.20
            reasoning.append(f'Volume spike: {volume_ratio:.2f}x')
        elif volume_ratio > 1.2:  # Lower threshold still adds some value
            signal_strength += 0.10
            reasoning.append(f'Volume elevated: {volume_ratio:.2f}x')
        
        # 24h change confirmation (bonus)
        if tick.change_24h > 1.5 and signal_type == 'BUY':
            signal_strength += 0.10
            reasoning.append(f'24h gain: {tick.change_24h:.1f}%')
        elif tick.change_24h < -1.5 and signal_type == 'SELL':
            signal_strength += 0.10
            reasoning.append(f'24h drop: {tick.change_24h:.1f}%')
        
        # MICRO-TREND INDICATORS (Enhanced for 0.28% TP accuracy)
        # 1. Price acceleration (momentum of momentum)
        if len(prices) >= 7:
            recent_momentum = [(prices[i] - prices[i-1]) / prices[i-1] for i in range(-5, 0)]
            acceleration = recent_momentum[-1] - recent_momentum[0]
            if signal_type == 'BUY' and acceleration > 0.0001:
                signal_strength += 0.08
                reasoning.append('Accelerating upward')
            elif signal_type == 'SELL' and acceleration < -0.0001:
                signal_strength += 0.08
                reasoning.append('Accelerating downward')
        
        # 2. Consecutive price moves (trend strength)
        if len(prices) >= 5:
            last_3_moves = [prices[i] > prices[i-1] for i in range(-3, 0)]
            if signal_type == 'BUY' and sum(last_3_moves) >= 2:
                signal_strength += 0.07
                reasoning.append('Consecutive up-moves')
            elif signal_type == 'SELL' and sum(last_3_moves) <= 1:
                signal_strength += 0.07
                reasoning.append('Consecutive down-moves')
        
        # 3. Volatility squeeze breakout (tight range → expansion)
        if len(prices) >= 10:
            recent_range = max(prices[-5:]) - min(prices[-5:])
            previous_range = max(prices[-10:-5]) - min(prices[-10:-5])
            if previous_range > 0:
                range_expansion = recent_range / previous_range
                if range_expansion > 1.5 and momentum != 0:
                    signal_strength += 0.06
                    reasoning.append('Volatility breakout')
        
        # 4. EMA Crossover (fast scalping indicator)
        if len(prices) >= 12:
            ema_5 = self._calculate_ema(prices, 5)
            ema_12 = self._calculate_ema(prices, 12)
            if signal_type == 'BUY' and ema_5 > ema_12:
                signal_strength += 0.08
                reasoning.append('EMA bullish crossover')
            elif signal_type == 'SELL' and ema_5 < ema_12:
                signal_strength += 0.08
                reasoning.append('EMA bearish crossover')
        
        # 5. RSI Confirmation (overbought/oversold)
        if len(prices) >= 14:
            rsi = self._calculate_rsi(prices, 14)
            if signal_type == 'BUY' and 30 < rsi < 50:  # Oversold recovery
                signal_strength += 0.07
                reasoning.append(f'RSI recovery: {rsi:.1f}')
            elif signal_type == 'SELL' and 50 < rsi < 70:  # Overbought decline
                signal_strength += 0.07
                reasoning.append(f'RSI decline: {rsi:.1f}')
        
        # 6. Bollinger Bands Squeeze/Breakout
        if len(prices) >= 20:
            bb_upper, bb_lower, bb_middle = self._calculate_bollinger_bands(prices, 20)
            bb_width = (bb_upper - bb_lower) / bb_middle if bb_middle > 0 else 0
            if signal_type == 'BUY' and price > bb_middle and bb_width > 0.01:
                signal_strength += 0.06
                reasoning.append('BB bullish breakout')
            elif signal_type == 'SELL' and price < bb_middle and bb_width > 0.01:
                signal_strength += 0.06
                reasoning.append('BB bearish breakout')
        
        # 7. VWAP Alignment (institutional flow)
        if len(prices) >= 20 and len(volumes) >= 20:
            vwap = sum(p * v for p, v in zip(prices[-20:], volumes[-20:])) / sum(volumes[-20:])
            vwap_distance = (price - vwap) / vwap
            if signal_type == 'BUY' and vwap_distance > 0.001:  # Above VWAP
                signal_strength += 0.05
                reasoning.append('Above VWAP')
            elif signal_type == 'SELL' and vwap_distance < -0.001:  # Below VWAP
                signal_strength += 0.05
                reasoning.append('Below VWAP')
        
        # 8. AI micro-trend features (if available)
        if self.ai_engine and symbol in self.ai_engine.feature_history:
            if len(self.ai_engine.feature_history[symbol]) > 0:
                features = self.ai_engine.feature_history[symbol][-1]
                # Tick pressure alignment
                if signal_type == 'BUY' and features.tick_pressure > 0.3:
                    signal_strength += 0.05
                    reasoning.append(f'Tick pressure: {features.tick_pressure:.2f}')
                elif signal_type == 'SELL' and features.tick_pressure < -0.3:
                    signal_strength += 0.05
                    reasoning.append(f'Tick pressure: {features.tick_pressure:.2f}')
                
                # Order book imbalance alignment
                if signal_type == 'BUY' and features.order_book_imbalance > 0.2:
                    signal_strength += 0.04
                    reasoning.append('Buy pressure')
                elif signal_type == 'SELL' and features.order_book_imbalance < -0.2:
                    signal_strength += 0.04
                    reasoning.append('Sell pressure')
        
        # OPTIMIZED threshold for high-accuracy scalping
        # 0.75 = Strong signal with multiple confirmations
        # Requires at least 2-3 indicators aligned for trade
        if signal_strength < 0.75 or not signal_type:
            return None
        
        # Generate signal
        self.signal_count += 1
        self.last_signal_time[symbol] = current_time
        
        # Use ONLY dashboard settings - no AI calculations, no conditions
        stop_loss, take_profit = self._get_fallback_sl_tp(price, signal_type)
        
        return {
            'signal_type': signal_type,
            'strength': min(signal_strength, 1.0),
            'confidence': min(signal_strength * 1.1, 1.0),
            'entry_price': price,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'reasoning': reasoning,
            'momentum': momentum,
            'volume_ratio': volume_ratio,
            'change_24h': tick.change_24h
        }
    
    def _calculate_ema(self, prices: List[float], period: int) -> float:
        """Calculate Exponential Moving Average"""
        try:
            if len(prices) < period:
                return sum(prices) / len(prices) if prices else 0.0
            
            multiplier = 2 / (period + 1)
            ema = sum(prices[:period]) / period  # Start with SMA
            
            for price in prices[period:]:
                ema = (price * multiplier) + (ema * (1 - multiplier))
            
            return ema
        except:
            return 0.0
    
    def _calculate_bollinger_bands(self, prices: List[float], period: int = 20, std_dev: float = 2.0) -> tuple:
        """Calculate Bollinger Bands (upper, lower, middle)"""
        try:
            if len(prices) < period:
                avg = sum(prices) / len(prices) if prices else 0.0
                return avg, avg, avg
            
            recent_prices = prices[-period:]
            middle = sum(recent_prices) / period
            
            # Calculate standard deviation
            variance = sum((p - middle) ** 2 for p in recent_prices) / period
            std = variance ** 0.5
            
            upper = middle + (std_dev * std)
            lower = middle - (std_dev * std)
            
            return upper, lower, middle
        except:
            avg = sum(prices) / len(prices) if prices else 0.0
            return avg, avg, avg
    
    def _calculate_rsi(self, prices: List[float], period: int = 14) -> float:
        """Calculate RSI for SimpleScalpingSignals"""
        try:
            if len(prices) < period + 1:
                return 50.0
            
            deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
            gains = [d if d > 0 else 0 for d in deltas]
            losses = [-d if d < 0 else 0 for d in deltas]
            
            avg_gain = sum(gains[-period:]) / period
            avg_loss = sum(losses[-period:]) / period
            
            if avg_loss == 0:
                return 100.0
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return rsi
        except:
            return 50.0
