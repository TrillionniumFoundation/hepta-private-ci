"""Actual HIA query_guard admission before a MUNI feature-flow step."""
import ctypes
import hashlib
from pathlib import Path
from flow_cursor import BudgetExhausted, CursorInvalid

MAX_U64 = 2**64 - 1
IMAGE_SHA = "1a704ead2ee6d3a8db7689377301f58be96e78a37fa65c0a0014ea4024a41e37"

class HiaFlowBudgetGate:
    """NFE-only gate. Encoder, policy, rendering and wall-time budgets are separate.
    The existing HIA integer guard authorizes a full step; Torch still executes it.
    This does not compile or replace the tensor generator in HIA.
    """
    def __init__(self, image):
        path = Path(image)
        if hashlib.sha256(path.read_bytes()).hexdigest() != IMAGE_SHA:
            raise ValueError("Native image does not match the audited HIA guard")
        self.library = ctypes.CDLL(str(path.resolve()))
        self.native = self.library.can_refine_after_query
        self.native.argtypes = [ctypes.c_uint64] * 4
        self.native.restype = ctypes.c_uint64
        self.native_calls = 0
        self.decisions = []

    def advance(self, cursor, total_nfe_budget):
        if type(total_nfe_budget) is not int or not 0 <= total_nfe_budget <= MAX_U64:
            raise ValueError("NFE budget must fit u64")
        if cursor.done:
            raise CursorInvalid("No step exists after a terminal cursor")
        if type(cursor.nfe) is not int or not 0 <= cursor.nfe <= total_nfe_budget:
            raise ValueError("Invalid accumulated NFE")
        cost = cursor.next_nfe()
        if type(cost) is not int or not 1 <= cost <= MAX_U64:
            raise ValueError("Invalid next-step NFE")
        remaining = total_nfe_budget - cursor.nfe
        # Emission/critic are not denoiser calls in this bounded interface.
        # This zero reservation never claims those other operations are free.
        decision = int(self.native(remaining, 0, 0, cost))
        self.native_calls += 1
        self.decisions.append(dict(index=cursor.index,spent_nfe=cursor.nfe,
            total_nfe_budget=total_nfe_budget,remaining_nfe=remaining,
            next_step_nfe=cost,admitted=decision))
        if decision not in (0,1):
            raise CursorInvalid("Invalid native guard result")
        if not decision:
            raise BudgetExhausted("HIA denied the integration step")
        return cursor.advance(total_nfe_budget)
