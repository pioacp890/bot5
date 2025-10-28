#!/usr/bin/env python3
"""
🔥 IMPROVED REAL TRADING SYSTEM
===============================
Simplified, reliable trading system with better error handling
"""

import asyncio
import logging
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from collections import defaultdict
from dotenv import load_dotenv

from .simple_binance_connector import SimpleBinanceConnector, SimpleScalpingSignals, SimpleTick

@dataclass
class SimplePosition:
    """Simple position tracking"""
    symbol: str
    side: str
    quantity: float
    entry_price: float
    current_price: float
    pnl: float
    entry_time: datetime
    stop_loss: float
    take_profit: float
    # Trailing stop fields (ONLY activates after partial exit!)
    trailing_stop_enabled: bool = False  # Disabled until partial exit
    best_price: float = 0.0  # Best price seen since entry
    trailing_stop_distance: float = 0.001  # Will be set from dashboard settings
    # Partial exit fields
    partial_exit_enabled: bool = True
    partial_exit_percent: float = 0.6  # Will be set from dashboard settings
    partial_exit_done: bool = False
    original_quantity: float = 0.0
    
    def update_pnl(self, current_price: float):
        self.current_price = current_price
        if self.side == 'LONG':
            self.pnl = (current_price - self.entry_price) * self.quantity
        else:
            self.pnl = (self.entry_price - current_price) * self.quantity

class SimpleRiskManager:
    """Simple risk management"""
    
    def __init__(self, initial_balance: float, max_daily_loss: float = 100.0):
        self.initial_balance = initial_balance
        self.current_balance = initial_balance
        self.max_daily_loss = max_daily_loss
        self.daily_pnl = 0.0
        self.total_pnl = 0.0
        self.max_positions = 10  # Increased for better diversification with 50 symbols
        
    def can_open_position(self, position_size: float, current_positions: int) -> bool:
        """Check if position can be opened"""
        if current_positions >= self.max_positions:
            print(f"❌ Max positions reached: {current_positions}/{self.max_positions}")
            return False
        if self.daily_pnl <= -self.max_daily_loss:
            print(f"❌ Daily loss limit: ${self.daily_pnl:.2f}/-${self.max_daily_loss:.2f}")
            return False
        # Position size limit removed - use dashboard settings instead
        return True
    
    def update_balance(self, pnl: float):
        """Update balance"""
        self.daily_pnl += pnl
        self.total_pnl += pnl
        self.current_balance = self.initial_balance + self.total_pnl

class ImprovedTradingSystem:
    """Improved, simplified trading system"""
    
    def __init__(self, ai_engine=None, symbols=None, dashboard_settings=None):
        # Load environment
        load_dotenv()
        
        # Get API credentials
        self.api_key = os.getenv('BINANCE_TESTNET_API_KEY') or os.getenv('BINANCE_API_KEY')
        self.api_secret = os.getenv('BINANCE_TESTNET_API_SECRET') or os.getenv('BINANCE_API_SECRET')
        self.use_testnet = os.getenv('USE_TESTNET', 'true').lower() == 'true'
        
        if not self.api_key or not self.api_secret:
            raise ValueError("❌ API credentials not found! Please configure .env file")
        
        # Initialize logger FIRST before any code that uses it
        self.logger = logging.getLogger(__name__)
        
        # AI engine for training (CRITICAL FIX!)
        self.ai_engine = ai_engine
        
        # Initialize components
        self.binance = SimpleBinanceConnector(self.api_key, self.api_secret, self.use_testnet)
        
        # Initialize multi-timeframe analyzer
        try:
            from binance.client import Client
            from .simple_binance_connector import MultiTimeframeAnalyzer
            binance_client = Client(self.api_key, self.api_secret, testnet=self.use_testnet)
            self.mtf_analyzer = MultiTimeframeAnalyzer(binance_client, use_testnet=self.use_testnet)
            self.logger.info("✅ Multi-timeframe analyzer initialized")
        except Exception as e:
            self.logger.warning(f"⚠️ MTF analyzer failed to initialize: {e}")
            self.mtf_analyzer = None
        
        # Pass AI engine, self, and MTF analyzer to signal generator
        # Note: trading_system will be set after __init__ completes
        self.scalping_engine = SimpleScalpingSignals(
            ai_engine=ai_engine, 
            trading_system=None,
            mtf_analyzer=self.mtf_analyzer
        )
        
        # Dashboard settings (configurable parameters)
        self.dashboard_settings = dashboard_settings or {}
        
        # Trading configuration - Use provided symbols or default to 30
        if symbols is not None:
            self.symbols = symbols
        else:
            # Default symbols - Extended to 30 for diversification
            self.symbols = [
                # Major cryptocurrencies
                'BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'XRPUSDT', 'ADAUSDT',
                'DOGEUSDT', 'SOLUSDT', 'MATICUSDT', 'DOTUSDT', 'LTCUSDT',
                # DeFi tokens
                'AVAXUSDT', 'LINKUSDT', 'UNIUSDT', 'ATOMUSDT', 'ETCUSDT',
                # Layer 1/2
                'NEARUSDT', 'ALGOUSDT', 'VETUSDT', 'FTMUSDT', 'SANDUSDT',
                # Meme/Popular
                'SHIBUSDT', 'PEPEUSDT', 'FLOKIUSDT',
                # Others
                'APTUSDT', 'ARBUSDT', 'OPUSDT', 'INJUSDT', 'SUIUSDT',
                'RNDRUSDT', 'STXUSDT'
            ]
        
        # Trading parameters - Use dashboard settings or defaults
        self.position_size_usd = self.dashboard_settings.get('position_size', float(os.getenv('BASE_POSITION_USD', 100)))
        self.leverage = self.dashboard_settings.get('leverage', 1)
        self.stop_loss_pct = self.dashboard_settings.get('stop_loss', 0.8) / 100  # Convert % to decimal
        self.take_profit_pct = self.dashboard_settings.get('take_profit', 1.5) / 100  # Convert % to decimal
        self.max_concurrent_positions = self.dashboard_settings.get('max_concurrent', 5)
        
        # Trading state
        self.is_trading = False
        self.positions: Dict[str, SimplePosition] = {}
        self.risk_manager = None
        
        # Performance tracking
        self.total_trades = 0
        self.winning_trades = 0
        self.start_time = time.time()
        
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('logs/improved_trading.log'),
                logging.StreamHandler()
            ]
        )
        # Logger already initialized earlier
        
        self.logger.info("🔥 Improved Trading System initialized")
        self.logger.info(f"   Environment: {'TESTNET' if self.use_testnet else 'LIVE'}")
        self.logger.info(f"   Symbols: {len(self.symbols)} symbols")
        self.logger.info(f"   Position Size: ${self.position_size_usd}")
        self.logger.info(f"   Leverage: {self.leverage}x")
        self.logger.info(f"   Stop Loss: {self.stop_loss_pct*100:.2f}%")
        self.logger.info(f"   Take Profit: {self.take_profit_pct*100:.2f}%")
        self.logger.info(f"   Max Concurrent: {self.max_concurrent_positions}")
        
        # Connect signal generator to trading system for settings access
        self.scalping_engine.trading_system = self
    
    async def initialize(self):
        """Initialize the system"""
        self.logger.info("🚀 Initializing Improved Trading System...")
        
        # Initialize Binance connector
        await self.binance.initialize()
        
        # Get account balance
        balance = await self.binance.get_account_balance()
        
        # Initialize risk manager
        self.risk_manager = SimpleRiskManager(
            initial_balance=balance,
            max_daily_loss=float(os.getenv('MAX_DAILY_LOSS', 100))
        )
        
        # Set tick callback
        self.binance.tick_callback = self._on_tick
        
        self.logger.info(f"✅ System initialized - Balance: ${balance:.2f}")
        return balance
    
    async def _on_tick(self, tick: SimpleTick):
        """Process incoming tick data"""
        try:
            # Update AI engine with market data (CRITICAL for features and predictions!)
            if self.ai_engine:
                self.ai_engine.update_market_data(
                    symbol=tick.symbol,
                    price=tick.price,
                    volume=tick.volume,
                    timestamp=tick.timestamp / 1000  # Convert to seconds
                )
            
            # Update positions
            if tick.symbol in self.positions:
                self.positions[tick.symbol].update_pnl(tick.price)
                
                # Notify dashboard of position update if it exists
                if hasattr(self, 'dashboard'):
                    await self._notify_dashboard_update()
            
            # Generate signals if trading
            if self.is_trading:
                signal = self.scalping_engine.process_tick(tick)
                
                # OPTIMIZED: Balanced threshold for quality trades with reasonable frequency
                # 0.70 threshold provides good signal quality while allowing trades
                # Momentum filter ensures we only trade on real moves (0.5% minimum)
                if signal and signal['strength'] >= 0.70 and abs(signal.get('momentum', 0)) > 0.005:
                    # Check multi-timeframe alignment
                    mtf_aligned, mtf_confidence = await self.scalping_engine.check_mtf_alignment(
                        tick.symbol, signal['signal_type']
                    )
                    
                    if mtf_aligned:
                        # Adjust signal strength based on MTF confidence
                        signal['strength'] = signal['strength'] * mtf_confidence
                        signal['mtf_confirmed'] = True
                        signal['mtf_confidence'] = mtf_confidence
                        
                        await self._process_signal(tick.symbol, signal, tick.price)
                        
                        # Notify dashboard of new signal
                        if hasattr(self, 'dashboard'):
                            await self._notify_dashboard_signal(tick.symbol, signal)
                    else:
                        self.logger.debug(f"⏭️ Signal rejected for {tick.symbol} - MTF not aligned")
                    
        except Exception as e:
            self.logger.error(f"❌ Error processing tick for {tick.symbol}: {e}")
    
    async def _notify_dashboard_update(self):
        """Notify dashboard of updates"""
        try:
            if hasattr(self, 'dashboard') and self.dashboard:
                # Dashboard will pull updates on its own schedule
                pass
        except Exception as e:
            self.logger.debug(f"Dashboard notification error: {e}")
    
    async def _notify_dashboard_signal(self, symbol: str, signal: Dict):
        """Notify dashboard of new signal"""
        try:
            if hasattr(self, 'dashboard') and self.dashboard:
                signal_data = {
                    'symbol': symbol,
                    'signal_type': signal['signal_type'],
                    'strength': signal['strength'],
                    'timestamp': datetime.now().isoformat()
                }
                self.dashboard.signal_history.append(signal_data)
        except Exception as e:
            self.logger.debug(f"Dashboard signal notification error: {e}")
    
    async def _process_signal(self, symbol: str, signal: Dict, current_price: float):
        """Process trading signal"""
        try:
            # Skip if already in position
            if symbol in self.positions:
                self.logger.debug(f"⏭️ Skipping {symbol} - already in position")
                return
            
            # Risk check
            if not self.risk_manager.can_open_position(self.position_size_usd, len(self.positions)):
                self.logger.warning(f"🚫 Risk check FAILED for {symbol}: positions={len(self.positions)}/{self.risk_manager.max_positions}, size=${self.position_size_usd}")
                return
            
            # Calculate quantity
            quantity = self.position_size_usd / current_price
            quantity = round(quantity, 3)
            
            if quantity < 0.001:
                self.logger.warning(f"🚫 Quantity too small for {symbol}: {quantity} (min 0.001)")
                return
            
            self.logger.info(f"🚀 EXECUTING ORDER: {symbol} {signal['signal_type']} {quantity}")
            self.logger.info(f"   Signal: {signal['strength']:.3f} | {', '.join(signal['reasoning'][:2])}")
            
            # Execute order
            order_result = await self.binance.place_market_order(
                symbol=symbol,
                side=signal['signal_type'],
                quantity=quantity
            )
            
            if order_result:
                # Create position
                position = SimplePosition(
                    symbol=symbol,
                    side='LONG' if signal['signal_type'] == 'BUY' else 'SHORT',
                    quantity=quantity,
                    entry_price=current_price,
                    current_price=current_price,
                    pnl=0.0,
                    entry_time=datetime.now(),
                    stop_loss=signal['stop_loss'],
                    take_profit=signal['take_profit'],
                    original_quantity=quantity  # Track original for partial exits
                )
                
                self.positions[symbol] = position
                self.total_trades += 1
                
                # Calculate distances for clarity
                if position.side == 'LONG':
                    stop_dist = (position.entry_price - position.stop_loss) / position.entry_price * 100
                    tp_dist = (position.take_profit - position.entry_price) / position.entry_price * 100
                else:
                    stop_dist = (position.stop_loss - position.entry_price) / position.entry_price * 100
                    tp_dist = (position.entry_price - position.take_profit) / position.entry_price * 100
                
                self.logger.info(f"✅ POSITION OPENED: {symbol} {position.side}")
                self.logger.info(f"   Entry: ${position.entry_price:.4f}")
                self.logger.info(f"   Stop: ${position.stop_loss:.4f} (-{stop_dist:.2f}%)")
                self.logger.info(f"   Target: ${position.take_profit:.4f} (+{tp_dist:.2f}%)")
                self.logger.info(f"   Risk/Reward: {stop_dist:.2f}% / {tp_dist:.2f}% = {stop_dist/tp_dist:.2f}:1")
                
        except Exception as e:
            self.logger.error(f"❌ Signal processing failed: {e}")
    
    async def _check_exits(self):
        """Check exit conditions with trailing stop support"""
        try:
            for symbol, position in list(self.positions.items()):
                should_close = False
                reason = ""
                
                # Get configurable max hold time
                max_hold_time = getattr(self, 'max_hold_minutes', 15)
                
                # INSTANT CLOSE: Exit immediately on ANY negative P&L (even -0.01%)
                if position.pnl < 0:
                    should_close = True
                    pnl_pct = (position.pnl / (position.entry_price * position.quantity)) * 100
                    reason = f"Negative P&L ({pnl_pct:.2f}%)"
                    self.logger.warning(f"⚡ INSTANT CLOSE: {symbol} went negative ${position.pnl:.2f}")
                    await self._close_position(symbol, reason)
                    continue  # Skip other checks
                
                # Update trailing stop if enabled
                if position.trailing_stop_enabled:
                    # Track best price
                    if position.side == 'LONG':
                        if position.current_price > position.best_price:
                            position.best_price = position.current_price
                            # Move stop loss up (never down)
                            new_stop = position.best_price * (1 - position.trailing_stop_distance)
                            if new_stop > position.stop_loss:
                                old_stop = position.stop_loss
                                position.stop_loss = new_stop
                                self.logger.debug(f"📈 Trailing stop updated for {symbol}: ${old_stop:.4f} → ${new_stop:.4f}")
                    else:  # SHORT
                        if position.current_price < position.best_price or position.best_price == 0:
                            position.best_price = position.current_price
                            # Move stop loss down (never up)
                            new_stop = position.best_price * (1 + position.trailing_stop_distance)
                            if new_stop < position.stop_loss or position.stop_loss == 0:
                                old_stop = position.stop_loss
                                position.stop_loss = new_stop
                                self.logger.debug(f"📉 Trailing stop updated for {symbol}: ${old_stop:.4f} → ${new_stop:.4f}")
                
                # Stop loss check
                if ((position.side == 'LONG' and position.current_price <= position.stop_loss) or
                    (position.side == 'SHORT' and position.current_price >= position.stop_loss)):
                    should_close = True
                    # Only report "Trailing stop" if it was actually enabled
                    if position.trailing_stop_enabled and position.best_price != 0:
                        if position.side == 'LONG':
                            trailing_activated = position.best_price > position.entry_price
                        else:
                            trailing_activated = position.best_price < position.entry_price
                        reason = "Trailing stop" if trailing_activated else "Stop loss"
                    else:
                        reason = "Stop loss"
                
                # Take profit check with PARTIAL EXIT support
                elif ((position.side == 'LONG' and position.current_price >= position.take_profit) or
                      (position.side == 'SHORT' and position.current_price <= position.take_profit)):
                    
                    # First TP hit: Partial exit if enabled
                    if position.partial_exit_enabled and not position.partial_exit_done:
                        await self._partial_exit(symbol, position.partial_exit_percent)
                        # Don't close position, just mark partial exit done
                        # Remaining position will trail
                        continue
                    else:
                        # Either partial exit disabled OR already done → close remaining
                        should_close = True
                        reason = "Take profit" if not position.partial_exit_done else "Trailing take profit"
                
                # Time limit check
                elif datetime.now() - position.entry_time > timedelta(minutes=max_hold_time):
                    should_close = True
                    reason = "Time limit"
                
                if should_close:
                    await self._close_position(symbol, reason)
                    
        except Exception as e:
            self.logger.error(f"❌ Error checking exits: {e}")
    
    async def _partial_exit(self, symbol: str, exit_percent: float):
        """Execute partial exit (e.g., 60% at first TP)"""
        try:
            position = self.positions[symbol]
            
            # Calculate exit quantity
            if position.original_quantity == 0:
                position.original_quantity = position.quantity
            
            exit_quantity = position.original_quantity * exit_percent
            close_side = 'SELL' if position.side == 'LONG' else 'BUY'
            
            self.logger.info(f"📤 PARTIAL EXIT: {symbol} - {exit_percent*100:.0f}% at TP")
            
            # Execute partial close
            order_result = await self.binance.place_market_order(
                symbol=symbol,
                side=close_side,
                quantity=exit_quantity
            )
            
            if order_result:
                # Calculate partial P&L
                partial_pnl = position.pnl * exit_percent
                self.risk_manager.update_balance(partial_pnl)
                
                if partial_pnl > 0:
                    self.winning_trades += 1
                
                # Update position
                position.quantity = position.original_quantity * (1 - exit_percent)
                position.partial_exit_done = True
                
                # ACTIVATE TRAILING STOP after partial exit
                position.trailing_stop_enabled = True
                position.best_price = position.current_price  # Initialize best price
                
                self.logger.info(f"✅ PARTIAL EXIT COMPLETE: {symbol}")
                self.logger.info(f"   Closed: {exit_percent*100:.0f}% (${partial_pnl:.2f})")
                self.logger.info(f"   Remaining: {(1-exit_percent)*100:.0f}%")
                self.logger.info(f"   🎯 TRAILING STOP ACTIVATED: {position.trailing_stop_distance*100:.2f}%")
                self.logger.info(f"   Total P&L: ${self.risk_manager.total_pnl:.2f}")
            else:
                self.logger.warning(f"⚠️ Partial exit failed for {symbol}")
                
        except Exception as e:
            self.logger.error(f"❌ Partial exit error for {symbol}: {e}")
    
    async def _close_position(self, symbol: str, reason: str):
        """Close position with better error handling"""
        try:
            position = self.positions[symbol]
            close_side = 'SELL' if position.side == 'LONG' else 'BUY'
            
            self.logger.info(f"🔒 CLOSING POSITION: {symbol} - {reason}")
            
            # Execute close order
            order_result = await self.binance.place_market_order(
                symbol=symbol,
                side=close_side,
                quantity=position.quantity
            )
            
            if order_result:
                # Update metrics
                final_pnl = position.pnl
                self.risk_manager.update_balance(final_pnl)
                
                if final_pnl > 0:
                    self.winning_trades += 1
                
                # Train AI with actual result (CRITICAL FIX!)
                if self.ai_engine and hasattr(self.ai_engine, 'add_position_result'):
                    try:
                        # Determine result
                        result = 'win' if final_pnl > 0 else 'loss'
                        # Train AI (async call)
                        asyncio.create_task(
                            self.ai_engine.add_position_result(symbol, result, final_pnl)
                        )
                        self.logger.debug(f"🧠 AI trained: {symbol} = {result} ({final_pnl:.2f})")
                    except Exception as e:
                        self.logger.debug(f"AI training error: {e}")
                
                # Remove position
                del self.positions[symbol]
                
                self.logger.info(f"✅ POSITION CLOSED: {symbol}")
                self.logger.info(f"   P&L: ${final_pnl:.2f}")
                self.logger.info(f"   Reason: {reason}")
                self.logger.info(f"   Total P&L: ${self.risk_manager.total_pnl:.2f}")
                
            else:
                # Order failed but we still need to handle the position
                self.logger.warning(f"⚠️ Close order failed for {symbol}, but continuing...")
                
                # For critical situations (like emergency stop), force remove position
                if "emergency" in reason.lower() or "shutdown" in reason.lower():
                    final_pnl = position.pnl
                    self.risk_manager.update_balance(final_pnl)
                    del self.positions[symbol]
                    self.logger.warning(f"⚠️ POSITION FORCE CLOSED: {symbol} (P&L: ${final_pnl:.2f})")
                
        except Exception as e:
            self.logger.error(f"❌ Position close failed for {symbol}: {e}")
            
            # For critical situations, force close position to prevent stuck positions
            if symbol in self.positions and ("emergency" in reason.lower() or "shutdown" in reason.lower()):
                position = self.positions[symbol]
                final_pnl = position.pnl
                self.risk_manager.update_balance(final_pnl)
                del self.positions[symbol]
                self.logger.warning(f"⚠️ POSITION EMERGENCY CLOSED: {symbol} (P&L: ${final_pnl:.2f})")
    
    async def start_trading(self):
        """Start trading"""
        self.logger.info("🚀 STARTING IMPROVED TRADING SYSTEM")
        
        if not self.use_testnet:
            print("\n🚨 LIVE PRODUCTION MODE - REAL MONEY AT RISK! 🚨")
            confirm = input("Type 'YES' to confirm: ")
            if confirm != 'YES':
                return
        
        self.is_trading = True
        self.binance.is_connected = True
        
        try:
            # Start WebSocket stream
            stream_task = asyncio.create_task(
                self.binance.start_simple_stream(self.symbols)
            )
            
            # Start monitoring tasks
            async def exit_monitor():
                while self.is_trading:
                    await self._check_exits()
                    await asyncio.sleep(0.01)  # 10ms - ULTRA-FAST for instant negative P&L close
            
            async def performance_monitor():
                while self.is_trading:
                    await asyncio.sleep(60)
                    
                    uptime = time.time() - self.start_time
                    win_rate = (self.winning_trades / max(self.total_trades, 1)) * 100
                    
                    self.logger.info(f"📊 PERFORMANCE UPDATE:")
                    self.logger.info(f"   Uptime: {uptime/60:.1f} min")
                    self.logger.info(f"   Trades: {self.total_trades}")
                    self.logger.info(f"   Win Rate: {win_rate:.1f}%")
                    self.logger.info(f"   P&L: ${self.risk_manager.total_pnl:.2f}")
                    self.logger.info(f"   Active: {len(self.positions)}")
                    self.logger.info(f"   Signals: {self.scalping_engine.signal_count}")
            
            # Run all tasks
            await asyncio.gather(
                stream_task,
                asyncio.create_task(exit_monitor()),
                asyncio.create_task(performance_monitor()),
                return_exceptions=True
            )
            
        except KeyboardInterrupt:
            self.logger.info("⏹️ Trading stopped by user")
        finally:
            await self._shutdown()
    
    async def _shutdown(self):
        """Shutdown system"""
        self.logger.info("🔒 Shutting down system...")
        
        self.is_trading = False
        
        # Close positions
        for symbol in list(self.positions.keys()):
            await self._close_position(symbol, "System shutdown")
        
        # Close connections
        await self.binance.close()
        
        # Final report
        self._print_final_report()
    
    def _print_final_report(self):
        """Print final report"""
        uptime = time.time() - self.start_time
        win_rate = (self.winning_trades / max(self.total_trades, 1)) * 100
        
        print("\n" + "="*60)
        print("📊 IMPROVED TRADING SYSTEM REPORT")
        print("="*60)
        print(f"Environment: {'TESTNET' if self.use_testnet else 'LIVE'}")
        print(f"Session Duration: {uptime/60:.1f} minutes")
        print(f"Total Trades: {self.total_trades}")
        print(f"Winning Trades: {self.winning_trades}")
        print(f"Win Rate: {win_rate:.1f}%")
        print(f"Total P&L: ${self.risk_manager.total_pnl:.2f}")
        print(f"Signals Generated: {self.scalping_engine.signal_count}")
        print("="*60)
    
    async def test_connection(self):
        """Test connection"""
        try:
            balance = await self.binance.get_account_balance()
            
            print("✅ IMPROVED SYSTEM CONNECTION TEST PASSED")
            print(f"   Balance: ${balance:.2f}")
            print(f"   Environment: {'TESTNET' if self.use_testnet else 'LIVE'}")
            print(f"   Symbols: {', '.join(self.symbols)}")
            
            return True
            
        except Exception as e:
            print(f"❌ CONNECTION TEST FAILED: {e}")
            return False
    
    async def monitor_data_only(self):
        """Monitor data without trading"""
        print("📊 Starting improved data monitoring...")
        print("   Press Ctrl+C to stop")
        
        self.binance.is_connected = True
        
        # Set monitoring callback
        async def monitor_callback(tick: SimpleTick):
            print(f"📊 {tick.symbol}: ${tick.price:.4f} | Vol: {tick.volume:.0f} | 24h: {tick.change_24h:+.2f}%")
            
            # Show signals
            signal = self.scalping_engine.process_tick(tick)
            if signal:
                print(f"   ⚡ SIGNAL: {signal['signal_type']} | {signal['strength']:.3f} | {', '.join(signal['reasoning'][:2])}")
        
        self.binance.tick_callback = monitor_callback
        
        try:
            await self.binance.start_simple_stream(self.symbols)
        except KeyboardInterrupt:
            print("⏹️ Monitoring stopped")
        finally:
            await self.binance.close()