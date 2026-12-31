"""Bind complete stored heads to native projection and native alpha scoring.

The existing R2 integer state and recurrence are reused without relabeling.
Host integer inequalities audit the native quotient; no host floor quotient
supplies the decision view. Fraction arithmetic reports explicit error bounds.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
import platform
import struct
import sys

import numpy as np

from ..exact_integer_cell_20261231 import binding as legacy
from ..exact_integer_projection_20261231 import raw as projection_raw

digest, canonical = legacy.digest, legacy.canonical
fraction_text, parse_fraction_text = legacy.fraction_text, legacy.parse_fraction_text
BoundExactBank, NativeIntegerState = legacy.BoundExactBank, legacy.NativeIntegerState
SCHEMA = "hepta.exact-integer-native-projection-ndu-decision.v1"
LEGACY_BINDING_SHA256 = "a08af49442902858ff0bb3c461445e41f9d90a66f94bb7199846a4e3f3a461f7"
QUALIFIED_BANK_RUNTIME = "5d0ff8646175952019907140e0b3910b8a651730edffd654d3496e3d70ae97ec"
PROJECTION_SOURCE = {"bytes":19843,"sha256":"1f4d763467f8e97b305b44b210278975e2427124ee8b6db2e8f8e139db15d048"}
PROJECTION_IMAGE = {"bytes":38424,"sha256":"8764ffadc2b94692f05388c5c643e38aba79b66137550d9c7e1ad43eb3dd595c"}
ALPHA_SOURCE = {"bytes":12115,"sha256":"5293c621f991cdb6193c7aa9140772ab56292c336299bf2086ba92ee50681f24"}
ALPHA_IMAGE = {"bytes":26176,"sha256":"e9901eee2776c287bfa5bce9af2850eb6bebff63a4c763bee3ce06810b33147b"}


def dependencies():
    return (legacy, legacy.codec, legacy.admission, legacy.admission.floating,
            legacy.integer_raw, legacy.compiler, legacy.alpha_model, legacy.alpha_raw,
            legacy.hia_loader, legacy.native_f32_patch_adapter, projection_raw)


def _component(native, source_pin, image_pin, role):
    receipt = native.receipt
    if (type(receipt) is not dict or receipt.get("source") != source_pin
            or receipt.get("native_image") != image_pin or type(receipt.get("installation")) is not dict):
        raise ValueError("unqualified "+role+" source or native image")
    return dict(role=role, source=receipt["source"], native_image=receipt["native_image"], installation=receipt["installation"])


def runtime_identity(projection_native, alpha_native, bank):
    if type(bank) is not BoundExactBank or bank.runtime_id != QUALIFIED_BANK_RUNTIME:
        raise ValueError("unchanged qualified R2 integer runtime required")
    if digest(Path(legacy.__file__).read_bytes()) != LEGACY_BINDING_SHA256:
        raise ValueError("frozen R2 binding source changed")
    projection = _component(projection_native, PROJECTION_SOURCE, PROJECTION_IMAGE, "integer-projection")
    alpha = _component(alpha_native, ALPHA_SOURCE, ALPHA_IMAGE, "alpha-readout")
    paths = [Path(module.__file__) for module in dependencies()]
    paths += [Path(projection_raw.__file__).with_name("exact_project_q30.hepta"),
              Path(legacy.integer_raw.__file__).with_name("exact_bank_step.hepta"),
              Path(legacy.alpha_raw.__file__).with_name("ndu_alpha_q30.hepta")]
    root = Path(__file__).resolve().parents[3]
    record = dict(schema="hepta.exact-integer-cell-projection-runtime.v1",
        binding_sha256=digest(Path(__file__).read_bytes()), bank_runtime=bank.runtime_id,
        projection=projection, alpha=alpha, raw_projection_profile=projection_raw.RUNTIME_ID,
        dependencies={str(p.relative_to(root)):digest(p.read_bytes()) for p in paths},
        projection_abi=dict(input="EIS1",output="EIP1",fraction_bits=30,max_k=64,max_limbs=1023,
                            scratch="two L+1 limb arrays, zero on success",cursor="unchanged"),
        interpreter=dict(python=platform.python_version(),numpy=np.__version__,
                         machine=platform.machine(),byteorder=sys.byteorder),
        route="actual HIA integer projection then actual HIA Q24 alpha scores",
        host_work="complete artifact admission, exact inequality checks and Fraction error reporting",
        recurrence="unchanged R2 exact integer state; no projected-state feedback")
    return digest(canonical(record)), record


@dataclass(frozen=True)
class BoundProjectedNDUHead(legacy.BoundExactNDUHead):
    """A complete immutable head; runtime_id names both native query stages."""

    def __post_init__(self):
        super().__post_init__()
        if self.bank.runtime_id != QUALIFIED_BANK_RUNTIME:
            raise ValueError("unchanged qualified R2 bank identity required")

    def query(self, projection_native, alpha_native, state, horizon=None):
        cursor, masses = self.bank.validate(state)
        runtime, implementation = runtime_identity(projection_native, alpha_native, self.bank)
        if runtime != self.runtime_id:
            raise ValueError("native projection/scorer or complete host dependency identity changed")
        requested_horizon = horizon
        feasible_horizon = self.bank.available_observations(state, self.head.horizon)
        horizon = feasible_horizon if horizon is None else horizon
        if type(horizon) is not int or not 0 <= horizon <= self.head.horizon:
            raise ValueError("finite remaining observation horizon required")
        if horizon > feasible_horizon:
            raise ValueError("requested horizon exceeds remaining observation or integer-capacity budget")
        table = ("genesis" if cursor == 0 else "ordinary")+"_"+str(horizon)
        matrix = self.head.weights[table]
        payload_before = state.payload
        status, projected, projection_receipt = projection_native.project(payload_before)
        if status:
            raise RuntimeError("admitted exact state rejected by native projection")
        k, limbs, projected_cursor, words = projection_raw.parse_output(projected)
        if (k, limbs, projected_cursor) != (self.bank.k, self.bank.limbs, cursor):
            raise RuntimeError("native projection changed dimensions or cursor")
        total, mass = sum(masses), sum(words)
        if any(not q*total <= projection_raw.Q30*m < (q+1)*total for q, m in zip(words, masses)):
            raise RuntimeError("native projected words fail exact floor inequalities")
        deficit = projection_raw.Q30-mass
        epsilon = sum((abs(F(q, mass)-F(m, total)) for q, m in zip(words, masses)), F(0))
        epsilon_bound = F(2*deficit, projection_raw.Q30)
        if epsilon > epsilon_bound:
            raise ArithmeticError("native normalized projection exceeds its mass-deficit bound")
        envelope = legacy.alpha_raw.state(words, len(matrix), cursor)
        status, after, alpha_receipt = alpha_native.query(self.configs[table], envelope)
        if status:
            raise RuntimeError("admitted native projected readout rejected by native alpha")
        prefix = 16+4*len(words)
        if len(after) != len(envelope) or after[:prefix] != envelope[:prefix]:
            raise RuntimeError("native alpha changed temporary posterior, cursor or extent")
        scores = struct.unpack_from("<"+"Q"*len(matrix), after, prefix)
        selected = struct.unpack_from("<I", after, len(after)-4)[0]
        if selected != max(range(len(scores)), key=lambda index:scores[index]):
            raise RuntimeError("native alpha maximum differs from returned integer scores")
        values = [F(score-legacy.alpha_raw.BIAS*mass, legacy.alpha_raw.Q24*mass) for score in scores]
        radii = []
        for row, delta in zip(matrix, self.head.weights[table+"_rounding"]):
            exact = [F.from_float(float(x)) for x in row]
            radii.append((max(exact)-min(exact))*epsilon/2+F.from_float(float(delta)))
        lower, upper = [v-e for v,e in zip(values,radii)], [v+e for v,e in zip(values,radii)]
        policies = self.head.weights[table+"_policy"]
        action = int(policies[selected, 0])
        same_lower = max(lower[i] for i in range(len(matrix)) if int(policies[i,0]) == action)
        other_upper = max(upper[i] for i in range(len(matrix)) if int(policies[i,0]) != action)
        self.bank.validate(state)
        if state.payload != payload_before:
            raise RuntimeError("query changed exact recurrent state")
        result = dict(schema=SCHEMA, head_id=self.head_id, head_archive=self.weights_id,
            model_id=state.model_id, bank_archive=state.weights_id, bank_config=state.config_id,
            bank_budget=state.budget_id, bank_runtime=state.runtime_id, scorer_runtime=self.runtime_id,
            projection_runtime=digest(canonical(implementation["projection"])),
            alpha_runtime=digest(canonical(implementation["alpha"])),
            raw_projection_profile=projection_raw.RUNTIME_ID,
            state_payload_sha256=digest(payload_before), projection_output_sha256=digest(projected),
            alpha_config_sha256=digest(self.configs[table]), alpha_output_sha256=digest(after),
            cursor=cursor, table=table, remaining_horizon=horizon, selected_row=selected, action=action,
            requested_horizon=requested_horizon, feasible_horizon=feasible_horizon,
            kind="observe" if action == self.head.actions else "terminal",
            child_rows=policies[selected,1:].tolist(), value_at_projected_belief_fraction=fraction_text(values[selected]),
            projected_mass_units=mass, projected_mass_deficit=deficit,
            projected_state_sha256=digest(envelope[:prefix]),
            projection_l1_error_fraction=fraction_text(epsilon), projection_l1_bound_fraction=fraction_text(epsilon_bound),
            optimal_value_interval_at_exact_belief=[fraction_text(max(lower)),fraction_text(max(upper))],
            selected_policy_regret_bound_fraction=fraction_text(max(F(0),max(upper)-lower[selected])),
            action_stable_at_exact_belief=same_lower > other_upper,
            row_error_radius_fractions=[fraction_text(x) for x in radii],
            state_was_modified=False, recurrent_projection_feedback=False, host_projection_quotient_used=False,
            external_action_executed=False,
            scope="finite complete model/objective; HIA projection and alpha scores; host exact error reporting")
        return result, dict(projection=projection_receipt, alpha=alpha_receipt)
