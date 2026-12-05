"""CausalRTL: Counterfactual debugging and verification-gated repair for RTL."""

from causalrtl.result import CausalError, Err, ErrorCode, Ok, Result

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "CausalError",
    "ErrorCode",
    "Ok",
    "Err",
    "Result",
]
