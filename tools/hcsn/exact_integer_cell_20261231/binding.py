"""Keep exact native recurrence separate from a temporary Q30 decision view."""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
from types import MappingProxyType

from ..exact_integer_belief_20261231 import codec, model as admission
from ..exact_integer_native_20261231 import raw as integer_raw
from ..ndu_alpha_20261231 import compiler, model as alpha_model
from ..ndu_alpha_native_20261231 import raw as alpha_raw
from ..numeric_belief_native_20261231 import hia_loader, native_f32_patch_adapter

SCHEMA = "hepta.exact-integer-native-checkpoint.v1"
MAX_FRACTION_BITS = 65536


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fraction_text(value):
    """Bounded decimal formatting without changing Python's process-wide limit.

    Admitted state masses have at most 32736 bits; normalization, Q24 rows
    and F64 coefficient bounds stay below this explicit 65536-bit envelope.
    Each built-in decimal conversion is limited to a nine-digit chunk.
    """
    if type(value) is not F or max(abs(value.numerator).bit_length(),value.denominator.bit_length()) > MAX_FRACTION_BITS:
        raise ValueError("exact decision fraction exceeds explicit serialization budget")
    def decimal(number):
        if not number:return "0"
        sign = "-" if number < 0 else ""
        number,parts = abs(number),[]
        while number:
            number,remainder = divmod(number,1000000000)
            parts.append(remainder)
        return sign+str(parts[-1])+"".join(format(part,"09d") for part in reversed(parts[:-1]))
    numerator = decimal(value.numerator)
    return numerator if value.denominator == 1 else numerator+"/"+decimal(value.denominator)


def parse_fraction_text(text):
    """Read the canonical bounded format without a global int-string override."""
    if type(text) is not str or not 1 <= len(text) <= 40000:
        raise ValueError("bounded exact fraction text required")
    parts = text.split("/")
    if len(parts) not in (1,2):raise ValueError("one rational separator required")
    values=[]
    for index,part in enumerate(parts):
        negative = part.startswith("-") and index == 0
        digits = part[1:] if negative else part
        if not digits or any(c not in "0123456789" for c in digits):
            raise ValueError("canonical decimal fraction required")
        number=0
        for offset in range(0,len(digits),9):
            chunk=digits[offset:offset+9]
            number=number*10**len(chunk)+int(chunk)
            if number.bit_length() > MAX_FRACTION_BITS:
                raise ValueError("exact fraction exceeds explicit parsing budget")
        values.append(-number if negative else number)
    if len(values)==2 and values[1]<=0:raise ValueError("positive rational denominator required")
    result=F(values[0],values[1] if len(values)==2 else 1)
    if fraction_text(result)!=text:raise ValueError("reduced canonical fraction text required")
    return result


def runtime_identity(native, role):
    if role not in ("integer-recurrence", "alpha-readout"):
        raise ValueError("explicit numerical role required")
    dependencies = (codec, admission, admission.floating, integer_raw, compiler, alpha_model,
                    alpha_raw, hia_loader, native_f32_patch_adapter)
    record = dict(schema="hepta.exact-integer-cell-runtime.v1", role=role,
        source=native.receipt["source"], native_image=native.receipt["native_image"],
        installation=native.receipt["installation"], binding_sha256=digest(Path(__file__).read_bytes()),
        dependencies={module.__name__:digest(Path(module.__file__).read_bytes()) for module in dependencies},
        recurrence="native exact unsigned integer limbs; no normalization or rescale",
        readout="host exact integer projection; native Q24 alpha scores; no recurrent feedback")
    return digest(canonical(record)), record


@dataclass(frozen=True)
class NativeIntegerState:
    model_id: str
    weights_id: str
    config_id: str
    budget_id: str
    runtime_id: str
    payload: bytes


@dataclass(frozen=True)
class BoundExactBank:
    weights: bytes
    runtime_id: str
    limbs: int = 66
    max_steps: int = 64

    def __post_init__(self):
        if not admission.identity(self.runtime_id):
            raise ValueError("exact native runtime identity required")
        admitted = admission.ExactBank(self.weights, self.limbs, self.max_steps)
        for key in ("model", "model_id", "weights_id", "k", "config", "config_id", "genesis",
                    "budget_id", "budget_bytes", "admission_bytes"):
            object.__setattr__(self, key, getattr(admitted, key))
        self.validate(self.initial())

    def initial(self):
        return NativeIntegerState(self.model_id, self.weights_id, self.config_id,
                                  self.budget_id, self.runtime_id, self.genesis)

    def validate(self, state):
        if (type(state) is not NativeIntegerState or any(getattr(state, key) != getattr(self, key)
                for key in ("model_id", "weights_id", "config_id", "budget_id", "runtime_id"))):
            raise ValueError("native model/archive/config/budget/runtime identity mismatch")
        k, limbs, cursor, masses = codec.decode_payload(state.payload)
        if k != self.k or limbs != self.limbs or cursor > self.max_steps or any(value <= 0 for value in masses):
            raise ValueError("bounded positive exact native state required")
        if cursor == 0 and state.payload != self.genesis:
            raise ValueError("native genesis must equal the complete stored prior")
        return cursor, masses

    def available_observations(self,state,limit):
        """Conservatively admit every observation branch up to a finite depth."""
        cursor,masses=self.validate(state)
        if type(limit) is not int or limit<0:
            raise ValueError("explicit nonnegative planning depth required")
        limit=min(limit,self.max_steps-cursor)
        bits=max(value.bit_length() for value in masses)
        spare_limit=32*(self.limbs-1)
        admitted=0
        while admitted<limit and bits<=spare_limit:
            bits+=16 if cursor+admitted==0 else 32
            admitted+=1
        return admitted

    def step(self, native, observation, state=None):
        state = self.initial() if state is None else state
        cursor, masses = self.validate(state)
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("one signed integer observation required")
        if cursor >= self.max_steps:
            raise admission.StepRejected(14, "declared exact native observation budget exhausted")
        if runtime_identity(native, "integer-recurrence")[0] != self.runtime_id:
            raise ValueError("native integer recurrence implementation changed")
        before = codec.envelope(state.payload)
        code, after, receipt = native.step(self.config, before, (observation+1)//2)
        if code:
            if after != before:
                raise RuntimeError("rejected native integer step changed bytes")
            raise admission.StepRejected(code, "native exact update rejected without state change")
        payload = after[:len(state.payload)]
        if after != payload+payload[16:]:
            raise RuntimeError("native integer output scratch does not match final state")
        proposed = NativeIntegerState(self.model_id, self.weights_id, self.config_id,
                                     self.budget_id, self.runtime_id, payload)
        next_cursor, updated = self.validate(proposed)
        if next_cursor != cursor+1:
            raise RuntimeError("native exact clock did not advance once")
        evidence = F(sum(updated), sum(masses)*(codec.D if cursor == 0 else codec.D**2))
        return proposed, evidence, receipt

    def checkpoint(self, state):
        self.validate(state)
        return canonical(dict(schema=SCHEMA, **{key:getattr(state, key) for key in
            ("model_id", "weights_id", "config_id", "budget_id", "runtime_id")},
            payload_hex=state.payload.hex(), payload_sha256=digest(state.payload)))

    def restore(self, raw):
        if type(raw) is not bytes or len(raw) > 2*codec.MAX_ENVELOPE+4096:
            raise ValueError("bounded immutable native integer checkpoint required")
        item = json.loads(raw, object_pairs_hook=admission.unique_object)
        keys = {"schema", "model_id", "weights_id", "config_id", "budget_id", "runtime_id", "payload_hex", "payload_sha256"}
        if type(item) is not dict or set(item) != keys or item["schema"] != SCHEMA or type(item["payload_hex"]) is not str:
            raise ValueError("exact native checkpoint schema required; CPU state is a distinct type")
        payload = bytes.fromhex(item["payload_hex"])
        if payload.hex() != item["payload_hex"] or digest(payload) != item["payload_sha256"]:
            raise ValueError("canonical native checkpoint payload identity mismatch")
        state = NativeIntegerState(*(item[key] for key in
            ("model_id", "weights_id", "config_id", "budget_id", "runtime_id")), payload)
        self.validate(state)
        return state


def project(masses):
    """A fresh query-only view. The exact integer state is never overwritten."""
    if (type(masses) is not tuple or not 2 <= len(masses) <= 128 or len(masses)%2
            or any(type(x) is not int or x <= 0 for x in masses)):
        raise ValueError("positive immutable complete integer masses required")
    total = sum(masses)
    words = tuple(alpha_raw.Q30*x//total for x in masses)
    mass = sum(words)
    deficit = alpha_raw.Q30-mass
    if not 0 <= deficit < len(masses) or mass <= 0:
        raise ArithmeticError("temporary Q30 projection mass invariant failed")
    exact_error = sum((abs(F(q, mass)-F(m, total)) for q,m in zip(words,masses)), F(0))
    bound = F(2*deficit, alpha_raw.Q30)
    if exact_error > bound:
        raise ArithmeticError("temporary normalized projection error bound failed")
    return words, exact_error, bound


@dataclass(frozen=True)
class BoundExactNDUHead:
    weights: bytes
    bank: BoundExactBank
    runtime_id: str

    def __post_init__(self):
        if (type(self.weights) is not bytes or type(self.bank) is not BoundExactBank
                or not admission.identity(self.runtime_id)):
            raise ValueError("complete immutable alpha archive and exact native bank required")
        head = alpha_model.NDUHead(self.weights, self.bank.model)
        configs = {}
        for phase in ("genesis", "ordinary"):
            for horizon in range(head.horizon+1):
                table = phase+"_"+str(horizon)
                matrix = head.weights[table]
                if not 1 <= len(matrix) <= 2047:
                    raise ValueError("native alpha row limit exceeded")
                rows = []
                for row in matrix:
                    integers = []
                    for word in row:
                        scaled = F.from_float(float(word))*alpha_raw.Q24
                        if abs(float(word)) > 8 or scaled.denominator != 1:
                            raise ValueError("all alpha coefficients must be exact bounded Q24")
                        integers.append(int(scaled))
                    rows.append(integers)
                configs[table] = alpha_raw.config(rows, 0 if phase == "genesis" else 1)
        for key,value in dict(head=head, head_id=head.identity, weights_id=digest(self.weights),
                              configs=MappingProxyType(configs)).items():
            object.__setattr__(self, key, value)

    def query(self, native, state, horizon=None):
        cursor, masses = self.bank.validate(state)
        if runtime_identity(native, "alpha-readout")[0] != self.runtime_id:
            raise ValueError("native alpha readout implementation changed")
        requested_horizon = horizon
        feasible_horizon = self.bank.available_observations(state,self.head.horizon)
        horizon = feasible_horizon if horizon is None else horizon
        if type(horizon) is not int or not 0 <= horizon <= self.head.horizon:
            raise ValueError("finite remaining observation horizon required")
        if horizon>feasible_horizon:
            raise ValueError("requested policy horizon exceeds remaining observation or integer-capacity budget")
        table = ("genesis" if cursor == 0 else "ordinary")+"_"+str(horizon)
        matrix = self.head.weights[table]
        words, epsilon, epsilon_bound = project(masses)
        envelope = alpha_raw.state(words, len(matrix), cursor)
        status, after, receipt = native.query(self.configs[table], envelope)
        if status:
            raise RuntimeError("admitted temporary readout rejected by native alpha kernel")
        prefix = 16+4*len(words)
        if after[:prefix] != envelope[:prefix]:
            raise RuntimeError("native alpha query changed temporary posterior or clock")
        scores = struct.unpack_from("<"+"Q"*len(matrix), after, prefix)
        selected = struct.unpack_from("<I", after, len(after)-4)[0]
        if selected != max(range(len(scores)), key=lambda index:scores[index]):
            raise RuntimeError("native alpha maximum disagrees with returned integer scores")
        mass = sum(words)
        values = [F(score-alpha_raw.BIAS*mass, alpha_raw.Q24*mass) for score in scores]
        radii = []
        for row, delta in zip(matrix, self.head.weights[table+"_rounding"]):
            exact = [F.from_float(float(x)) for x in row]
            radii.append((max(exact)-min(exact))*epsilon/2+F.from_float(float(delta)))
        lower, upper = [v-e for v,e in zip(values,radii)], [v+e for v,e in zip(values,radii)]
        policies = self.head.weights[table+"_policy"]
        action = int(policies[selected, 0])
        same_lower = max(lower[i] for i in range(len(matrix)) if int(policies[i,0]) == action)
        other_upper = max(upper[i] for i in range(len(matrix)) if int(policies[i,0]) != action)
        result = dict(schema="hepta.exact-integer-ndu-decision.v1", head_id=self.head_id,
            head_archive=self.weights_id, model_id=state.model_id, bank_archive=state.weights_id,
            bank_config=state.config_id, bank_budget=state.budget_id, bank_runtime=state.runtime_id,
            scorer_runtime=self.runtime_id, state_payload_sha256=digest(state.payload),
            cursor=cursor, table=table, remaining_horizon=horizon, selected_row=selected, action=action,
            requested_horizon=requested_horizon,feasible_horizon=feasible_horizon,
            kind="observe" if action == self.head.actions else "terminal",
            child_rows=policies[selected,1:].tolist(), value_at_projected_belief_fraction=fraction_text(values[selected]),
            projected_mass_units=mass, projected_mass_deficit=alpha_raw.Q30-mass,
            projected_state_sha256=digest(envelope[:prefix]),
            projection_l1_error_fraction=fraction_text(epsilon), projection_l1_bound_fraction=fraction_text(epsilon_bound),
            optimal_value_interval_at_exact_belief=[fraction_text(max(lower)),fraction_text(max(upper))],
            selected_policy_regret_bound_fraction=fraction_text(max(F(0),max(upper)-lower[selected])),
            action_stable_at_exact_belief=same_lower > other_upper,
            row_error_radius_fractions=[fraction_text(x) for x in radii],
            state_was_modified=False, recurrent_projection_feedback=False, external_action_executed=False,
            scope="finite compiled model/objective; host integer readout projection and native alpha scores")
        return result, receipt
