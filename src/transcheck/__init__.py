"""Find mistakes in Arabic, Amharic and English translations."""

from .checks import CHECKS, Finding, Report, Segment, check
from .loader import InputError, load_json_pair, load_table

__all__ = [
    "CHECKS",
    "Finding",
    "InputError",
    "Report",
    "Segment",
    "check",
    "load_json_pair",
    "load_table",
]
__version__ = "0.1.0"
