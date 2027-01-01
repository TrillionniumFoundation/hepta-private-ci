"""DRAFT scientific kernel; not an owner, source freeze or execution admission.

No call is made at import.  A separately reviewed owner must bind all modules,
inputs, runtime and output custody before invoking this function once.  This
component accepts observations and full saved Gaussian states, never labels,
family, seed, true parameters, rewards or a caller-supplied eligibility flag.
"""
from fractions import Fraction
import hashlib
import math

from representation_lifts import (
    ARM_ORDER, GRID_P, GRID_H, fixed_five_designs, node_bin_map,
    pushforward_saved_gaussian, ideal_posterior_simplex_interval,
    observed_readout_error, primary_association_decomposition,
)

FIELD_ORDER = (
    "hcsn_parent", "hcsn_mixed_sign_control", "hcsn_nonnegative_residual",
    "ewma_parent", "ewma_mixed_sign_control", "ewma_nonnegative_residual",
)
FIELD_SHA256 = {
    "hcsn_parent": "e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5",
    "ewma_parent": "34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c",
    "hcsn_mixed_sign_control": "d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd",
    "ewma_mixed_sign_control": "0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7",
    "hcsn_nonnegative_residual": "3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff",
    "ewma_nonnegative_residual": "8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e",
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def invoke(ledger, guard, name, function, *args, **kwargs):
    guard()
    entry = ledger["calls"].setdefault(name, dict(entered=0, completed=0, raised=0))
    entry["entered"] += 1
    try:
        result = function(*args, **kwargs)
    except BaseException:
        entry["raised"] += 1
        raise
    entry["completed"] += 1
    return result


class CellMeter:
    def __init__(self, cell, ledger, guard):
        self.cell, self.ledger, self.guard = cell, ledger, guard

    def __getattr__(self, name):
        return getattr(self.cell, name)

    def initial(self):
        return invoke(self.ledger, self.guard, "core_initial", self.cell.initial)

    def step(self, *args, **kwargs):
        return invoke(self.ledger, self.guard, "core_step", self.cell.step, *args, **kwargs)


class BankMeter:
    def __init__(self, bank, prefix, ledger, guard):
        self.bank, self.prefix, self.ledger, self.guard = bank, prefix, ledger, guard

    def __getattr__(self, name):
        return getattr(self.bank, name)

    def forecast(self, *args):
        return invoke(self.ledger, self.guard, self.prefix+"_forecast", self.bank.forecast, *args)

    def observe(self, *args):
        return invoke(self.ledger, self.guard, self.prefix+"_observe", self.bank.observe, *args)

    def latent_score(self):
        return invoke(self.ledger, self.guard, self.prefix+"_latent_score", self.bank.latent_score)


def outward(value):
    """Two binary64 bounds for a computed exact rational; no libm error claim."""
    need(type(value) is Fraction, "exact rational")
    centre = float(value)
    need(math.isfinite(centre), "bounded rational output")
    q = Fraction.from_float(centre)
    low = centre if q <= value else math.nextafter(centre, -math.inf)
    high = centre if q >= value else math.nextafter(centre, math.inf)
    need(Fraction.from_float(low) <= value <= Fraction.from_float(high), "outward enclosure")
    return dict(lower_hex=low.hex(), upper_hex=high.hex())


def prediction_panel(observation_rows, gaussian_states, p_nodes, h_nodes,
                     fields, cells, *, np, task_model, contract, guard,
                     write_row, ledger):
    """Exactly 64 diagnostic flows; publish labels only in a later owner phase.

    Modules/arrays are supplied only by the future bound owner.  This interface
    is not an authority check.  write_row must fsync each complete JSON record.
    Ledger entries are attempted/completed interface calls, not a claim to count
    every scalar operation inside NumPy, Fraction or the original source.
    """
    need(type(ledger) is dict and ledger == {}, "fresh one-shot ledger")
    ledger.update(started=True, completed=False, calls={}, rows_completed=0)
    need(type(observation_rows) is tuple and len(observation_rows) == 64,
         "all 64 original ordered observations")
    need(type(gaussian_states) is tuple and len(gaussian_states) == 64,
         "all 64 original T64 full joint states")
    need(np.__version__ == "2.3.5", "original numerical version or a new protocol required")
    need(tuple(cells) == ("fast", "slow") and set(fields) == set(FIELD_ORDER), "fixed roles")
    need(tuple(task_model.CLOCK.BAYES_P) == GRID_P
         and tuple(task_model.CLOCK.BAYES_H) == GRID_H, "original binary64 grid")
    for name, cell in cells.items():
        need(cell.backend == "numpy" and cell.encoder == "explicit-numeric32-box-v1",
             "original CPU numeric32 backend; no implicit HIA/native dispatch")
        projection = cell.core["input_projection.weight"]
        need(projection.ndim == 2 and projection.shape[1] == 32
             and np.array_equal(projection[:, 1:], np.zeros_like(projection[:, 1:])),
             "binary-only embedding requires exact-zero nuisance projection: "+name)
    field_bytes = {}
    for name in FIELD_ORDER:
        value = fields[name]
        need(value.dtype == np.dtype("<f4") and value.shape == (2, 48)
             and not value.flags.writeable and bool(np.isfinite(value).all()), "fixed F32 field")
        raw = value.tobytes(order="C")
        need(hashlib.sha256(raw).hexdigest() == FIELD_SHA256[name], "original 96 words")
        field_bytes[name] = raw
    mapping = invoke(ledger, guard, "node_bin_map", node_bin_map, p_nodes, h_nodes)
    metered_cells = {k:CellMeter(v, ledger, guard) for k, v in cells.items()}
    for flow in range(64):
        observations = observation_rows[flow]
        need(type(observations) is tuple and len(observations) == 64
             and all(type(v) is int and v in (-1, 1) for v in observations), "original binary events")
        bank = invoke(ledger, guard, "observation_bank_construct", task_model.ObservationBank, metered_cells)
        bank.bayes = BankMeter(bank.bayes, "old_bayes", ledger, guard)
        bank.gate = BankMeter(bank.gate, "expert_gate", ledger, guard)
        for observation in observations:
            x = np.zeros(32, dtype=np.float64)
            x[0] = observation
            invoke(ledger, guard, "observation_bank_observe", bank.observe, x)
        terminal = invoke(ledger, guard, "observation_bank_terminal", bank.terminal, ablate=False)
        need(terminal["core_calls"] == 130 and bank.bayes.observations == 64, "original terminal timing")
        q = invoke(ledger, guard, "original_joint", contract.joint, bank.bayes)
        original_q = tuple(float(v) for v in q)
        gaussian_q, gaussian_total = invoke(
            ledger, guard, "gaussian_pushforward", pushforward_saved_gaussian,
            gaussian_states[flow], mapping, cursor=64)
        designs, info = invoke(ledger, guard, "five_designs", fixed_five_designs,
                               original_q, gaussian_q, gaussian_total)
        row = dict(schema="hepta.representation48.prediction-row.v1", flow=flow,
                   observations_consumed=64, label_access=False, new_weight_words=0,
                   original_joint_hex=[v.hex() for v in original_q],
                   old_features={}, designs={}, scores={}, ideal_domains={},
                   primary_association={}, quantities={k:outward(info[k]) for k in
                   ("original_total", "gaussian_total", "original_plus_probability", "gaussian_plus_probability")},
                   canonical_probabilities={
                       "ORIGINAL_JOINT_MARGINAL":dict(numerator=str(info["original_plus_probability"].numerator),
                                                     denominator=str(info["original_plus_probability"].denominator)),
                       "GAUSSIAN_JOINT_MARGINAL":dict(numerator=str(info["gaussian_plus_probability"].numerator),
                                                     denominator=str(info["gaussian_plus_probability"].denominator))},
                   canonical_actions={
                       "ORIGINAL_JOINT_MARGINAL":1 if info["original_plus_probability"] > Fraction(1, 2) else -1,
                       "GAUSSIAN_JOINT_MARGINAL":1 if info["gaussian_plus_probability"] > Fraction(1, 2) else -1,
                       "LAST_OBSERVATION":observations[-1]},
                   original_unknown_bayes_score_hex=float(terminal["baselines"]["unknown_bayes"]).hex())
        old_features = {r:tuple(float(v) for v in terminal[r]) for r in ("hcsn", "ewma")}
        for r, values in old_features.items():
            row["old_features"][r] = [v.hex() for v in values]
        for arm in ARM_ORDER:
            row["designs"][arm] = dict(q_hex=[v.hex() for v in designs[arm]["consumer_q"]],
                                       pointwise_lift_rounding_l1=outward(designs[arm]["rounding_l1"]))
        for name in FIELD_ORDER:
            old24 = old_features["hcsn" if name.startswith("hcsn_") else "ewma"]
            domain = invoke(ledger, guard, "ideal_fixed_head_interval",
                ideal_posterior_simplex_interval, field_bytes[name], old24, info["original_total"])
            row["ideal_domains"][name] = {k:(outward(v) if type(v) is Fraction else v)
                                           for k, v in domain.items()}
            row["scores"][name] = {}
            if name.endswith("_nonnegative_residual"):
                row["primary_association"][name] = {}
            for arm in ARM_ORDER:
                design = np.r_[old24, designs[arm]["consumer_q"]]
                actual = invoke(ledger, guard, "original_C_score", contract.score, fields[name], design)
                error = invoke(ledger, guard, "pointwise_readout_error", observed_readout_error,
                               actual, field_bytes[name], old24, designs[arm]["exact_target"])
                row["scores"][name][arm] = dict(actual_score_hex=actual.hex(),
                    action=1 if actual > 0 else -1, ideal_score=outward(error["ideal_score"]),
                    pointwise_total_error=outward(error["absolute_error"]),
                    uniform_backend_error_bound=False)
                if name.endswith("_nonnegative_residual"):
                    decomposition = invoke(ledger, guard, "primary_association_identity",
                        primary_association_decomposition, field_bytes[name], designs[arm]["exact_target"])
                    row["primary_association"][name][arm] = {
                        k:(outward(v) if type(v) is Fraction else v) for k, v in decomposition.items()}
            if name.endswith("_parent"):
                need(len({row["scores"][name][arm]["actual_score_hex"] for arm in ARM_ORDER}) == 1,
                     "zero-posterior parent negative control must be bit-identical")
        invoke(ledger, guard, "complete_prediction_row_write", write_row, row)
        ledger["rows_completed"] += 1
    expected = dict(node_bin_map=1, core_initial=128, core_step=8320,
        observation_bank_construct=64, observation_bank_observe=4096, observation_bank_terminal=64,
        old_bayes_forecast=4096, old_bayes_observe=4096, old_bayes_latent_score=64,
        expert_gate_forecast=4096, expert_gate_observe=4096, original_joint=64,
        gaussian_pushforward=64, five_designs=64, ideal_fixed_head_interval=384,
        original_C_score=1920, pointwise_readout_error=1920,
        primary_association_identity=640, complete_prediction_row_write=64)
    need(set(ledger["calls"]) == set(expected), "all and only declared interface names")
    for name, count in expected.items():
        need(ledger["calls"][name] == dict(entered=count, completed=count, raised=0),
             "complete interface counts: "+name)
    for name in FIELD_ORDER:
        need(fields[name].tobytes(order="C") == field_bytes[name], "all fields unchanged")
    ledger["successful_control_flow_inferred"] = dict(
        original_features_calls=128, original_old_bayes_hypothesis_updates=49152,
        logical_F64_readout_row_dots=3840, scalar_operations_exhaustively_counted=False)
    ledger["new_gaussian_steps"] = ledger["new_direct_steps"] = ledger["new_rng_calls"] = 0
    ledger["new_samples"] = ledger["new_seed_choices"] = ledger["parameter_updates"] = 0
    ledger["completed"] = True
    return ledger
