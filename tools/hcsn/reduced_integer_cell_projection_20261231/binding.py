"""Immutable reduced scoring views of complete admitted NDU heads."""
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
from types import MappingProxyType
import struct
from ..exact_integer_cell_projection_20261231 import binding as full
from research.ndu_exact_row_reduction_20261231 import reduce

legacy, projection_raw = full.legacy, full.projection_raw
digest, canonical, fraction_text = full.digest, full.canonical, full.fraction_text
BoundExactBank, NativeIntegerState = full.BoundExactBank, full.NativeIntegerState
SCHEMA = "hepta.reduced-integer-native-projection-ndu-decision.v1"
MAX_REDUCED_ROWS = 64

def runtime_identity(projection_native, alpha_native, bank):
    original, record = full.runtime_identity(projection_native, alpha_native, bank)
    implementation = dict(record)
    implementation.update(schema="hepta.reduced-integer-cell-projection-runtime.v1",
        original_query_runtime=original,
        reduced_binding_sha256=digest(Path(__file__).read_bytes()),
        reduction_source_sha256=digest(Path(reduce.__file__).read_bytes()),
        max_reduced_rows=MAX_REDUCED_ROWS,
        larger_table_policy="identity view; complete original score table",
        view_admission="derived from complete admitted immutable archive; no external plan input",
        route="actual HIA integer projection then same-action reduced HIA Q24 alpha scores")
    return digest(canonical(implementation)), implementation

@dataclass(frozen=True)
class BoundReducedNDUHead(full.BoundProjectedNDUHead):
    def __post_init__(self):
        super().__post_init__()
        original_configs = self.configs
        configs, retained, plans = {}, {}, {}
        for phase in ("genesis", "ordinary"):
            for horizon in range(self.head.horizon + 1):
                table = phase + "_" + str(horizon)
                matrix = self.head.weights[table]
                if len(matrix) <= MAX_REDUCED_ROWS:
                    plan = reduce.build(matrix, self.head.weights[table+"_rounding"],
                                        self.head.weights[table+"_policy"])
                    keep = tuple(plan["kept_original_rows"])
                    config = reduce.config(plan, int(phase == "ordinary"))
                else:
                    keep = tuple(range(len(matrix)))
                    config = original_configs[table]
                    plan = dict(schema="hepta.ndu-identity-scoring-view.v1",
                        original_rows=len(matrix), dimension=matrix.shape[1],
                        original_config_sha256=digest(config), kept_original_rows=keep,
                        reason="declared reduction construction row budget")
                retained[table], configs[table], plans[table] = keep, config, canonical(plan)
        views = dict(head_archive=self.weights_id,
            plans={name:digest(blob) for name,blob in plans.items()},
            configurations={name:digest(blob) for name,blob in configs.items()})
        for name,value in dict(configs=MappingProxyType(configs),
                original_configs=original_configs, retained=MappingProxyType(retained),
                plans=MappingProxyType(plans), view_id=digest(canonical(views))).items():
            object.__setattr__(self, name, value)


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
        keep = self.retained[table]
        count = len(keep)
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
        if epsilon > F(2*len(words), projection_raw.Q30):
            raise ArithmeticError("projected belief exceeds the reduction proof domain")
        envelope = legacy.alpha_raw.state(words, count, cursor)
        status, after, alpha_receipt = alpha_native.query(self.configs[table], envelope)
        if status:
            raise RuntimeError("admitted native projected readout rejected by native alpha")
        prefix = 16+4*len(words)
        if len(after) != len(envelope) or after[:prefix] != envelope[:prefix]:
            raise RuntimeError("native alpha changed temporary posterior, cursor or extent")
        scores = struct.unpack_from("<"+"Q"*count, after, prefix)
        selected = struct.unpack_from("<I", after, len(after)-4)[0]
        if selected != max(range(len(scores)), key=lambda index:scores[index]):
            raise RuntimeError("native alpha maximum differs from returned integer scores")
        compact_selected = selected
        selected = keep[compact_selected]
        values = [F(score-legacy.alpha_raw.BIAS*mass, legacy.alpha_raw.Q24*mass) for score in scores]
        radii = []
        for original in keep:
            row = matrix[original]
            delta = self.head.weights[table+"_rounding"][original]
            exact = [F.from_float(float(x)) for x in row]
            radii.append((max(exact)-min(exact))*epsilon/2+F.from_float(float(delta)))
        lower, upper = [v-e for v,e in zip(values,radii)], [v+e for v,e in zip(values,radii)]
        policies = self.head.weights[table+"_policy"]
        action = int(policies[selected, 0])
        same_lower = max(lower[i] for i, original in enumerate(keep) if int(policies[original,0]) == action)
        other_upper = max(upper[i] for i, original in enumerate(keep) if int(policies[original,0]) != action)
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
            child_rows=policies[selected,1:].tolist(), value_at_projected_belief_fraction=fraction_text(values[compact_selected]),
            projected_mass_units=mass, projected_mass_deficit=deficit,
            projected_state_sha256=digest(envelope[:prefix]),
            projection_l1_error_fraction=fraction_text(epsilon), projection_l1_bound_fraction=fraction_text(epsilon_bound),
            optimal_value_interval_at_exact_belief=[fraction_text(max(lower)),fraction_text(max(upper))],
            selected_policy_regret_bound_fraction=fraction_text(max(F(0),max(upper)-lower[compact_selected])),
            action_stable_at_exact_belief=same_lower > other_upper,
            scoring_view_id=self.view_id, compact_selected_row=compact_selected,
            scored_original_rows=list(keep), original_score_rows=len(matrix), scored_rows=count,
            original_alpha_config_sha256=digest(self.original_configs[table]),
            row_error_radius_fractions=[fraction_text(x) for x in radii],
            state_was_modified=False, recurrent_projection_feedback=False, host_projection_quotient_used=False,
            external_action_executed=False,
            scope="finite complete model/objective; same-action reduced HIA scores; original policy indices and children")
        return result, dict(projection=projection_receipt, alpha=alpha_receipt)
