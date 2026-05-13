

from __future__ import annotations

import io
from typing import Optional

import pandas as pd

from app.services.engine import (
    safe_load_ads_data,
    detect_schema,
    build_dynamic_cube,
    get_time_trends,
)


class DynamicDashboardService:
    """
    Encapsulates all dashboard logic for a single Meta-Ads CSV/XLSX file.

    Usage
    -----
    svc = DynamicDashboardService.from_file_path("/cloud/path/to/file.csv")
    schema = svc.get_schema()
    cube   = svc.query_cube(dimensions=["Campaign name"], metric="Amount spent (USD)")
    trends = svc.query_trends(metric="Impressions")
    """

    # ── Construction ─────────────────────────────────────────────────────────

    def __init__(self, df: pd.DataFrame) -> None:
        """
        Prefer the factory class-methods (`from_file_path`, `from_bytes`)
        over calling the constructor directly.
        """
        self._raw_df: pd.DataFrame = df
        self._schema: Optional[dict] = None
        self._processed_df: Optional[pd.DataFrame] = None

    # ── Factory helpers ───────────────────────────────────────────────────────

    @classmethod
    def from_file_path(cls, file_path: str) -> "DynamicDashboardService":
        """Load from a local or mounted cloud-storage path."""
        df = safe_load_ads_data(file_path)
        return cls(df)

    @classmethod
    def from_bytes(cls, content: bytes, filename: str) -> "DynamicDashboardService":
        """
        Load directly from in-memory bytes (e.g. after reading from cloud storage).
        `filename` is used only to determine whether to parse as Excel or CSV.
        """
        buf = io.BytesIO(content)
        buf.name = filename          # engine checks .name for extension
        df = safe_load_ads_data(buf)
        return cls(df)

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _ensure_schema(self) -> None:
        """Lazy-initialise schema detection so it only runs once."""
        if self._schema is None:
            self._schema, self._processed_df = detect_schema(self._raw_df.copy())

    @property
    def df(self) -> pd.DataFrame:
        self._ensure_schema()
        return self._processed_df  # type: ignore[return-value]

    # ── Public API ────────────────────────────────────────────────────────────

    def get_schema(self) -> dict:
        """
        Returns a dict with three lists:
          - dimensions : categorical columns suitable for group-by
          - metrics    : numeric columns that can be summed / aggregated
          - dates      : datetime columns
        """
        self._ensure_schema()
        return self._schema  # type: ignore[return-value]

    def get_columns(self) -> dict:
        """
        Convenience wrapper: returns all column names grouped by type,
        ready to be serialised directly as an API response.
        """
        schema = self.get_schema()
        return {
            "dimensions": schema.get("dimensions", []),
            "metrics": schema.get("metrics", []),
            "dates": schema.get("dates", []),
        }

    def query_cube(
        self,
        dimensions: list[str],
        metric: str,
    ) -> list[dict]:
        """
        Build an N-dimensional aggregation cube.

        Parameters
        ----------
        dimensions : list of column names to group by (1 or more)
        metric     : numeric column to sum

        Returns
        -------
        List of dicts, each row being one group with its summed metric value.
        """
        result_df = build_dynamic_cube(self.df, dimensions, metric)
        return result_df.to_dict(orient="records")

    def query_trends(
        self,
        metric: str,
        date_col: Optional[str] = None,
        dimensions: Optional[list[str]] = None,
    ) -> list[dict]:
        """
        Return a time-series aggregation of *metric* grouped by month.

        Parameters
        ----------
        metric     : numeric column to sum (e.g. "Amount spent (USD)")
        date_col   : which date column to use; auto-detected if None
        dimensions : optional extra columns to break the trend down by
                     (e.g. ["Campaign name"] → spend per campaign per month)

        Returns
        -------
        List of dicts.  Each dict always contains ``year_month`` plus the
        metric value.  If *dimensions* were given they appear as extra keys.

        Example without dimensions
        --------------------------
        [{"year_month": "2025-01", "Amount spent (USD)": 12400}, ...]

        Example with dimensions=["Campaign name"]
        -----------------------------------------
        [
          {"year_month": "2025-01", "Campaign name": "Brand Awareness", "Amount spent (USD)": 7000},
          {"year_month": "2025-01", "Campaign name": "Retargeting",     "Amount spent (USD)": 5400},
          ...
        ]
        """
        schema = self.get_schema()
        if date_col is None:
            dates = schema.get("dates", [])
            if not dates:
                raise ValueError("No date column detected in this file.")
            date_col = dates[0]

        df = self.df.copy()

        # Build the year_month column once
        df["year_month"] = df[date_col].dt.to_period("M").astype(str)

        # Determine the full group-by key list
        group_keys = ["year_month"] + (dimensions or [])

        result_df = (
            df.dropna(subset=group_keys)
            .groupby(group_keys)[metric]
            .sum()
            .reset_index()
            .sort_values("year_month")
        )
        return result_df.to_dict(orient="records")

    def summary(self) -> dict:
        """
        High-level summary: row count + schema overview.
        Handy for a dashboard header card.
        """
        schema = self.get_schema()
        return {
            "row_count": len(self.df),
            "dimension_count": len(schema.get("dimensions", [])),
            "metric_count": len(schema.get("metrics", [])),
            "date_columns": schema.get("dates", []),
        }
