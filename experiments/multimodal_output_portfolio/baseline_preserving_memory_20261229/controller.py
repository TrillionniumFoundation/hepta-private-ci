"""Explicit BASE dispatch with independent caches and a reserved integer budget."""
from dataclasses import dataclass
import torch

U32_MAX = 2**32-1
BASE_COST, MEMORY_COST, MEMORY_INIT_COST = 4, 2, 3


@dataclass
class ControlState:
    future_inputs: int
    remaining: int
    fast: object = None
    memory: object = None
    consumed_inputs: int = 0
    base_tokens: int = 0
    base_completed_tokens: int = 0
    memory_attempt_tokens: int = 0
    memory_completed_tokens: int = 0
    memory_init_attempts: int = 0
    terminated: bool = False
    failure: object = None
    last_event: object = None

    def __post_init__(self):
        if (isinstance(self.future_inputs,bool) or not isinstance(self.future_inputs,int)
                or isinstance(self.remaining,bool) or not isinstance(self.remaining,int)
                or self.future_inputs < 0 or not BASE_COST*self.future_inputs <= self.remaining <= U32_MAX):
            raise ValueError("integer budget must reserve the complete remaining BASE path")


class InstrumentedFast:
    """Qualification-only accounting; forwards the unchanged real API."""

    def __init__(self, model):
        self.model, self.calls, self.tokens, self.last_result = model, 0, 0, None

    def __call__(self, tokens, state=None):
        self.calls += 1
        self.tokens += tokens.shape[1]
        self.last_result = self.model(tokens,state)
        return self.last_result


class OptionalMemoryController:
    def __init__(self, fast, memory_factory, residual_scale=.05):
        self.fast, self.memory_factory = fast, memory_factory
        self.memory_model = None
        self.memory_forward_attempts = 0
        self.residual_scale = residual_scale

    def step(self, tokens, action, state):
        if state.terminated:
            raise RuntimeError("baseline state terminated; retry is not admitted")
        if (not isinstance(tokens,torch.Tensor) or tokens.ndim != 2 or tokens.shape[0] != 1
                or tokens.dtype != torch.long or tokens.shape[1] < 1 or action not in ("BASE","MEMORY")
                or bool(((tokens<0)|(tokens>=256)).any())):
            raise ValueError("one nonempty long-byte batch and an explicit legal action required")
        count = tokens.shape[1]
        if count > state.future_inputs or not 0 <= state.remaining <= U32_MAX:
            raise ValueError("input count or remaining budget outside the declared horizon")
        cold = action == "MEMORY" and self.memory_model is None
        optional = (MEMORY_COST*count+MEMORY_INIT_COST*int(cold)) if action == "MEMORY" else 0
        charge = BASE_COST*count+optional
        reserve = BASE_COST*(state.future_inputs-count)
        if state.remaining-charge < reserve:
            raise ValueError("optional action would consume reserved BASE resources")
        before = state.remaining
        base_charge = BASE_COST*count
        state.remaining -= base_charge; state.future_inputs -= count; state.consumed_inputs += count
        state.base_tokens += count
        event = dict(action=action,inputs=count,budget_before=before,charged=base_charge,
            remaining=state.remaining,base_reserve=reserve,position_after=state.consumed_inputs,
            outcome="baseline_attempt",memory_forward_attempted=False,memory_initialized=False)
        state.last_event = event
        try:
            result = self.fast(tokens,state.fast)
            state.fast = result["state"]
        except Exception as error:
            state.terminated = True
            state.fast = state.memory = None
            state.failure = dict(error_type=type(error).__name__,error=str(error),phase="baseline")
            event.update(outcome="baseline_failed",terminated=True,**state.failure)
            raise
        state.base_completed_tokens += count
        event["outcome"] = "base"
        # Return the original object: no optional state validation or zero multiply.
        if action == "BASE":
            return result,event
        try:
            if cold:
                state.remaining -= MEMORY_INIT_COST; state.memory_init_attempts += 1
                event["charged"] += MEMORY_INIT_COST; event["remaining"] = state.remaining
                self.memory_model = self.memory_factory()
                event["memory_initialized"] = True
            state.remaining -= MEMORY_COST*count; state.memory_attempt_tokens += count
            event["charged"] += MEMORY_COST*count; event["remaining"] = state.remaining
            self.memory_forward_attempts += 1
            event["memory_forward_attempted"] = True
            extra = self.memory_model(tokens,state.memory)
            logits, cache = extra["logits"],extra["state"]
            valid = (logits.shape == result["logits"].shape and torch.isfinite(logits).all()
                     and isinstance(cache,(list,tuple)) and len(cache) == 2)
            if not valid or any(len(pair) != 2 or any(
                    value.shape != (1,16) or not torch.isfinite(value).all() for value in pair) for pair in cache):
                raise FloatingPointError("invalid optional logits or recurrent cache")
            combined = result["logits"]+self.residual_scale*logits
            if not torch.isfinite(combined).all():
                raise FloatingPointError("invalid combined logits")
            state.memory = cache; state.memory_completed_tokens += count
            event["outcome"] = "memory"
            return dict(result,logits=combined),event
        except Exception as error:
            # Charge the attempted branch; the usable BASE cache/result already exist.
            state.memory = None
            event.update(outcome="explicit_base_fallback",error_type=type(error).__name__,
                         error=str(error),optional_charge_retained=True)
            return result,event

