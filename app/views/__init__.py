"""Streamlit views, kept separate from data access and application wiring."""

from .anomalies import show_anomalies
from .deputy import show_deputy
from .expense_types import show_expense_type
from .overview import show_overview
from .patrimony import show_patrimony
from .party import show_party
from .reports import show_reports
from .state import show_state
from .suppliers import show_suppliers
from .temporal import show_temporal

__all__ = [
    "show_anomalies",
    "show_deputy",
    "show_expense_type",
    "show_overview",
    "show_patrimony",
    "show_party",
    "show_reports",
    "show_state",
    "show_suppliers",
    "show_temporal",
]
