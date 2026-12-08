"""Research-only public domains, exact learner bindings and signed integrity.

This is a new recovery epoch. It does not recreate the lost unpublished bytes,
retroactively assign a domain to old feedback, or grant native authority.
"""

from .binding import assess_binding, legacy_binding, statement_for
from .contracts import unknown_finite_contract, validate_contract
from .receipts import verify_receipt

__all__ = ["assess_binding", "legacy_binding", "statement_for", "unknown_finite_contract",
           "validate_contract", "verify_receipt"]
