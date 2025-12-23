"""Visualization agent for chart generation."""
import logging
import time
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path
from core.state import AnalysisState, VizResults, ChartSpec
from core.storage import storage_manager

logger = logging.getLogger(__name__)

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (12, 8)
plt.rcParams['figure.dpi'] = 100


class VizAgent:
    """Agent responsible for visualization generation."""
    
    def __init__(self):
        """Initialize viz agent."""
        logger.info("Initialized VizAgent")
    
    def _recommend_charts(self, state: AnalysisState) -> list[dict]:
        """Recommend charts based on data characteristics.
        
        Args:
            state: Analysis state
            
        Returns:
            List of chart recommendations
        """
        recommendations = []
        
        if not state.eda_results:
            return recommendations
        
        eda = state.eda_results
        
        # 1. Distribution charts for numeric columns with variance
        for ns in eda.numeric_summary[:4]:  # Top 4 numeric columns
            if ns.std > 0:
                recommendations.append({
                    'type': 'histogram',
                    'library': 'seaborn',
                    'columns': [ns.column],
                    'title': f'Distribution of {ns.column}',
                    'rationale': f'Shows the distribution and spread of {ns.column} values'
                })
        
        # 2. Correlation heatmap if we have correlations
        if len(eda.correlations) >= 3:
            numeric_cols = [ns.column for ns in eda.numeric_summary]
            if len(numeric_cols) >= 3:
                recommendations.append({
                    'type': 'heatmap',
                    'library': 'seaborn',
                    'columns': numeric_cols[:10],  # Limit to 10 columns
                    'title': 'Correlation Heatmap',
                    'rationale': 'Visualizes relationships between numeric variables'
                })
        
        # 3. Top categorical breakdowns
        for cs in eda.categorical_summary[:3]:  # Top 3 categorical
            if 2 <= cs.unique_count <= 20:  # Not too few, not too many
                recommendations.append({
                    'type': 'bar',
                    'library': 'plotly',
                    'columns': [cs.column],
                    'title': f'Top Categories in {cs.column}',
                    'rationale': f'Shows the distribution of categories in {cs.column}'
                })
        
        # 4. Scatter plots for strong correlations
        for corr in eda.correlations[:2]:  # Top 2 correlations
            if abs(corr.correlation) > 0.6:
                recommendations.append({
                    'type': 'scatter',
                    'library': 'plotly',
                    'columns': [corr.var1, corr.var2],
                    'title': f'{corr.var1} vs {corr.var2}',
                    'rationale': f'Correlation of {corr.correlation:.2f} suggests a relationship'
                })
        
        # 5. Box plots for numeric columns (show outliers)
        for ns in eda.numeric_summary[:2]:  # Top 2 numeric
            if ns.std > 0:
                recommendations.append({
                    'type': 'box',
                    'library': 'plotly',
                    'columns': [ns.column],
                    'title': f'Box Plot of {ns.column}',
                    'rationale': f'Reveals outliers and distribution quartiles for {ns.column}'
                })
        
        # Limit total recommendations
        return recommendations[:8]
    
    def _generate_histogram(self, df: pd.DataFrame, column: str, title: str) -> tuple[str, str]:
        """Generate histogram using seaborn.
        
        Args:
            df: DataFrame
            column: Column name
            title: Chart title
            
        Returns:
            Tuple of (code, image_path)
        """
        code = f"""import matplotlib.pyplot as plt
import seaborn as sns

plt.figure(figsize=(12, 8))
sns.histplot(data=df, x='{column}', kde=True, bins=30)
plt.title('{title}')
plt.xlabel('{column}')
plt.ylabel('Frequency')
plt.tight_layout()
plt.show()
"""
        
        # Generate the plot
        fig, ax = plt.subplots(figsize=(12, 8))
        sns.histplot(data=df, x=column, kde=True, bins=30, ax=ax)
        ax.set_title(title, fontsize=16, fontweight='bold')
        ax.set_xlabel(column, fontsize=12)
        ax.set_ylabel('Frequency', fontsize=12)
        plt.tight_layout()
        
        return code, fig
    
    def _generate_heatmap(self, df: pd.DataFrame, columns: list[str], title: str) -> tuple[str, str]:
        """Generate correlation heatmap using seaborn.
        
        Args:
            df: DataFrame
            columns: Column names
            title: Chart title
            
        Returns:
            Tuple of (code, image_path)
        """
        code = f"""import matplotlib.pyplot as plt
import seaborn as sns

columns = {columns}
corr_matrix = df[columns].corr()

plt.figure(figsize=(12, 8))
sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0, 
            square=True, linewidths=1, cbar_kws={{"shrink": 0.8}})
plt.title('{title}')
plt.tight_layout()
plt.show()
"""
        
        # Generate the plot
        corr_matrix = df[columns].corr()
        
        fig, ax = plt.subplots(figsize=(12, 8))
        sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0,
                   square=True, linewidths=1, cbar_kws={"shrink": 0.8}, ax=ax)
        ax.set_title(title, fontsize=16, fontweight='bold')
        plt.tight_layout()
        
        return code, fig
    
    def _generate_bar_plotly(self, df: pd.DataFrame, column: str, title: str) -> tuple[str, go.Figure]:
        """Generate bar chart using plotly.
        
        Args:
            df: DataFrame
            column: Column name
            title: Chart title
            
        Returns:
            Tuple of (code, figure)
        """
        code = f"""import plotly.express as px

value_counts = df['{column}'].value_counts().head(10)

fig = px.bar(x=value_counts.index, y=value_counts.values,
             labels={{'x': '{column}', 'y': 'Count'}},
             title='{title}')
fig.show()
"""
        
        # Generate the plot
        value_counts = df[column].value_counts().head(10)
        
        fig = go.Figure(data=[
            go.Bar(x=value_counts.index.astype(str), y=value_counts.values)
        ])
        
        fig.update_layout(
            title=title,
            xaxis_title=column,
            yaxis_title='Count',
            width=1200,
            height=800,
            template='plotly_white'
        )
        
        return code, fig
    
    def _generate_scatter_plotly(self, df: pd.DataFrame, col1: str, col2: str, title: str) -> tuple[str, go.Figure]:
        """Generate scatter plot using plotly.
        
        Args:
            df: DataFrame
            col1: First column name
            col2: Second column name
            title: Chart title
            
        Returns:
            Tuple of (code, figure)
        """
        code = f"""import plotly.express as px

fig = px.scatter(df, x='{col1}', y='{col2}', 
                 title='{title}',
                 trendline='ols')
fig.show()
"""
        
        # Generate the plot
        fig = px.scatter(df, x=col1, y=col2, title=title, trendline='ols')
        
        fig.update_layout(
            width=1200,
            height=800,
            template='plotly_white'
        )
        
        return code, fig
    
    def _generate_box_plotly(self, df: pd.DataFrame, column: str, title: str) -> tuple[str, go.Figure]:
        """Generate box plot using plotly.
        
        Args:
            df: DataFrame
            column: Column name
            title: Chart title
            
        Returns:
            Tuple of (code, figure)
        """
        code = f"""import plotly.express as px

fig = px.box(df, y='{column}', title='{title}')
fig.show()
"""
        
        # Generate the plot
        fig = px.box(df, y=column, title=title)
        
        fig.update_layout(
            width=1200,
            height=800,
            template='plotly_white'
        )
        
        return code, fig
    
    def _save_matplotlib_figure(self, fig, chart_path: Path):
        """Save matplotlib figure to file.
        
        Args:
            fig: Matplotlib figure
            chart_path: Path to save to
        """
        fig.savefig(chart_path, dpi=100, bbox_inches='tight')
        plt.close(fig)
    
    def _save_plotly_figure(self, fig: go.Figure, chart_path: Path):
        """Save plotly figure to file.
        
        Args:
            fig: Plotly figure
            chart_path: Path to save to
        """
        fig.write_image(str(chart_path), width=1200, height=800)
    
    def process(self, state: AnalysisState) -> AnalysisState:
        """Generate visualizations.
        
        Args:
            state: Analysis state with EDA results
            
        Returns:
            Updated analysis state
        """
        start_time = time.time()
        logger.info("Starting visualization generation")
        
        try:
            # Convert state data to DataFrame
            if not state.raw_data:
                raise ValueError("No data available for visualization")
            
            df = pd.DataFrame(state.raw_data)
            
            # Get chart recommendations
            recommendations = self._recommend_charts(state)
            logger.info(f"Generated {len(recommendations)} chart recommendations")
            
            charts = []
            failed_charts = []
            
            # Generate each chart
            for i, rec in enumerate(recommendations):
                chart_id = f"chart_{i+1}"
                
                try:
                    chart_type = rec['type']
                    library = rec['library']
                    columns = rec['columns']
                    title = rec['title']
                    rationale = rec['rationale']
                    
                    logger.info(f"Generating {chart_type} for {columns}")
                    
                    code = ""
                    fig = None
                    
                    # Generate chart based on type
                    if chart_type == 'histogram' and library == 'seaborn':
                        code, fig = self._generate_histogram(df, columns[0], title)
                        chart_path = storage_manager.get_chart_path(state.run_id, chart_id)
                        chart_path.parent.mkdir(parents=True, exist_ok=True)
                        self._save_matplotlib_figure(fig, chart_path)
                    
                    elif chart_type == 'heatmap' and library == 'seaborn':
                        code, fig = self._generate_heatmap(df, columns, title)
                        chart_path = storage_manager.get_chart_path(state.run_id, chart_id)
                        chart_path.parent.mkdir(parents=True, exist_ok=True)
                        self._save_matplotlib_figure(fig, chart_path)
                    
                    elif chart_type == 'bar' and library == 'plotly':
                        code, fig = self._generate_bar_plotly(df, columns[0], title)
                        chart_path = storage_manager.get_chart_path(state.run_id, chart_id)
                        chart_path.parent.mkdir(parents=True, exist_ok=True)
                        self._save_plotly_figure(fig, chart_path)
                    
                    elif chart_type == 'scatter' and library == 'plotly':
                        code, fig = self._generate_scatter_plotly(df, columns[0], columns[1], title)
                        chart_path = storage_manager.get_chart_path(state.run_id, chart_id)
                        chart_path.parent.mkdir(parents=True, exist_ok=True)
                        self._save_plotly_figure(fig, chart_path)
                    
                    elif chart_type == 'box' and library == 'plotly':
                        code, fig = self._generate_box_plotly(df, columns[0], title)
                        chart_path = storage_manager.get_chart_path(state.run_id, chart_id)
                        chart_path.parent.mkdir(parents=True, exist_ok=True)
                        self._save_plotly_figure(fig, chart_path)
                    
                    else:
                        raise ValueError(f"Unsupported chart type: {chart_type} with {library}")
                    
                    # Create chart spec
                    chart_spec = ChartSpec(
                        chart_id=chart_id,
                        title=title,
                        chart_type=chart_type,
                        library=library,
                        rationale=rationale,
                        code=code,
                        image_path=str(chart_path),
                        columns_used=columns
                    )
                    
                    charts.append(chart_spec)
                    logger.info(f"Successfully generated chart: {chart_id}")
                    
                except Exception as e:
                    logger.warning(f"Failed to generate chart {chart_id}: {e}")
                    failed_charts.append({
                        'chart_id': chart_id,
                        'error': str(e),
                        'recommendation': rec
                    })
                    continue
            
            # Create viz results
            viz_results = VizResults(
                charts=charts,
                failed_charts=failed_charts
            )
            
            state.viz_results = viz_results
            
            # Log results
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log(
                "VizAgent",
                "INFO",
                f"Generated {len(charts)} charts ({len(failed_charts)} failed)",
                execution_time_ms=elapsed_ms
            )
            
            if failed_charts:
                state.add_log(
                    "VizAgent",
                    "WARNING",
                    f"{len(failed_charts)} charts failed to generate"
                )
            
            return state
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log("VizAgent", "ERROR", f"Visualization generation failed: {str(e)}", execution_time_ms=elapsed_ms)
            logger.error(f"Visualization error: {e}", exc_info=True)
            
            # Create empty results to allow pipeline to continue
            state.viz_results = VizResults(charts=[], failed_charts=[])
            
            return state


# Global agent instance
viz_agent = VizAgent()

