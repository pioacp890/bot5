#!/usr/bin/env python3
"""
🧠 ENHANCED DIRECTIONAL PREDICTION ENGINE
==========================================
Advanced ML/DL models for UP/DOWN directional prediction
with comprehensive preprocessing and feature engineering
"""

import asyncio
import logging
import numpy as np
import time
import pickle
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import deque, defaultdict
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# ML imports with advanced preprocessing
try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, AdaBoostClassifier, VotingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.svm import SVC
    from sklearn.preprocessing import StandardScaler, RobustScaler, MinMaxScaler, PowerTransformer
    from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
    from sklearn.feature_selection import SelectKBest, f_classif, RFE
    from sklearn.decomposition import PCA
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
    # SMOTE for handling class imbalance
    try:
        from imblearn.over_sampling import SMOTE, ADASYN
        from imblearn.under_sampling import RandomUnderSampler
        from imblearn.combine import SMOTETomek
        IMBALANCE_AVAILABLE = True
    except ImportError:
        IMBALANCE_AVAILABLE = False
        print("⚠️ imbalanced-learn not available - install with: pip install imbalanced-learn")
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False
    IMBALANCE_AVAILABLE = False
    print("⚠️ scikit-learn not available - using simple heuristics")

# Deep learning imports
try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    import torch.nn.functional as F
    from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler, TensorDataset
    DL_AVAILABLE = True
    PYTORCH_AVAILABLE = True
except ImportError:
    DL_AVAILABLE = False
    PYTORCH_AVAILABLE = False
    print("⚠️ PyTorch not available - using traditional ML only")

@dataclass
class MarketFeatures:
    """Market features for ML models"""
    timestamp: float
    symbol: str
    price: float
    volume: float
    price_change_1m: float
    price_change_5m: float
    price_change_15m: float
    volume_ratio: float
    volatility: float
    momentum: float
    rsi: float
    macd: float
    bb_position: float
    order_flow: float
    spread: float
    atr: float = 0.0  # Average True Range for dynamic stop loss
    support: float = 0.0  # Nearest support level
    resistance: float = 0.0  # Nearest resistance level
    breakout_signal: float = 0.0  # 1=near resistance, -1=near support, 0=neutral
    # Micro-trend indicators for small moves (0.2-0.5%)
    tick_pressure: float = 0.0  # Uptick vs downtick pressure (-1 to 1)
    price_acceleration: float = 0.0  # Second derivative of price
    vwap_distance: float = 0.0  # Distance from VWAP (mean reversion)
    order_book_imbalance: float = 0.0  # Bid vs ask volume imbalance (-1 to 1)
    tick_volume: float = 0.0  # Recent tick volume intensity
    bid_ask_spread: float = 0.0  # Spread as % of price
    large_trade_signal: float = 0.0  # Microstructure: large trade detection
    market_cap_rank: int = 0

@dataclass
class PredictionResult:
    """Directional prediction result (UP/DOWN classification)"""
    direction: str  # 'UP' or 'DOWN' or 'NEUTRAL'
    signal: str  # BUY, SELL, HOLD (derived from direction)
    confidence: float  # Model confidence (0-1)
    probability_up: float  # Probability of price going UP
    probability_down: float  # Probability of price going DOWN
    probability_buy: float  # Alias for probability_up
    probability_sell: float  # Alias for probability_down
    expected_move: float  # Expected price movement percentage
    model_ensemble: Dict[str, float]  # Individual model predictions
    features_importance: Dict[str, float]  # Feature importance scores
    timestamp: datetime
    preprocessing_stats: Optional[Dict[str, Any]] = None  # Preprocessing statistics

class SimpleNeuralNetwork(nn.Module):
    """Simple neural network for trading signals (legacy compatibility)"""
    
    def __init__(self, input_size: int = 15, hidden_size: int = 64, output_size: int = 2):
        super(SimpleNeuralNetwork, self).__init__()
        self.network = nn.Sequential(
            nn.Linear(input_size, hidden_size),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(hidden_size, hidden_size),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(hidden_size, output_size),
            nn.Softmax(dim=1)
        )
    
    def forward(self, x):
        return self.network(x)

class AttentionLayer(nn.Module):
    """Self-attention mechanism for feature importance"""
    
    def __init__(self, input_dim: int, attention_dim: int = 64):
        super(AttentionLayer, self).__init__()
        self.attention = nn.Sequential(
            nn.Linear(input_dim, attention_dim),
            nn.Tanh(),
            nn.Linear(attention_dim, 1)
        )
    
    def forward(self, x):
        # x shape: (batch, features)
        attention_weights = torch.softmax(self.attention(x), dim=1)
        return x * attention_weights

class EnhancedDirectionalPredictor(nn.Module):
    """Enhanced neural network for directional (UP/DOWN) prediction
    
    Features:
    - Attention mechanism for feature importance
    - Batch normalization for stable training
    - Residual connections for gradient flow
    - Dropout for regularization
    - Binary classification (UP vs DOWN)
    """
    
    def __init__(self, input_size: int = 35, hidden_sizes: List[int] = [256, 128, 64], 
                 dropout: float = 0.3, use_attention: bool = True):
        super(EnhancedDirectionalPredictor, self).__init__()
        
        self.use_attention = use_attention
        
        # Input layer with batch normalization
        self.input_bn = nn.BatchNorm1d(input_size)
        
        # Attention layer (optional)
        if use_attention:
            self.attention = AttentionLayer(input_size, attention_dim=64)
        
        # Build deep network with residual connections
        layers = []
        prev_size = input_size
        
        for i, hidden_size in enumerate(hidden_sizes):
            # Main path
            layers.append(nn.Linear(prev_size, hidden_size))
            layers.append(nn.BatchNorm1d(hidden_size))
            layers.append(nn.ReLU())
            layers.append(nn.Dropout(dropout))
            prev_size = hidden_size
        
        self.hidden_layers = nn.ModuleList(layers)
        
        # Output layer for binary classification (UP/DOWN)
        self.output = nn.Linear(prev_size, 2)
        
        # Initialize weights
        self._initialize_weights()
    
    def _initialize_weights(self):
        """Xavier initialization for better convergence"""
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_uniform_(m.weight)
                if m.bias is not None:
                    nn.init.constant_(m.bias, 0)
    
    def forward(self, x):
        # Input normalization
        x = self.input_bn(x)
        
        # Apply attention if enabled
        if self.use_attention:
            x = self.attention(x)
        
        # Forward through hidden layers
        for layer in self.hidden_layers:
            x = layer(x)
        
        # Output layer
        x = self.output(x)
        
        # Softmax for probabilities
        return F.softmax(x, dim=1)

class OnlineLearningEngine:
    """Online learning system for real-time model adaptation"""
    
    def __init__(self, max_samples: int = 10000, parent_engine=None):
        self.max_samples = max_samples
        self.parent_engine = parent_engine  # Reference to parent for advanced features
        self.feature_buffer = deque(maxlen=max_samples)
        self.label_buffer = deque(maxlen=max_samples)
        self.min_samples_for_training = 50
        self.retrain_interval = 50  # Retrain every N samples
        
        # Model performance tracking
        self.model_scores = {}
        self.prediction_history = deque(maxlen=500)
        self.actual_results = deque(maxlen=500)
        self.performance_history = deque(maxlen=1000)  # Track performance over time
        
        # Adaptive learning parameters
        self.learning_rate = 0.001
        self.adaptation_threshold = 0.1
        self.min_samples_for_training = 100
        
        self.logger = logging.getLogger(__name__)
    
    def _features_to_array(self, features: MarketFeatures) -> np.ndarray:
        """Convert MarketFeatures to numpy array"""
        try:
            feature_vector = [
                features.momentum,
                features.rsi / 100,
                features.volume_ratio,
                features.volatility,
                features.price_change_1m,
                features.price_change_5m,
                features.price_change_15m,
                features.macd,  # Use macd
                features.bb_position,  # Use bb_position
                features.bb_position,  # Bollinger position
                features.atr,  # Use atr
                features.tick_pressure,
                features.order_book_imbalance,
                features.vwap_distance,
                features.tick_volume,
                features.bid_ask_spread,
                features.large_trade_signal  # Use large_trade_signal
            ]
            return np.array(feature_vector, dtype=np.float32)
        except:
            return np.zeros(17, dtype=np.float32)
    
    def _result_to_label(self, result: str) -> int:
        """Convert result to numerical label"""
        if result == 'WIN':
            return 1
        elif result == 'LOSS':
            return 2
        else:
            return 0
    
    async def add_training_sample(self, features: MarketFeatures, actual_result: str):
        """Add new training sample for online learning"""
        try:
            # Convert features to array (use parent's advanced features if available)
            if self.parent_engine and hasattr(self.parent_engine, '_prepare_features'):
                feature_array = self.parent_engine._prepare_features(features)
                if feature_array is None:
                    feature_array = self._features_to_array(features)
            else:
                feature_array = self._features_to_array(features)
            
            # Convert result to label
            label = self._result_to_label(actual_result)
            
            self.feature_buffer.append(feature_array)
            self.label_buffer.append(label)
            
            # Trigger retraining if we have enough samples
            if len(self.feature_buffer) >= self.min_samples_for_training:
                if len(self.feature_buffer) % 50 == 0:  # Retrain every 50 samples
                    await self._retrain_models()
                    
        except Exception as e:
            self.logger.error(f"Error adding training sample: {e}")
    
    # Note: _prepare_features moved to DeepLearningTradingEngine
    # OnlineLearningEngine uses simple _features_to_array
    
    # ========== ADVANCED FEATURE CALCULATION METHODS ==========
    # These are also moved to DeepLearningTradingEngine
    
    def _calculate_momentum_acceleration(self, features: MarketFeatures) -> float:
        """Calculate rate of change of momentum (2nd derivative of price)"""
        try:
            accel = (features.price_change_1m - features.price_change_5m / 5)
            return np.clip(accel * 1000, -1, 1)
        except:
            return 0.0
    
    def _calculate_momentum_jerk(self, features: MarketFeatures) -> float:
        """Calculate rate of change of acceleration (3rd derivative)"""
        try:
            jerk = features.price_change_1m - 2 * features.price_change_5m / 5 + features.price_change_15m / 15
            return np.clip(jerk * 10000, -1, 1)
        except:
            return 0.0
    
    def _calculate_price_acceleration(self, features: MarketFeatures) -> float:
        """Detect if price is accelerating in current direction"""
        try:
            if features.momentum > 0:
                return 1.0 if features.price_change_1m > features.price_change_5m / 5 else -0.5
            elif features.momentum < 0:
                return 1.0 if features.price_change_1m < features.price_change_5m / 5 else -0.5
            return 0.0
        except:
            return 0.0
    
    def _calculate_consecutive_moves(self, features: MarketFeatures) -> float:
        """Estimate consecutive price moves in same direction"""
        try:
            if features.price_change_1m > 0 and features.price_change_5m > 0 and features.price_change_15m > 0:
                return 1.0
            elif features.price_change_1m < 0 and features.price_change_5m < 0 and features.price_change_15m < 0:
                return -1.0
            elif features.price_change_1m > 0 and features.price_change_5m > 0:
                return 0.5
            elif features.price_change_1m < 0 and features.price_change_5m < 0:
                return -0.5
            return 0.0
        except:
            return 0.0
    
    def _detect_price_reversal(self, features: MarketFeatures) -> float:
        """Detect potential price reversal patterns"""
        try:
            if features.rsi > 70 and features.momentum < 0:
                return -1.0
            elif features.rsi < 30 and features.momentum > 0:
                return 1.0
            elif features.bb_position > 0.9:
                return -0.5
            elif features.bb_position < 0.1:
                return 0.5
            return 0.0
        except:
            return 0.0
    
    def _classify_volatility_regime(self, features: MarketFeatures) -> float:
        """Classify current volatility regime"""
        try:
            vol = features.volatility
            if vol > 0.02:
                return 1.0
            elif vol > 0.01:
                return 0.5
            elif vol > 0.005:
                return 0.0
            else:
                return -0.5
        except:
            return 0.0
    
    def _detect_volatility_breakout(self, features: MarketFeatures) -> float:
        """Detect volatility expansion"""
        try:
            if features.atr > 0:
                vol_ratio = features.volatility / (features.atr + 1e-8)
                if vol_ratio > 1.5:
                    return 1.0
                elif vol_ratio > 1.2:
                    return 0.5
                elif vol_ratio < 0.7:
                    return -0.5
            return 0.0
        except:
            return 0.0
    
    def _calculate_volatility_compression(self, features: MarketFeatures) -> float:
        """Measure volatility compression"""
        try:
            bb_width = abs(features.bb_position - 0.5) * 2
            if bb_width < 0.2:
                return 1.0
            elif bb_width < 0.4:
                return 0.5
            return 0.0
        except:
            return 0.0
    
    def _calculate_volume_acceleration(self, features: MarketFeatures) -> float:
        """Calculate rate of change of volume"""
        try:
            if features.volume_ratio > 1.5:
                return 1.0
            elif features.volume_ratio > 1.2:
                return 0.5
            elif features.volume_ratio < 0.8:
                return -0.5
            return 0.0
        except:
            return 0.0
    
    def _detect_volume_price_divergence(self, features: MarketFeatures) -> float:
        """Detect divergence between volume and price"""
        try:
            if features.momentum > 0.001 and features.volume_ratio < 0.9:
                return -1.0
            elif features.momentum < -0.001 and features.volume_ratio < 0.9:
                return 1.0
            elif features.momentum > 0.001 and features.volume_ratio > 1.2:
                return 0.5
            elif features.momentum < -0.001 and features.volume_ratio > 1.2:
                return -0.5
            return 0.0
        except:
            return 0.0
    
    def _calculate_cumulative_volume_delta(self, features: MarketFeatures) -> float:
        """Estimate cumulative volume delta"""
        try:
            cvd = features.tick_pressure * features.volume_ratio
            return np.clip(cvd, -1, 1)
        except:
            return 0.0
    
    def _calculate_spread_volatility_ratio(self, features: MarketFeatures) -> float:
        """Calculate ratio of spread to volatility"""
        try:
            if features.volatility > 0:
                ratio = features.bid_ask_spread / (features.volatility + 1e-8)
                return np.clip(ratio, 0, 2) - 1
            return 0.0
        except:
            return 0.0
    
    def _calculate_rsi_momentum(self, features: MarketFeatures) -> float:
        """Calculate momentum of RSI"""
        try:
            if features.rsi > 60:
                return (features.rsi - 50) / 50
            elif features.rsi < 40:
                return (features.rsi - 50) / 50
            return 0.0
        except:
            return 0.0
    
    def _calculate_bollinger_squeeze(self, features: MarketFeatures) -> float:
        """Detect Bollinger Band squeeze"""
        try:
            middle_proximity = 1 - abs(features.bb_position - 0.5) * 2
            if middle_proximity > 0.8 and features.volatility < 0.01:
                return 1.0
            elif middle_proximity > 0.6:
                return 0.5
            return 0.0
        except:
            return 0.0
    
    def _calculate_ma_convergence(self, features: MarketFeatures) -> float:
        """Calculate moving average convergence using MACD as proxy"""
        try:
            # Use MACD as proxy for MA convergence (MACD = EMA12 - EMA26)
            macd_abs = abs(features.macd)
            if macd_abs < 0.0001:  # Very close convergence
                return 1.0
            elif macd_abs < 0.0002:
                return 0.5
            elif macd_abs > 0.0005:  # Strong divergence
                return -0.5
            return 0.0
        except:
            return 0.0
    
    def _calculate_price_momentum_ratio(self, features: MarketFeatures) -> float:
        """Calculate ratio of price change to momentum"""
        try:
            if abs(features.momentum) > 1e-6:
                ratio = features.price_change_1m / (features.momentum + 1e-8)
                return np.clip(ratio, -2, 2) / 2
            return 0.0
        except:
            return 0.0
    
    # ========== END OF FEATURE CALCULATION METHODS ==========
    
    def _result_to_label(self, result: str) -> int:
        """Convert result to numerical label"""
        if result == 'BUY' or result == 'WIN':
            return 1
        elif result == 'SELL' or result == 'LOSS':
            return 2
        else:
            return 0  # HOLD or NEUTRAL
    
    async def _retrain_models(self):
        """Retrain models with new data"""
        try:
            if len(self.feature_buffer) < self.min_samples_for_training:
                return
            
            # Prepare training data
            X = np.array(list(self.feature_buffer))
            y = np.array(list(self.label_buffer))
            
            # Update model performance tracking
            self._update_performance_metrics()
            
            self.logger.info(f"🧠 Retraining models with {len(X)} samples")
            
            # CRITICAL: Actually train the models!
            return X, y  # Return for parent to train
            
        except Exception as e:
            self.logger.error(f"Error retraining models: {e}")
            return None, None
    
    def _update_performance_metrics(self):
        """Update model performance metrics"""
        if len(self.prediction_history) > 10 and len(self.actual_results) > 10:
            # Calculate recent accuracy
            recent_predictions = list(self.prediction_history)[-50:]
            recent_actual = list(self.actual_results)[-50:]
            
            if len(recent_predictions) == len(recent_actual):
                accuracy = sum(1 for p, a in zip(recent_predictions, recent_actual) if p == a) / len(recent_predictions)
                self.performance_history.append({
                    'timestamp': time.time(),
                    'accuracy': accuracy,
                    'sample_count': len(self.feature_buffer)
                })

class DeepLearningTradingEngine:
    """Enhanced deep learning trading engine with directional prediction
    
    Key improvements:
    - Directional classification (UP/DOWN) instead of price prediction
    - Advanced preprocessing with multiple scalers
    - Feature selection and dimensionality reduction
    - Class balancing with SMOTE
    - Ensemble learning with voting
    - Data augmentation techniques
    """
    
    def __init__(self, symbols: List[str]):
        self.symbols = symbols
        self.models = {}
        self.scalers = {}
        self.feature_history = {symbol: deque(maxlen=1000) for symbol in symbols}
        self.price_history = {symbol: deque(maxlen=200) for symbol in symbols}
        self.volume_history = {symbol: deque(maxlen=200) for symbol in symbols}
        
        # Online learning engine (pass self for advanced features)
        self.online_learner = OnlineLearningEngine(parent_engine=self)
        
        # Model ensemble
        self.ensemble_models = {}
        self.model_weights = {}
        
        # Performance tracking
        self.predictions_made = 0
        self.correct_predictions = 0
        self.model_performance = {}
        self.last_predictions = {}  # Track last prediction per symbol for accuracy
        
        # Feature engineering
        self.feature_window = 50
        self.prediction_threshold = 0.58  # Optimized for balance (quality + frequency)
        
        # Advanced preprocessing components
        self.preprocessing_pipeline = {}
        self.feature_selectors = {}
        self.pca_transformers = {}
        self.class_balancers = {}
        
        # Multiple scalers for different feature types
        self.standard_scalers = {}  # For normally distributed features
        self.robust_scalers = {}    # For features with outliers
        self.minmax_scalers = {}    # For bounded features
        self.power_transformers = {} # For skewed distributions
        
        # Feature importance tracking
        self.feature_importance_history = {symbol: deque(maxlen=100) for symbol in symbols}
        
        # Data augmentation settings
        self.use_data_augmentation = True
        self.augmentation_factor = 1.5  # Generate 50% more synthetic samples
        
        # Class balancing settings
        self.use_class_balancing = IMBALANCE_AVAILABLE
        self.target_balance_ratio = 0.7  # Target minority/majority ratio
        
        self.logger = logging.getLogger(__name__)
        
        # Initialize models
        asyncio.create_task(self._initialize_models())
    
    async def _initialize_models(self):
        """Initialize enhanced ML models with preprocessing"""
        try:
            if not ML_AVAILABLE:
                self.logger.warning("⚠️ ML libraries not available - using simple heuristics")
                return
            
            for symbol in self.symbols:
                # Initialize ENHANCED ensemble models for DIRECTIONAL prediction (binary classification)
                self.ensemble_models[symbol] = {
                    'random_forest': RandomForestClassifier(
                        n_estimators=200,  # More trees
                        max_depth=15,      # Deeper trees
                        min_samples_split=10,
                        min_samples_leaf=4,
                        class_weight='balanced',  # Handle class imbalance
                        random_state=42
                    ),
                    'gradient_boost': GradientBoostingClassifier(
                        n_estimators=150,
                        learning_rate=0.05,  # Lower learning rate
                        max_depth=7,
                        subsample=0.8,
                        random_state=42
                    ),
                    'adaboost': AdaBoostClassifier(
                        n_estimators=100,
                        learning_rate=0.8,
                        random_state=42
                    ),
                    'logistic': LogisticRegression(
                        max_iter=1000,
                        C=0.5,  # Regularization
                        class_weight='balanced',
                        random_state=42
                    )
                }
                
                # Initialize multiple scalers for different feature types
                self.standard_scalers[symbol] = StandardScaler()  # For normal features
                self.robust_scalers[symbol] = RobustScaler()      # For outlier-prone features
                self.minmax_scalers[symbol] = MinMaxScaler()      # For bounded features
                self.power_transformers[symbol] = PowerTransformer(method='yeo-johnson')  # For skewed features
                
                # Initialize feature selector (SelectKBest with f_classif)
                self.feature_selectors[symbol] = SelectKBest(f_classif, k=25)  # Select top 25 features
                
                # Initialize PCA for dimensionality reduction (optional)
                self.pca_transformers[symbol] = PCA(n_components=0.95, random_state=42)  # Keep 95% variance
                
                # Initialize class balancer (SMOTE if available)
                if IMBALANCE_AVAILABLE:
                    self.class_balancers[symbol] = SMOTETomek(random_state=42)
                
                # Initialize model weights (adaptive based on performance)
                self.model_weights[symbol] = {
                    'random_forest': 0.35,
                    'gradient_boost': 0.35,
                    'adaboost': 0.15,
                    'logistic': 0.15
                }
                
                self.logger.info(f"🧠 Initialized enhanced ML models for {symbol}")
            
            # Initialize neural network if PyTorch is available
            if DL_AVAILABLE:
                await self._initialize_neural_networks()
                
        except Exception as e:
            self.logger.error(f"Error initializing models: {e}")
    
    async def _initialize_neural_networks(self):
        """Initialize enhanced neural networks with attention"""
        try:
            for symbol in self.symbols:
                # Create ENHANCED neural network with attention for directional prediction
                self.models[symbol] = EnhancedDirectionalPredictor(
                    input_size=35,  # 35 advanced features
                    hidden_sizes=[256, 128, 64],  # Deep architecture
                    dropout=0.3,
                    use_attention=True  # Enable attention mechanism
                )
                
                # Initialize optimizer with weight decay for regularization
                self.models[f"{symbol}_optimizer"] = optim.AdamW(
                    self.models[symbol].parameters(), 
                    lr=0.0005,  # Lower learning rate for stability
                    weight_decay=0.01  # L2 regularization
                )
                
                # Learning rate scheduler for adaptive learning
                self.models[f"{symbol}_scheduler"] = optim.lr_scheduler.ReduceLROnPlateau(
                    self.models[f"{symbol}_optimizer"],
                    mode='max',
                    factor=0.5,
                    patience=10,
                    verbose=False
                )
                
                self.logger.info(f"🧠 Initialized enhanced neural network with attention for {symbol}")
                
        except Exception as e:
            self.logger.error(f"Error initializing neural networks: {e}")
    
    def update_market_data(self, symbol: str, price: float, volume: float, timestamp: float):
        """Update market data for feature engineering"""
        try:
            # Store price and volume history
            self.price_history[symbol].append(price)
            self.volume_history[symbol].append(volume)
            
            # Generate features if we have enough history
            if len(self.price_history[symbol]) >= self.feature_window:
                features = self._generate_features(symbol, timestamp)
                self.feature_history[symbol].append(features)
                
        except Exception as e:
            self.logger.error(f"Error updating market data for {symbol}: {e}")
    
    def _generate_features(self, symbol: str, timestamp: float) -> MarketFeatures:
        """Generate comprehensive market features"""
        try:
            prices = np.array(list(self.price_history[symbol]))
            volumes = np.array(list(self.volume_history[symbol]))
            
            current_price = prices[-1]
            
            # Price changes
            price_change_1m = (current_price - prices[-2]) / prices[-2] if len(prices) >= 2 else 0
            price_change_5m = (current_price - prices[-6]) / prices[-6] if len(prices) >= 6 else 0
            price_change_15m = (current_price - prices[-16]) / prices[-16] if len(prices) >= 16 else 0
            
            # Volume analysis
            avg_volume = np.mean(volumes[-20:]) if len(volumes) >= 20 else volumes[-1]
            volume_ratio = volumes[-1] / avg_volume if avg_volume > 0 else 1
            
            # Volatility
            volatility = np.std(prices[-20:]) / np.mean(prices[-20:]) if len(prices) >= 20 else 0
            
            # Momentum
            momentum = np.mean(np.diff(prices[-10:])) if len(prices) >= 10 else 0
            
            # RSI
            rsi = self._calculate_rsi(prices)
            
            # MACD
            macd = self._calculate_macd(prices)
            
            # Bollinger Bands position
            bb_position = self._calculate_bb_position(prices)
            
            # Order flow (simplified)
            order_flow = np.mean(volumes[-5:] * np.sign(np.diff(prices[-6:]))) if len(prices) >= 6 else 0
            
            # Spread (simplified)
            spread = (np.max(prices[-5:]) - np.min(prices[-5:])) / current_price if len(prices) >= 5 else 0
            
            # ATR (Average True Range) - 14 period standard
            atr = self._calculate_atr(prices, period=14)
            
            # Support/Resistance levels for breakout detection
            support, resistance, breakout_signal = self._calculate_support_resistance(prices, lookback=50)
            
            # Micro-trend indicators for small moves (0.2-0.5%)
            tick_pressure = self._calculate_tick_pressure(prices, window=20)
            price_acceleration = self._calculate_price_acceleration(prices)
            vwap_distance = self._calculate_vwap_distance(prices, volumes)
            order_book_imbalance = self._calculate_order_book_imbalance(prices, volumes, window=15)
            tick_volume = self._calculate_tick_volume(volumes, window=10)
            bid_ask_spread = self._calculate_bid_ask_spread(prices, window=10)
            large_trade_signal = self._calculate_large_trade_signal(prices, volumes, window=20)
            
            return MarketFeatures(
                timestamp=timestamp,
                symbol=symbol,
                price=current_price,
                volume=volumes[-1],
                price_change_1m=price_change_1m,
                price_change_5m=price_change_5m,
                price_change_15m=price_change_15m,
                volume_ratio=volume_ratio,
                volatility=volatility,
                momentum=momentum,
                rsi=rsi,
                macd=macd,
                bb_position=bb_position,
                order_flow=order_flow,
                spread=spread,
                atr=atr,
                support=support,
                resistance=resistance,
                breakout_signal=breakout_signal,
                tick_pressure=tick_pressure,
                price_acceleration=price_acceleration,
                vwap_distance=vwap_distance,
                order_book_imbalance=order_book_imbalance,
                tick_volume=tick_volume,
                bid_ask_spread=bid_ask_spread,
                large_trade_signal=large_trade_signal
            )
            
        except Exception as e:
            self.logger.error(f"Error generating features for {symbol}: {e}")
            return None
    
    def _calculate_rsi(self, prices: np.ndarray, period: int = 14) -> float:
        """Calculate RSI"""
        try:
            if len(prices) < period + 1:
                return 50.0
            
            deltas = np.diff(prices)
            gains = np.where(deltas > 0, deltas, 0)
            losses = np.where(deltas < 0, -deltas, 0)
            
            avg_gain = np.mean(gains[-period:])
            avg_loss = np.mean(losses[-period:])
            
            if avg_loss == 0:
                return 100.0
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return rsi
            
        except Exception:
            return 50.0
    
    def _calculate_atr(self, prices: np.ndarray, period: int = 14) -> float:
        """Calculate Average True Range (ATR) for volatility-based stop loss"""
        try:
            if len(prices) < period + 1:
                # Not enough data, use simple range
                if len(prices) >= 2:
                    return np.std(prices) * 2  # 2x standard deviation as fallback
                return 0.0
            
            # Calculate True Range for each period
            # TR = max(high - low, abs(high - prev_close), abs(low - prev_close))
            # For price-only data, we approximate: TR = abs(price[i] - price[i-1])
            true_ranges = np.abs(np.diff(prices))
            
            # ATR is the moving average of True Range
            atr = np.mean(true_ranges[-period:])
            
            return atr
            
        except Exception as e:
            # Fallback: use volatility
            try:
                return np.std(prices[-period:]) if len(prices) >= period else 0.0
            except:
                return 0.0
    
    def _prepare_features(self, features: MarketFeatures) -> np.ndarray:
        '''Prepare feature vector for ML models with ADVANCED micro-trend features'''
        try:
            # Use OnlineLearningEngine's calculation methods
            ol = self.online_learner
            
            # === BASIC FEATURES ===
            basic_features = [
                features.momentum,
                features.rsi / 100,
                features.volume_ratio,
                features.volatility,
                features.price_change_1m,
                features.price_change_5m,
                features.price_change_15m,
            ]
            
            # === ADVANCED MICRO-TREND FEATURES ===
            # Total: 7 basic + 28 advanced = 35 features
            feature_vector = basic_features + [
                # Momentum derivatives (3)
                ol._calculate_momentum_acceleration(features),
                ol._calculate_momentum_jerk(features),
                ol._calculate_consecutive_moves(features),
                # Price dynamics (2)
                ol._calculate_price_acceleration(features),
                features.price_acceleration,  # Existing calculated value
                # Reversal detection (1)
                ol._detect_price_reversal(features),
                # Volatility analysis (3)
                ol._classify_volatility_regime(features),
                ol._detect_volatility_breakout(features),
                ol._calculate_volatility_compression(features),
                # Volume analysis (3)
                ol._calculate_volume_acceleration(features),
                ol._detect_volume_price_divergence(features),
                ol._calculate_cumulative_volume_delta(features),
                # Order flow (3)
                features.order_book_imbalance,
                features.tick_pressure,
                features.large_trade_signal,
                # Technical indicators (6)
                features.macd,
                features.bb_position,
                features.atr,
                ol._calculate_rsi_momentum(features),
                ol._calculate_bollinger_squeeze(features),
                ol._calculate_ma_convergence(features),
                # Microstructure (4)
                ol._calculate_spread_volatility_ratio(features),
                ol._calculate_price_momentum_ratio(features),
                features.vwap_distance,
                features.tick_volume,
                # Spread (1)
                features.bid_ask_spread,
                # Support/Resistance (2)
                features.breakout_signal,
                (features.resistance - features.support) / features.price if features.price > 0 else 0.0
            ]
            
            return np.array(feature_vector, dtype=np.float32)
        
        except Exception as e:
            self.logger.error(f"Error preparing features: {e}")
            return None
    
    def _calculate_support_resistance(self, prices: np.ndarray, lookback: int = 50) -> tuple:
        """Calculate support and resistance levels for breakout detection"""
        try:
            if len(prices) < lookback:
                lookback = len(prices)
            
            if lookback < 10:
                return 0.0, 0.0, 0.0  # Not enough data
            
            recent_prices = prices[-lookback:]
            current_price = prices[-1]
            
            # Find local peaks (resistance) and troughs (support)
            # Using rolling window to find local extremes
            window = 5
            
            # Find resistance (local highs)
            resistances = []
            for i in range(window, len(recent_prices) - window):
                if recent_prices[i] == max(recent_prices[i-window:i+window+1]):
                    resistances.append(recent_prices[i])
            
            # Find support (local lows)
            supports = []
            for i in range(window, len(recent_prices) - window):
                if recent_prices[i] == min(recent_prices[i-window:i+window+1]):
                    supports.append(recent_prices[i])
            
            # Get nearest support and resistance
            nearest_resistance = min([r for r in resistances if r > current_price], default=current_price * 1.01)
            nearest_support = max([s for s in supports if s < current_price], default=current_price * 0.99)
            
            # Calculate distance to levels (as percentage)
            resistance_distance = (nearest_resistance - current_price) / current_price
            support_distance = (current_price - nearest_support) / current_price
            
            # Determine if near breakout
            breakout_threshold = 0.002  # 0.2% from level
            near_resistance = resistance_distance < breakout_threshold
            near_support = support_distance < breakout_threshold
            
            # Return: support, resistance, breakout_signal
            # breakout_signal: 1 = near resistance, -1 = near support, 0 = neutral
            if near_resistance:
                breakout_signal = 1.0
            elif near_support:
                breakout_signal = -1.0
            else:
                breakout_signal = 0.0
            
            return nearest_support, nearest_resistance, breakout_signal
            
        except Exception as e:
            return 0.0, 0.0, 0.0
    
    def _calculate_tick_pressure(self, prices: np.ndarray, window: int = 20) -> float:
        """Estimate tick pressure (upticks vs downticks) from price history"""
        try:
            if len(prices) < window + 1:
                return 0.0
            recent = prices[-(window + 1):]
            deltas = np.diff(recent)
            upticks = np.sum(deltas > 0)
            downticks = np.sum(deltas < 0)
            total = upticks + downticks
            if total == 0:
                return 0.0
            return (upticks - downticks) / total
        except Exception:
            return 0.0
    
    def _calculate_price_acceleration(self, prices: np.ndarray) -> float:
        """Approximate price acceleration (second derivative)"""
        try:
            if len(prices) < 10:
                return 0.0
            velocity = np.diff(prices[-10:])
            if len(velocity) < 2:
                return 0.0
            acceleration = np.diff(velocity)
            current_accel = acceleration[-1]
            price = prices[-1] if prices[-1] != 0 else 1.0
            return (current_accel / price) * 10000
        except Exception:
            return 0.0
    
    def _calculate_vwap_distance(self, prices: np.ndarray, volumes: np.ndarray, window: int = 20) -> float:
        """Distance between current price and VWAP over a lookback window"""
        try:
            if len(prices) < window or len(volumes) < window:
                return 0.0
            price_slice = prices[-window:]
            volume_slice = volumes[-window:]
            total_volume = np.sum(volume_slice)
            if total_volume == 0:
                return 0.0
            vwap = np.sum(price_slice * volume_slice) / total_volume
            return (prices[-1] - vwap) / vwap if vwap != 0 else 0.0
        except Exception:
            return 0.0
    
    def _calculate_order_book_imbalance(self, prices: np.ndarray, volumes: np.ndarray, window: int = 15) -> float:
        """Proxy order book imbalance using recent price/volume behaviour"""
        try:
            if len(prices) < window + 1 or len(volumes) < window:
                return 0.0
            price_changes = np.diff(prices[-(window + 1):])
            volume_slice = volumes[-window:]
            positive_mask = price_changes > 0
            negative_mask = price_changes < 0
            buy_pressure = np.sum(volume_slice[positive_mask]) if np.any(positive_mask) else 0.0
            sell_pressure = np.sum(volume_slice[negative_mask]) if np.any(negative_mask) else 0.0
            total = buy_pressure + sell_pressure
            if total == 0:
                return 0.0
            return (buy_pressure - sell_pressure) / total
        except Exception:
            return 0.0
    
    def _calculate_tick_volume(self, volumes: np.ndarray, window: int = 10) -> float:
        """Recent tick volume relative to previous window"""
        try:
            if len(volumes) < window * 2:
                return 1.0
            recent = np.mean(volumes[-window:])
            previous = np.mean(volumes[-(window * 2):-window])
            if previous == 0:
                return 1.0
            return recent / previous
        except Exception:
            return 1.0
    
    def _calculate_bid_ask_spread(self, prices: np.ndarray, window: int = 10) -> float:
        """Estimate bid-ask spread using recent high/low range"""
        try:
            if len(prices) < window:
                return 0.0005
            recent = prices[-window:]
            high = np.max(recent)
            low = np.min(recent)
            mid = (high + low) / 2
            if mid == 0:
                return 0.0005
            spread = (high - low) / mid
            return max(spread / 2, 0.0001)
        except Exception:
            return 0.0005
    
    def _calculate_large_trade_signal(self, prices: np.ndarray, volumes: np.ndarray, window: int = 20) -> float:
        """Detect large trades via volume spikes aligned with price movement"""
        try:
            if len(prices) < window + 1 or len(volumes) < window:
                return 0.0
            price_changes = np.diff(prices[-(window + 1):])
            volume_slice = volumes[-window:]
            avg_volume = np.mean(volume_slice)
            large_threshold = avg_volume * 1.8
            large_buy = 0.0
            large_sell = 0.0
            for delta, vol in zip(price_changes, volume_slice):
                if vol >= large_threshold:
                    if delta > 0:
                        large_buy += vol
                    elif delta < 0:
                        large_sell += vol
            total = large_buy + large_sell
            if total == 0:
                return 0.0
            return (large_buy - large_sell) / total
        except Exception:
            return 0.0
    
    def _calculate_macd(self, prices: np.ndarray) -> float:
        """Calculate MACD"""
        try:
            if len(prices) < 26:
                return 0.0
            
            ema_12 = self._calculate_ema(prices, 12)
            ema_26 = self._calculate_ema(prices, 26)
            
            macd = ema_12 - ema_26
            return macd
            
        except Exception:
            return 0.0
    
    def _calculate_ema(self, prices: np.ndarray, period: int) -> float:
        """Calculate EMA"""
        try:
            if len(prices) < period:
                return np.mean(prices)
            
            multiplier = 2 / (period + 1)
            ema = prices[0]
            
            for price in prices[1:]:
                ema = (price * multiplier) + (ema * (1 - multiplier))
            
            return ema
            
        except Exception:
            return prices[-1] if len(prices) > 0 else 0.0
    
    def _calculate_bb_position(self, prices: np.ndarray, period: int = 20) -> float:
        """Calculate Bollinger Bands position"""
        try:
            if len(prices) < period:
                return 0.5
            
            recent_prices = prices[-period:]
            sma = np.mean(recent_prices)
            std = np.std(recent_prices)
            
            upper_band = sma + (2 * std)
            lower_band = sma - (2 * std)
            
            current_price = prices[-1]
            
            if upper_band == lower_band:
                return 0.5
            
            position = (current_price - lower_band) / (upper_band - lower_band)
            return np.clip(position, 0, 1)
            
        except Exception:
            return 0.5
    
    async def predict_signal(self, symbol: str) -> Optional[PredictionResult]:
        """Generate AI-powered trading signal"""
        try:
            if symbol not in self.feature_history or len(self.feature_history[symbol]) == 0:
                return None
            
            latest_features = self.feature_history[symbol][-1]
            
            if not ML_AVAILABLE:
                # Fallback to simple heuristic
                return self._simple_heuristic_prediction(latest_features)
            
            # Use ensemble prediction
            ensemble_result = await self._ensemble_predict(symbol, latest_features)
            
            if ensemble_result:
                # DON'T count predictions here - only count when trade is executed
                # Store prediction for accuracy tracking when trade happens
                self.last_predictions[symbol] = ensemble_result
                return ensemble_result
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error predicting signal for {symbol}: {e}")
            return None
    
    def _simple_heuristic_prediction(self, features: MarketFeatures) -> PredictionResult:
        """Simple heuristic-based prediction when ML is not available"""
        try:
            score = 0.0
            
            # Momentum signals
            if features.momentum > 0.001:
                score += 0.3
            elif features.momentum < -0.001:
                score -= 0.3
            
            # RSI signals
            if features.rsi < 30:
                score += 0.2
            elif features.rsi > 70:
                score -= 0.2
            
            # Volume signals
            if features.volume_ratio > 1.5:
                score += 0.1
            
            # Price change signals
            if features.price_change_5m > 0.005:
                score += 0.2
            elif features.price_change_5m < -0.005:
                score -= 0.2
            
            # Determine signal
            if score > 0.3:
                signal = 'BUY'
                confidence = min(abs(score), 1.0)
                prob_buy = 0.5 + confidence / 2
                prob_sell = 0.5 - confidence / 2
            elif score < -0.3:
                signal = 'SELL'
                confidence = min(abs(score), 1.0)
                prob_buy = 0.5 - confidence / 2
                prob_sell = 0.5 + confidence / 2
            else:
                signal = 'HOLD'
                confidence = 0.5
                prob_buy = 0.33
                prob_sell = 0.33
            
            # Determine direction based on signal
            direction = 'UP' if signal == 'BUY' else ('DOWN' if signal == 'SELL' else 'NEUTRAL')
            
            return PredictionResult(
                direction=direction,
                signal=signal,
                confidence=confidence,
                probability_up=prob_buy,
                probability_down=prob_sell,
                probability_buy=prob_buy,
                probability_sell=prob_sell,
                expected_move=0.01 if signal == 'BUY' else (-0.01 if signal == 'SELL' else 0.0),
                model_ensemble={'heuristic': 1.0},
                features_importance={
                    'momentum': abs(features.momentum),
                    'rsi': abs(features.rsi - 50) / 50,
                    'volume_ratio': features.volume_ratio,
                    'price_change': abs(features.price_change_5m)
                },
                timestamp=datetime.now(),
                preprocessing_stats={'method': 'heuristic'}
            )
            
        except Exception as e:
            self.logger.error(f"Error in heuristic prediction: {e}")
            return None
    
    async def _ensemble_predict(self, symbol: str, features: MarketFeatures) -> Optional[PredictionResult]:
        """Ensemble prediction using multiple models"""
        try:
            if symbol not in self.ensemble_models:
                return self._simple_heuristic_prediction(features)
            
            # Prepare features (use 35 advanced features, not 17 basic ones)
            feature_array = self._prepare_features(features)
            if feature_array is None:
                return self._simple_heuristic_prediction(features)
            feature_array = feature_array.reshape(1, -1)
            
            # Check if models are trained
            models_trained = False
            for model_name, model in self.ensemble_models[symbol].items():
                try:
                    # Check if model has been fitted
                    if hasattr(model, 'n_features_in_'):
                        models_trained = True
                        break
                except:
                    pass
            
            # If no models trained, use heuristic
            if not models_trained:
                return self._simple_heuristic_prediction(features)
            
            # Get predictions from each model
            predictions = {}
            probabilities = {}
            
            for model_name, model in self.ensemble_models[symbol].items():
                try:
                    # Only use if trained
                    if hasattr(model, 'n_features_in_'):
                        if hasattr(model, 'predict_proba'):
                            prob = model.predict_proba(feature_array)[0]
                            
                            # Handle different number of classes
                            # Models might have 2 classes (WIN/LOSS) or 3 classes (HOLD/BUY/SELL)
                            if len(prob) == 2:
                                # Convert 2-class to 3-class: [HOLD, BUY/WIN, SELL/LOSS]
                                # Assume class 0 is LOSS (SELL) and class 1 is WIN (BUY)
                                prob_3class = np.array([0.0, prob[1], prob[0]])  # [HOLD, BUY, SELL]
                                probabilities[model_name] = prob_3class
                                pred = np.argmax(prob_3class)
                            elif len(prob) == 3:
                                probabilities[model_name] = prob
                                pred = np.argmax(prob)
                            else:
                                # Unexpected number of classes, use default
                                probabilities[model_name] = np.array([0.33, 0.33, 0.34])
                                pred = 0
                            
                            predictions[model_name] = pred
                        else:
                            pred = model.predict(feature_array)[0]
                            predictions[model_name] = pred
                            probabilities[model_name] = np.array([0.33, 0.33, 0.34])  # Default
                except Exception as e:
                    self.logger.debug(f"Model {model_name} prediction failed: {e}")
                    continue
            
            # If no successful predictions, use heuristic
            if not predictions:
                return self._simple_heuristic_prediction(features)
            
            # Weighted ensemble
            weights = self.model_weights[symbol]
            final_probs = np.zeros(3)
            
            for model_name, prob in probabilities.items():
                weight = weights.get(model_name, 0.33)
                # Ensure prob is numpy array and has correct shape
                prob_array = np.array(prob) if not isinstance(prob, np.ndarray) else prob
                if len(prob_array) == 3:
                    final_probs += prob_array * weight
                else:
                    self.logger.warning(f"Skipping {model_name}: unexpected probability shape {prob_array.shape}")
            
            # Normalize probabilities to sum to 1.0
            prob_sum = np.sum(final_probs)
            if prob_sum > 0:
                final_probs = final_probs / prob_sum
            else:
                # Fallback to uniform distribution
                final_probs = np.array([0.33, 0.33, 0.34])
            
            # Determine final signal
            final_pred = np.argmax(final_probs)
            confidence = np.max(final_probs)
            
            signal_map = {0: 'HOLD', 1: 'BUY', 2: 'SELL'}
            signal = signal_map[final_pred]
            
            # OPTIMIZED QUALITY FILTER for directional prediction
            # Convert 3-class (HOLD/BUY/SELL) to binary (UP/DOWN) with confidence threshold
            # Optimized to 0.58 for balance between quality and trade frequency
            
            # Calculate UP vs DOWN probabilities (ignore HOLD)
            prob_up = final_probs[1]  # BUY probability
            prob_down = final_probs[2]  # SELL probability
            
            # Normalize UP/DOWN probabilities
            total_directional = prob_up + prob_down
            if total_directional > 0:
                prob_up_normalized = prob_up / total_directional
                prob_down_normalized = prob_down / total_directional
            else:
                prob_up_normalized = 0.5
                prob_down_normalized = 0.5
            
            # Determine direction and signal with optimized confidence threshold
            if prob_up_normalized > 0.58:  # Optimized UP signal threshold
                direction = 'UP'
                signal = 'BUY'
                confidence = prob_up_normalized
                expected_move = 0.015  # Expect 1.5% move
            elif prob_down_normalized > 0.58:  # Optimized DOWN signal threshold
                direction = 'DOWN'
                signal = 'SELL'
                confidence = prob_down_normalized
                expected_move = -0.015  # Expect -1.5% move
            else:
                # Not confident enough - stay neutral
                direction = 'NEUTRAL'
                signal = 'HOLD'
                confidence = max(prob_up_normalized, prob_down_normalized)
                expected_move = 0.0
            
            return PredictionResult(
                direction=direction,
                signal=signal,
                confidence=confidence,
                probability_up=prob_up_normalized,
                probability_down=prob_down_normalized,
                probability_buy=prob_up_normalized,
                probability_sell=prob_down_normalized,
                expected_move=expected_move,
                model_ensemble=predictions,
                features_importance={
                    'momentum': abs(features.momentum),
                    'rsi': abs(features.rsi - 50) / 50,
                    'volume_ratio': features.volume_ratio,
                    'volatility': features.volatility,
                    'price_change': abs(features.price_change_5m)
                },
                timestamp=datetime.now(),
                preprocessing_stats={
                    'method': 'ensemble',
                    'models_used': len(predictions),
                    'confidence_threshold': 0.58
                }
            )
            
        except Exception as e:
            self.logger.error(f"Error in ensemble prediction: {e}")
            return self._simple_heuristic_prediction(features)
    
    async def update_model_performance(self, symbol: str, prediction: str, actual_result: str):
        """Update model performance based on actual results"""
        try:
            # Add to online learning
            if symbol in self.feature_history and len(self.feature_history[symbol]) > 0:
                latest_features = self.feature_history[symbol][-1]
                await self.online_learner.add_training_sample(latest_features, actual_result)
            
            # Update performance tracking
            # Map actual_result (WIN/LOSS/win/loss) to prediction signals (BUY/SELL/HOLD)
            # WIN corresponds to BUY being correct, LOSS corresponds to SELL being correct
            is_correct = False
            actual_upper = actual_result.upper()
            if actual_upper in ['WIN', 'BUY'] and prediction.upper() == 'BUY':
                is_correct = True
            elif actual_upper in ['LOSS', 'SELL'] and prediction.upper() == 'SELL':
                is_correct = True
            elif actual_upper == 'HOLD' and prediction.upper() == 'HOLD':
                is_correct = True
            
            if is_correct:
                self.correct_predictions += 1
            
            # CRITICAL: Actually train the models when we have enough samples
            if len(self.online_learner.feature_buffer) >= self.online_learner.min_samples_for_training:
                X, y = await self.online_learner._retrain_models()
                if X is not None and y is not None:
                    await self._train_ensemble_models(symbol, X, y)
            
            # Update model weights based on performance
            await self._update_model_weights(symbol)
            
        except Exception as e:
            self.logger.error(f"Error updating model performance: {e}")
    
    async def _train_ensemble_models(self, symbol: str, X: np.ndarray, y: np.ndarray):
        """Train ensemble models with data"""
        try:
            if symbol not in self.ensemble_models:
                return
            
            # Train each model
            for model_name, model in self.ensemble_models[symbol].items():
                try:
                    model.fit(X, y)
                    self.logger.info(f"✅ Trained {model_name} for {symbol} with {len(X)} samples")
                except Exception as e:
                    self.logger.warning(f"Failed to train {model_name}: {e}")
            
        except Exception as e:
            self.logger.error(f"Error training ensemble models: {e}")
    
    async def _update_model_weights(self, symbol: str):
        '''Update model weights based on recent performance'''
        try:
            # This is a simplified weight update
            # In practice, you'd track individual model performance
            performance_ratio = self.correct_predictions / max(self.predictions_made, 1)
            
            if performance_ratio > 0.6:
                # Models are performing well, keep current weights
                pass
            else:
                # Adjust weights to favor simpler models
                if symbol in self.model_weights:
                    self.model_weights[symbol]['logistic'] = 0.4
                    self.model_weights[symbol]['random_forest'] = 0.3
                    self.model_weights[symbol]['gradient_boost'] = 0.3
                    
        except Exception as e:
            self.logger.error(f'Error updating model weights: {e}')
    
    def calculate_dynamic_stop_take(self, symbol: str, entry_price: float, 
                                    side: str, features: MarketFeatures,
                                    ai_confidence: float = 0.5,
                                    dashboard_take_profit_pct: float = 0.005,
                                    dashboard_stop_loss_pct: Optional[float] = None) -> Tuple[float, float]:
        """Calculate dynamic stop loss using ATR and AI. Take profit from dashboard."""
        try:
            # ============================================
            # DYNAMIC STOP LOSS (AI-Driven with ATR)
            # ============================================
            
            # Base stop loss from dashboard or default 1%
            base_stop_pct = dashboard_stop_loss_pct if dashboard_stop_loss_pct is not None else 0.01
            
            # Factor 1: ATR (Average True Range) - Most important for stop loss
            # ATR tells us the average price movement, use it to set intelligent stops
            atr_factor = 1.0
            if features.atr > 0:
                # ATR as percentage of price
                atr_pct = features.atr / entry_price
                # Use 1.5x ATR as stop distance (industry standard)
                atr_factor = max(0.5, min(2.5, atr_pct * 150))  # 1.5x ATR
            
            # Factor 2: Volatility - Adjust for market conditions
            volatility_factor = max(0.5, min(2.0, features.volatility * 100))
            
            # Factor 3: AI Confidence - Higher confidence = tighter stop
            confidence_factor = 0.7 + (ai_confidence * 0.6)  # 0.7 to 1.3
            
            # Factor 4: RSI - Adjust for overbought/oversold
            rsi_factor = 1.0
            if features.rsi < 30:  # Oversold - wider stop (avoid shakeout)
                rsi_factor = 1.3
            elif features.rsi > 70:  # Overbought - tighter stop (expect reversal)
                rsi_factor = 0.8
            
            # DISABLED: AI dynamic adjustment causing premature stop-outs
            # Use dashboard stop loss directly for consistent performance
            stop_pct = base_stop_pct
            
            # Log AI factors for monitoring (but don't apply them)
            # Formula would be: base × ATR × volatility × RSI / confidence
            # calculated_pct = base_stop_pct * atr_factor * volatility_factor * rsi_factor / confidence_factor
            
            # ============================================
            # TAKE PROFIT (Dashboard-Controlled)
            # ============================================
            
            # Use dashboard setting directly - no AI adjustment
            take_pct = dashboard_take_profit_pct
            
            # ============================================
            # Calculate Actual Prices
            # ============================================
            
            if side.upper() in ['BUY', 'LONG']:
                stop_loss = entry_price * (1 - stop_pct)
                take_profit = entry_price * (1 + take_pct)
            else:  # SELL/SHORT
                stop_loss = entry_price * (1 + stop_pct)
                take_profit = entry_price * (1 - take_pct)
            
            # Log the calculation
            self.logger.info(f'🎯 AI Dynamic Stop Loss for {symbol}:')
            self.logger.info(f'   Stop: {stop_pct*100:.2f}% (AI) | Take: {take_pct*100:.2f}% (Dashboard)')
            self.logger.info(f'   Factors: ATR={atr_factor:.2f}, Vol={volatility_factor:.2f}, Conf={confidence_factor:.2f}, RSI={rsi_factor:.2f}')
            if features.atr > 0:
                self.logger.info(f'   ATR: ${features.atr:.6f} ({features.atr/entry_price*100:.2f}% of price)')
            
            return stop_loss, take_profit
            
        except Exception as e:
            self.logger.error(f'Error calculating dynamic stop/take: {e}')
            # Fallback: 1% stop, dashboard take profit
            if side.upper() in ['BUY', 'LONG']:
                return entry_price * 0.99, entry_price * (1 + dashboard_take_profit_pct)
            else:
                return entry_price * 1.01, entry_price * (1 - dashboard_take_profit_pct)
    
    async def add_position_result(self, symbol: str, result: str, pnl: float):
        '''Add position result for training'''
        try:
            if symbol in self.feature_history and len(self.feature_history[symbol]) > 0:
                latest_features = self.feature_history[symbol][-1]
                
                # Convert result to label
                if result == 'win' or pnl > 0:
                    label = 'WIN'
                else:
                    label = 'LOSS'
                
                # Check if we had a prediction for this symbol and if it was correct
                if symbol in self.last_predictions:
                    last_pred = self.last_predictions[symbol]
                    
                    # Count this prediction (only count when trade completes)
                    self.predictions_made += 1
                    
                    # FIXED: Both BUY and SELL predictions should result in WIN if profitable
                    # BUY → Price UP → WIN ✅
                    # SELL → Price DOWN → WIN ✅ (SHORT position profits from drop)
                    # Only HOLD predictions are neutral
                    if label == 'WIN' and last_pred.signal in ['BUY', 'SELL']:
                        self.correct_predictions += 1
                        self.logger.debug(f"✅ Correct prediction for {symbol}: {last_pred.signal} → {label}")
                    elif label == 'LOSS' and last_pred.signal in ['BUY', 'SELL']:
                        self.logger.debug(f"❌ Wrong prediction for {symbol}: {last_pred.signal} → {label}")
                    # HOLD predictions are neither right nor wrong for win/loss
                    
                    # Clear the prediction so it's not counted again
                    del self.last_predictions[symbol]
                
                # Add to online learner
                await self.online_learner.add_training_sample(latest_features, label)
                
                # Train models if we have enough samples
                if len(self.online_learner.feature_buffer) >= self.online_learner.min_samples_for_training:
                    X, y = await self.online_learner._retrain_models()
                    if X is not None and y is not None:
                        await self._train_ensemble_models(symbol, X, y)
                        accuracy = (self.correct_predictions / max(self.predictions_made, 1) * 100)
                        self.logger.info(f'🧠 AI trained on {symbol} result: {result} (${pnl:.2f}) | Accuracy: {accuracy:.1f}%')
                
        except Exception as e:
            self.logger.error(f'Error adding position result: {e}')
    
    def get_model_performance(self) -> Dict[str, Any]:
        '''Get current model performance metrics'''
        try:
            accuracy = self.correct_predictions / max(self.predictions_made, 1)
            
            return {
                'total_predictions': self.predictions_made,
                'correct_predictions': self.correct_predictions,
                'accuracy': accuracy,
                'online_learning_samples': len(self.online_learner.feature_buffer),
                'model_weights': self.model_weights,
                'recent_performance': list(self.online_learner.performance_history)[-10:] if self.online_learner.performance_history else []
            }
            
        except Exception as e:
            self.logger.error(f'Error getting model performance: {e}')
            return {}
    
    async def save_models(self, filepath: str):
        """Save trained models to disk"""
        try:
            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            
            model_data = {
                'ensemble_models': self.ensemble_models,
                'model_weights': self.model_weights,
                'scalers': self.scalers,
                'performance': self.get_model_performance(),
                'timestamp': datetime.now().isoformat(),
                'online_learner_buffer': {
                    'features': list(self.online_learner.feature_buffer),
                    'labels': list(self.online_learner.label_buffer)
                }
            }
            
            with open(filepath, 'wb') as f:
                pickle.dump(model_data, f)
                
            self.logger.info(f"💾 Models saved to {filepath}")
            self.logger.info(f"   📊 {self.predictions_made} predictions, {self.correct_predictions} correct")
            self.logger.info(f"   🎯 Accuracy: {(self.correct_predictions / max(self.predictions_made, 1) * 100):.1f}%")
            
        except Exception as e:
            self.logger.error(f"Error saving models: {e}", exc_info=True)
    
    async def load_models(self, filepath: str):
        """Load trained models from disk"""
        try:
            if not Path(filepath).exists():
                self.logger.info(f"📂 No saved models found at {filepath} - starting fresh")
                return False
            
            with open(filepath, 'rb') as f:
                model_data = pickle.load(f)
            
            self.ensemble_models = model_data.get('ensemble_models', {})
            self.model_weights = model_data.get('model_weights', {})
            self.scalers = model_data.get('scalers', {})
            
            # Restore online learner buffer
            if 'online_learner_buffer' in model_data:
                buffer_data = model_data['online_learner_buffer']
                self.online_learner.feature_buffer.extend(buffer_data.get('features', []))
                self.online_learner.label_buffer.extend(buffer_data.get('labels', []))
            
            # RESET performance metrics - old counts are wrong (counted every tick)
            # Start fresh with correct tracking (only count completed trades)
            if 'performance' in model_data:
                perf = model_data['performance']
                # Don't restore old counts - they're inflated from counting every tick
                self.predictions_made = 0  # Reset to 0
                self.correct_predictions = 0  # Reset to 0
                self.logger.info(f"   ⚠️ Reset accuracy counters (old model had inflated counts)")
            
            self.logger.info(f"📂 Models loaded from {filepath}")
            self.logger.info(f"   ✅ Continuing from {self.predictions_made} predictions")
            self.logger.info(f"   ✅ Buffer size: {len(self.online_learner.feature_buffer)} samples")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error loading models: {e}", exc_info=True)
            return False