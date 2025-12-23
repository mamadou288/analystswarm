"""Ingest agent for CSV loading and validation."""
import io
import logging
import time
from typing import BinaryIO
import pandas as pd
import chardet
from fastapi import UploadFile
from core.state import AnalysisState, DataSchema, ColumnSchema
from config import settings

logger = logging.getLogger(__name__)


class IngestAgent:
    """Agent responsible for CSV ingestion and initial validation."""
    
    def __init__(self):
        """Initialize ingest agent."""
        self.max_rows = settings.max_rows
        self.max_columns = settings.max_columns
        self.min_rows = settings.min_rows
        logger.info("Initialized IngestAgent")
    
    def _detect_encoding(self, file_content: bytes) -> str:
        """Detect file encoding.
        
        Args:
            file_content: Raw file bytes
            
        Returns:
            Detected encoding
        """
        # Try to detect encoding
        result = chardet.detect(file_content[:10000])  # Check first 10KB
        detected_encoding = result.get('encoding', 'utf-8')
        confidence = result.get('confidence', 0)
        
        logger.info(f"Detected encoding: {detected_encoding} (confidence: {confidence:.2f})")
        
        # Fallback to common encodings if confidence is low
        if confidence < 0.7:
            logger.warning(f"Low confidence in encoding detection, will try common encodings")
            return 'utf-8'  # Start with UTF-8
        
        return detected_encoding
    
    def _read_csv_with_fallback(self, file_content: bytes) -> pd.DataFrame:
        """Read CSV with encoding fallback logic.
        
        Args:
            file_content: Raw file bytes
            
        Returns:
            DataFrame
            
        Raises:
            ValueError: If CSV cannot be read
        """
        encodings = [
            self._detect_encoding(file_content),
            'utf-8',
            'latin-1',
            'cp1252',
            'iso-8859-1'
        ]
        
        # Remove duplicates while preserving order
        encodings = list(dict.fromkeys(encodings))
        
        last_error = None
        for encoding in encodings:
            try:
                logger.info(f"Trying to read CSV with encoding: {encoding}")
                
                # Try to detect delimiter
                sample = file_content[:2048].decode(encoding, errors='ignore')
                
                # Common delimiters
                for delimiter in [',', ';', '\t', '|']:
                    if delimiter in sample:
                        try:
                            df = pd.read_csv(
                                io.BytesIO(file_content),
                                encoding=encoding,
                                delimiter=delimiter,
                                low_memory=False
                            )
                            
                            # Validate that we got some columns
                            if len(df.columns) > 1 or (len(df.columns) == 1 and len(df) > 0):
                                logger.info(f"Successfully read CSV with encoding={encoding}, delimiter='{delimiter}'")
                                return df
                        except Exception:
                            continue
                
                # Try with default delimiter
                df = pd.read_csv(
                    io.BytesIO(file_content),
                    encoding=encoding,
                    low_memory=False
                )
                logger.info(f"Successfully read CSV with encoding={encoding}")
                return df
                
            except Exception as e:
                last_error = e
                logger.debug(f"Failed with encoding {encoding}: {e}")
                continue
        
        raise ValueError(f"Failed to read CSV file with any encoding. Last error: {last_error}")
    
    def _validate_dataframe(self, df: pd.DataFrame, state: AnalysisState):
        """Validate DataFrame against constraints.
        
        Args:
            df: DataFrame to validate
            state: Analysis state for logging
            
        Raises:
            ValueError: If validation fails
        """
        num_rows, num_cols = df.shape
        
        # Check minimum rows
        if num_rows < self.min_rows:
            raise ValueError(f"CSV must have at least {self.min_rows} rows. Got {num_rows}.")
        
        # Check maximum rows
        if num_rows > self.max_rows:
            state.add_log(
                "IngestAgent",
                "WARNING",
                f"Dataset has {num_rows} rows, exceeding limit of {self.max_rows}. Using first {self.max_rows} rows."
            )
            # This will be truncated later
        
        # Check maximum columns
        if num_cols > self.max_columns:
            raise ValueError(f"CSV cannot have more than {self.max_columns} columns. Got {num_cols}.")
        
        # Check for empty column names
        empty_cols = [col for col in df.columns if not str(col).strip() or str(col) == 'Unnamed']
        if empty_cols:
            state.add_log(
                "IngestAgent",
                "WARNING",
                f"Found {len(empty_cols)} columns with missing or unnamed headers"
            )
    
    def _extract_schema(self, df: pd.DataFrame) -> DataSchema:
        """Extract schema information from DataFrame.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            DataSchema object
        """
        num_rows, num_cols = df.shape
        
        columns = []
        for col in df.columns:
            col_data = df[col]
            non_null = col_data.notna().sum()
            null_count = col_data.isna().sum()
            
            # Get sample values (non-null)
            sample_vals = col_data.dropna().head(5).tolist()
            
            columns.append(ColumnSchema(
                name=str(col),
                dtype=str(col_data.dtype),
                non_null_count=int(non_null),
                null_count=int(null_count),
                sample_values=sample_vals
            ))
        
        # Calculate memory usage
        memory_bytes = df.memory_usage(deep=True).sum()
        memory_mb = memory_bytes / (1024 * 1024)
        
        # Dtype summary
        dtypes_summary = df.dtypes.value_counts().to_dict()
        dtypes_summary = {str(k): int(v) for k, v in dtypes_summary.items()}
        
        return DataSchema(
            num_rows=num_rows,
            num_columns=num_cols,
            columns=columns,
            memory_usage_mb=round(memory_mb, 2),
            dtypes_summary=dtypes_summary
        )
    
    async def process(self, file: UploadFile, state: AnalysisState) -> AnalysisState:
        """Process uploaded CSV file.
        
        Args:
            file: Uploaded CSV file
            state: Analysis state to update
            
        Returns:
            Updated analysis state
            
        Raises:
            ValueError: If file is invalid or cannot be processed
        """
        start_time = time.time()
        logger.info(f"Processing file: {file.filename}")
        
        try:
            # Read file content
            file_content = await file.read()
            file_size_mb = len(file_content) / (1024 * 1024)
            
            state.add_log("IngestAgent", "INFO", f"File size: {file_size_mb:.2f} MB")
            
            # Validate file size
            if file_size_mb > settings.max_file_size_mb:
                raise ValueError(f"File size ({file_size_mb:.2f} MB) exceeds limit of {settings.max_file_size_mb} MB")
            
            # Read CSV
            df = self._read_csv_with_fallback(file_content)
            
            # Validate
            self._validate_dataframe(df, state)
            
            # Truncate if needed
            if len(df) > self.max_rows:
                df = df.head(self.max_rows)
            
            # Extract schema
            schema = self._extract_schema(df)
            state.schema = schema
            
            # Store sample data (first 10 rows)
            sample_df = df.head(10)
            state.sample_data = sample_df.to_dict(orient='records')
            
            # Store full data (as records for JSON serialization)
            state.raw_data = df.to_dict(orient='records')
            
            # Log success
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log(
                "IngestAgent",
                "INFO",
                f"Successfully ingested {schema.num_rows} rows × {schema.num_columns} columns",
                execution_time_ms=elapsed_ms
            )
            
            # Check for mixed types
            for col in df.columns:
                if df[col].dtype == 'object':
                    # Check if it might be a numeric column stored as string
                    non_null = df[col].dropna()
                    if len(non_null) > 0:
                        try:
                            pd.to_numeric(non_null, errors='raise')
                            state.add_log(
                                "IngestAgent",
                                "WARNING",
                                f"Column '{col}' appears to be numeric but stored as text"
                            )
                        except (ValueError, TypeError):
                            pass
            
            return state
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log("IngestAgent", "ERROR", f"Failed to ingest file: {str(e)}", execution_time_ms=elapsed_ms)
            state.status = "failed"
            state.error = str(e)
            raise ValueError(f"Failed to ingest CSV: {str(e)}")


# Global agent instance
ingest_agent = IngestAgent()

