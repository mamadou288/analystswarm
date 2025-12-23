"""Quality agent for data quality assessment."""
import logging
import time
import pandas as pd
import numpy as np
from core.state import AnalysisState, QualityReport, QualityIssue
from config import settings

logger = logging.getLogger(__name__)


class QualityAgent:
    """Agent responsible for data quality assessment."""
    
    def __init__(self):
        """Initialize quality agent."""
        logger.info("Initialized QualityAgent")
    
    def _assess_missing_values(self, df: pd.DataFrame) -> tuple[dict, list[QualityIssue]]:
        """Assess missing values in the dataset.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            Tuple of (summary dict, list of issues)
        """
        issues = []
        missing_summary = {}
        
        total_cells = df.shape[0] * df.shape[1]
        total_missing = df.isna().sum().sum()
        overall_missing_pct = (total_missing / total_cells * 100) if total_cells > 0 else 0
        
        missing_summary['total_missing_cells'] = int(total_missing)
        missing_summary['overall_missing_pct'] = round(overall_missing_pct, 2)
        missing_summary['columns_with_missing'] = {}
        
        for col in df.columns:
            missing_count = df[col].isna().sum()
            if missing_count > 0:
                missing_pct = (missing_count / len(df)) * 100
                missing_summary['columns_with_missing'][str(col)] = {
                    'count': int(missing_count),
                    'percentage': round(missing_pct, 2)
                }
                
                # Create issues based on severity
                if missing_pct > 50:
                    issues.append(QualityIssue(
                        severity="critical",
                        column=str(col),
                        issue_type="missing_values",
                        description=f"Column has {missing_pct:.1f}% missing values",
                        affected_rows=int(missing_count)
                    ))
                elif missing_pct > 20:
                    issues.append(QualityIssue(
                        severity="warning",
                        column=str(col),
                        issue_type="missing_values",
                        description=f"Column has {missing_pct:.1f}% missing values",
                        affected_rows=int(missing_count)
                    ))
        
        return missing_summary, issues
    
    def _detect_duplicates(self, df: pd.DataFrame) -> tuple[dict, list[QualityIssue]]:
        """Detect duplicate rows.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            Tuple of (duplicate info dict, list of issues)
        """
        issues = []
        duplicate_info = {}
        
        # Full row duplicates
        full_duplicates = df.duplicated(keep=False).sum()
        duplicate_pct = (full_duplicates / len(df)) * 100 if len(df) > 0 else 0
        
        duplicate_info['full_duplicates_count'] = int(full_duplicates)
        duplicate_info['duplicate_percentage'] = round(duplicate_pct, 2)
        
        if full_duplicates > 0:
            severity = "critical" if duplicate_pct > 10 else "warning"
            issues.append(QualityIssue(
                severity=severity,
                column=None,
                issue_type="duplicates",
                description=f"Found {full_duplicates} duplicate rows ({duplicate_pct:.1f}%)",
                affected_rows=int(full_duplicates)
            ))
        
        # Try to identify potential key columns (high cardinality, no duplicates)
        potential_keys = []
        for col in df.columns:
            if df[col].dtype in ['int64', 'object']:
                unique_ratio = df[col].nunique() / len(df)
                if unique_ratio > 0.95:  # 95%+ unique
                    potential_keys.append(str(col))
        
        duplicate_info['potential_key_columns'] = potential_keys
        
        return duplicate_info, issues
    
    def _detect_type_issues(self, df: pd.DataFrame) -> tuple[list[dict], list[QualityIssue]]:
        """Detect type inconsistencies.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            Tuple of (type issues list, quality issues list)
        """
        type_issues = []
        issues = []
        
        for col in df.columns:
            col_data = df[col].dropna()
            
            if len(col_data) == 0:
                continue
            
            # Check for numeric columns stored as strings
            if df[col].dtype == 'object':
                # Try to convert to numeric
                try:
                    numeric_conversion = pd.to_numeric(col_data, errors='coerce')
                    successful_conversions = numeric_conversion.notna().sum()
                    conversion_rate = successful_conversions / len(col_data)
                    
                    if conversion_rate > 0.8:  # 80%+ are numeric
                        type_issues.append({
                            'column': str(col),
                            'current_type': 'object',
                            'suggested_type': 'numeric',
                            'conversion_rate': round(conversion_rate * 100, 2)
                        })
                        
                        issues.append(QualityIssue(
                            severity="info",
                            column=str(col),
                            issue_type="type_inconsistency",
                            description=f"Column appears to be numeric but stored as text ({conversion_rate*100:.0f}% convertible)",
                            affected_rows=None
                        ))
                except Exception:
                    pass
                
                # Check for date columns
                if any(keyword in str(col).lower() for keyword in ['date', 'time', 'timestamp', 'year', 'month']):
                    try:
                        date_conversion = pd.to_datetime(col_data, errors='coerce')
                        successful_conversions = date_conversion.notna().sum()
                        conversion_rate = successful_conversions / len(col_data)
                        
                        if conversion_rate > 0.8:
                            type_issues.append({
                                'column': str(col),
                                'current_type': 'object',
                                'suggested_type': 'datetime',
                                'conversion_rate': round(conversion_rate * 100, 2)
                            })
                            
                            issues.append(QualityIssue(
                                severity="info",
                                column=str(col),
                                issue_type="type_inconsistency",
                                description=f"Column appears to be a date but stored as text",
                                affected_rows=None
                            ))
                    except Exception:
                        pass
        
        return type_issues, issues
    
    def _detect_outliers(self, df: pd.DataFrame) -> tuple[dict, list[QualityIssue]]:
        """Detect outliers in numeric columns using IQR method.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            Tuple of (outliers dict, quality issues list)
        """
        outliers = {}
        issues = []
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            col_data = df[col].dropna()
            
            if len(col_data) < 4:  # Need at least 4 values for IQR
                continue
            
            Q1 = col_data.quantile(0.25)
            Q3 = col_data.quantile(0.75)
            IQR = Q3 - Q1
            
            if IQR == 0:  # Constant column
                continue
            
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            outlier_mask = (col_data < lower_bound) | (col_data > upper_bound)
            outlier_count = outlier_mask.sum()
            
            if outlier_count > 0:
                outlier_pct = (outlier_count / len(col_data)) * 100
                outlier_values = col_data[outlier_mask].tolist()
                
                # Limit to first 10 outliers
                outliers[str(col)] = outlier_values[:10]
                
                if outlier_pct > 5:  # More than 5% outliers
                    issues.append(QualityIssue(
                        severity="info",
                        column=str(col),
                        issue_type="outliers",
                        description=f"Column has {outlier_count} outliers ({outlier_pct:.1f}%)",
                        affected_rows=int(outlier_count)
                    ))
        
        return outliers, issues
    
    def _calculate_quality_score(
        self,
        missing_summary: dict,
        duplicate_info: dict,
        type_issues: list,
        issues: list[QualityIssue]
    ) -> float:
        """Calculate overall quality score (0-100).
        
        Args:
            missing_summary: Missing values summary
            duplicate_info: Duplicate information
            type_issues: Type inconsistencies
            issues: All quality issues
            
        Returns:
            Quality score (0-100)
        """
        score = 100.0
        
        # Deduct for missing values
        missing_pct = missing_summary.get('overall_missing_pct', 0)
        score -= min(missing_pct, 30)  # Max 30 points deduction
        
        # Deduct for duplicates
        duplicate_pct = duplicate_info.get('duplicate_percentage', 0)
        score -= min(duplicate_pct, 20)  # Max 20 points deduction
        
        # Deduct for type issues
        score -= min(len(type_issues) * 2, 10)  # Max 10 points deduction
        
        # Deduct for critical issues
        critical_issues = [i for i in issues if i.severity == "critical"]
        score -= len(critical_issues) * 5  # 5 points per critical issue
        
        return max(0, min(100, score))
    
    def process(self, state: AnalysisState) -> AnalysisState:
        """Process data quality assessment.
        
        Args:
            state: Analysis state with raw data
            
        Returns:
            Updated analysis state
        """
        start_time = time.time()
        logger.info("Starting quality assessment")
        
        try:
            # Convert state data to DataFrame
            if not state.raw_data:
                raise ValueError("No data available for quality assessment")
            
            df = pd.DataFrame(state.raw_data)
            
            # Run assessments
            missing_summary, missing_issues = self._assess_missing_values(df)
            duplicate_info, duplicate_issues = self._detect_duplicates(df)
            type_issues, type_issues_list = self._detect_type_issues(df)
            outliers, outlier_issues = self._detect_outliers(df)
            
            # Combine all issues
            all_issues = missing_issues + duplicate_issues + type_issues_list + outlier_issues
            
            # Calculate overall score
            quality_score = self._calculate_quality_score(
                missing_summary,
                duplicate_info,
                type_issues,
                all_issues
            )
            
            # Create quality report
            quality_report = QualityReport(
                overall_score=round(quality_score, 2),
                missing_summary=missing_summary,
                duplicate_info=duplicate_info,
                type_issues=type_issues,
                outliers=outliers,
                issues=all_issues
            )
            
            state.quality_report = quality_report
            
            # Log results
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log(
                "QualityAgent",
                "INFO",
                f"Quality assessment complete. Score: {quality_score:.1f}/100, Issues: {len(all_issues)}",
                execution_time_ms=elapsed_ms
            )
            
            # Log important warnings
            critical_issues = [i for i in all_issues if i.severity == "critical"]
            for issue in critical_issues[:5]:  # Log first 5 critical issues
                state.add_log(
                    "QualityAgent",
                    "WARNING",
                    f"{issue.column or 'Dataset'}: {issue.description}"
                )
            
            return state
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log("QualityAgent", "ERROR", f"Quality assessment failed: {str(e)}", execution_time_ms=elapsed_ms)
            logger.error(f"Quality assessment error: {e}", exc_info=True)
            raise


# Global agent instance
quality_agent = QualityAgent()

