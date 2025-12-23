"""EDA agent for exploratory data analysis."""
import logging
import time
import pandas as pd
import numpy as np
from scipy import stats
from core.state import (
    AnalysisState,
    EDAResults,
    NumericSummary,
    CategoricalSummary,
    CorrelationPair
)

logger = logging.getLogger(__name__)


class EDAAgent:
    """Agent responsible for exploratory data analysis."""
    
    def __init__(self):
        """Initialize EDA agent."""
        logger.info("Initialized EDAAgent")
    
    def _analyze_numeric_columns(self, df: pd.DataFrame) -> list[NumericSummary]:
        """Analyze numeric columns.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            List of numeric summaries
        """
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        summaries = []
        
        for col in numeric_cols:
            col_data = df[col].dropna()
            
            if len(col_data) == 0:
                continue
            
            try:
                # Basic statistics
                desc = col_data.describe()
                
                # Calculate skewness and kurtosis
                skewness = stats.skew(col_data) if len(col_data) > 2 else None
                kurtosis = stats.kurtosis(col_data) if len(col_data) > 3 else None
                
                summary = NumericSummary(
                    column=str(col),
                    count=int(desc['count']),
                    mean=float(desc['mean']),
                    std=float(desc['std']),
                    min=float(desc['min']),
                    q25=float(desc['25%']),
                    median=float(desc['50%']),
                    q75=float(desc['75%']),
                    max=float(desc['max']),
                    skewness=float(skewness) if skewness is not None else None,
                    kurtosis=float(kurtosis) if kurtosis is not None else None
                )
                
                summaries.append(summary)
                
            except Exception as e:
                logger.warning(f"Error analyzing numeric column '{col}': {e}")
                continue
        
        return summaries
    
    def _analyze_categorical_columns(self, df: pd.DataFrame) -> list[CategoricalSummary]:
        """Analyze categorical columns.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            List of categorical summaries
        """
        # Include object and category dtypes
        categorical_cols = df.select_dtypes(include=['object', 'category']).columns
        summaries = []
        
        for col in categorical_cols:
            col_data = df[col].dropna()
            
            if len(col_data) == 0:
                continue
            
            try:
                unique_count = col_data.nunique()
                total_count = len(col_data)
                cardinality_ratio = unique_count / total_count if total_count > 0 else 0
                
                # Get top 10 values
                value_counts = col_data.value_counts().head(10)
                top_values = {str(k): int(v) for k, v in value_counts.items()}
                
                # Get mode
                mode_val = col_data.mode()
                mode = str(mode_val.iloc[0]) if len(mode_val) > 0 else None
                
                summary = CategoricalSummary(
                    column=str(col),
                    unique_count=unique_count,
                    top_values=top_values,
                    mode=mode,
                    cardinality_ratio=round(cardinality_ratio, 4)
                )
                
                summaries.append(summary)
                
            except Exception as e:
                logger.warning(f"Error analyzing categorical column '{col}': {e}")
                continue
        
        return summaries
    
    def _calculate_correlations(self, df: pd.DataFrame, threshold: float = 0.5) -> list[CorrelationPair]:
        """Calculate correlations between numeric columns.
        
        Args:
            df: DataFrame to analyze
            threshold: Minimum correlation threshold to report
            
        Returns:
            List of correlation pairs
        """
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        if len(numeric_cols) < 2:
            return []
        
        correlations = []
        
        try:
            # Calculate correlation matrix
            corr_matrix = df[numeric_cols].corr(method='pearson')
            
            # Extract significant correlations
            for i, col1 in enumerate(numeric_cols):
                for j, col2 in enumerate(numeric_cols):
                    if i < j:  # Only upper triangle
                        corr_val = corr_matrix.loc[col1, col2]
                        
                        if pd.notna(corr_val) and abs(corr_val) >= threshold:
                            correlations.append(CorrelationPair(
                                var1=str(col1),
                                var2=str(col2),
                                correlation=round(float(corr_val), 4),
                                method="pearson"
                            ))
            
            # Sort by absolute correlation value
            correlations.sort(key=lambda x: abs(x.correlation), reverse=True)
            
        except Exception as e:
            logger.warning(f"Error calculating correlations: {e}")
        
        return correlations
    
    def _identify_special_columns(self, df: pd.DataFrame) -> tuple[list[str], list[str], list[str]]:
        """Identify high-cardinality, constant, and date columns.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            Tuple of (high_cardinality_cols, constant_cols, date_cols)
        """
        high_cardinality = []
        constant_cols = []
        date_cols = []
        
        for col in df.columns:
            col_data = df[col].dropna()
            
            if len(col_data) == 0:
                constant_cols.append(str(col))
                continue
            
            # Check for constant columns
            if col_data.nunique() == 1:
                constant_cols.append(str(col))
                continue
            
            # Check for high cardinality (potential ID columns)
            if col_data.nunique() / len(col_data) > 0.95:
                high_cardinality.append(str(col))
            
            # Check for date columns
            if df[col].dtype == 'object':
                if any(keyword in str(col).lower() for keyword in ['date', 'time', 'timestamp', 'year']):
                    # Try to parse as date
                    try:
                        parsed = pd.to_datetime(col_data, errors='coerce')
                        if parsed.notna().sum() / len(col_data) > 0.8:
                            date_cols.append(str(col))
                    except Exception:
                        pass
        
        return high_cardinality, constant_cols, date_cols
    
    def _identify_patterns(
        self,
        numeric_summaries: list[NumericSummary],
        correlations: list[CorrelationPair],
        high_cardinality: list[str],
        constant_cols: list[str]
    ) -> list[str]:
        """Identify interesting patterns in the data.
        
        Args:
            numeric_summaries: Numeric column summaries
            correlations: Correlation pairs
            high_cardinality: High cardinality columns
            constant_cols: Constant columns
            
        Returns:
            List of pattern descriptions
        """
        patterns = []
        
        # Strong correlations
        strong_corrs = [c for c in correlations if abs(c.correlation) > 0.7]
        if strong_corrs:
            patterns.append(f"Found {len(strong_corrs)} strong correlations (|r| > 0.7)")
            for corr in strong_corrs[:3]:  # Top 3
                patterns.append(f"Strong correlation between {corr.var1} and {corr.var2}: {corr.correlation:.2f}")
        
        # Highly skewed distributions
        skewed = [s for s in numeric_summaries if s.skewness and abs(s.skewness) > 2]
        if skewed:
            patterns.append(f"{len(skewed)} columns have highly skewed distributions")
        
        # Constant columns
        if constant_cols:
            patterns.append(f"{len(constant_cols)} columns have constant values (may be removable)")
        
        # High cardinality
        if high_cardinality:
            patterns.append(f"{len(high_cardinality)} columns have very high cardinality (potential ID fields)")
        
        # Wide ranges
        wide_ranges = []
        for s in numeric_summaries:
            if s.std > 0:
                cv = s.std / abs(s.mean) if s.mean != 0 else float('inf')
                if cv > 2:  # Coefficient of variation > 2
                    wide_ranges.append(s.column)
        
        if wide_ranges:
            patterns.append(f"{len(wide_ranges)} columns have very wide value ranges (high variance)")
        
        return patterns
    
    def process(self, state: AnalysisState) -> AnalysisState:
        """Process exploratory data analysis.
        
        Args:
            state: Analysis state with raw data
            
        Returns:
            Updated analysis state
        """
        start_time = time.time()
        logger.info("Starting EDA")
        
        try:
            # Convert state data to DataFrame
            if not state.raw_data:
                raise ValueError("No data available for EDA")
            
            df = pd.DataFrame(state.raw_data)
            
            # Analyze numeric columns
            numeric_summaries = self._analyze_numeric_columns(df)
            logger.info(f"Analyzed {len(numeric_summaries)} numeric columns")
            
            # Analyze categorical columns
            categorical_summaries = self._analyze_categorical_columns(df)
            logger.info(f"Analyzed {len(categorical_summaries)} categorical columns")
            
            # Calculate correlations
            correlations = self._calculate_correlations(df, threshold=0.5)
            logger.info(f"Found {len(correlations)} significant correlations")
            
            # Identify special columns
            high_cardinality, constant_cols, date_cols = self._identify_special_columns(df)
            
            # Identify patterns
            patterns = self._identify_patterns(
                numeric_summaries,
                correlations,
                high_cardinality,
                constant_cols
            )
            
            # Create EDA results
            eda_results = EDAResults(
                numeric_summary=numeric_summaries,
                categorical_summary=categorical_summaries,
                correlations=correlations,
                high_cardinality_columns=high_cardinality,
                constant_columns=constant_cols,
                date_columns=date_cols,
                patterns=patterns
            )
            
            state.eda_results = eda_results
            
            # Log results
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log(
                "EDAAgent",
                "INFO",
                f"EDA complete. {len(numeric_summaries)} numeric, {len(categorical_summaries)} categorical columns",
                execution_time_ms=elapsed_ms
            )
            
            # Log interesting patterns
            for pattern in patterns[:5]:  # Log first 5 patterns
                state.add_log("EDAAgent", "INFO", pattern)
            
            return state
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log("EDAAgent", "ERROR", f"EDA failed: {str(e)}", execution_time_ms=elapsed_ms)
            logger.error(f"EDA error: {e}", exc_info=True)
            raise


# Global agent instance
eda_agent = EDAAgent()

