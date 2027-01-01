"""SOURCE_ONLY: fresh live execution; never calls the counterfactual table prepare.

An external owner supplies one uniform uint32 word per continue tick and retains
its origin. This module maps that word through the saved discrete joint law.
It does not draw randomness, load checkpoints, solve H, optimize, or claim that
an offline enumeration ran only the selected live actions.
"""
from fractions import Fraction
import torch
from context_stream import ContextStream
from composite_refinement import CompositePrefixTable, CompositeState, FixedMask, KINDS, MACS
from composite_costs import CostContract, GATE_DENSE_MACS
from composite_training import joint_probabilities
from training_models import terminal
from terminal_output_blend import BlendTariff, TerminalOutputBlend

SAMPLER_DENOMINATOR = 1 << 32


def discrete_law(probabilities):
    values = tuple(Fraction.from_float(float(v)) for v in probabilities.detach())
    if not 1 <= len(values) <= 4 or any(v <= 0 for v in values):
        raise ValueError("positive finite same-state gate weights")
    total = sum(values)
    nominal = tuple(v / total for v in values)
    scaled = tuple(SAMPLER_DENOMINATOR * v for v in nominal)
    counts = [v.numerator // v.denominator for v in scaled]
    remainder = SAMPLER_DENOMINATOR - sum(counts)
    order = sorted(range(len(counts)), key=lambda i: (-(scaled[i] - counts[i]), i))
    for i in order[:remainder]:
        counts[i] += 1
    return nominal, tuple(counts)


class LiveCompositeEpisode:
    def __init__(self, loaded, predictors, split, ordinal, fence, mean_image,
                 checkpoint_binding, costs, blend_tariff=None):
        if type(costs) is not CostContract:
            raise ValueError("explicit deployment cost contract")
        # Admission only: no model call or offline prepare occurs here.
        self.admitted = CompositePrefixTable(
            loaded, predictors, split, ordinal, fence, mean_image, checkpoint_binding
        )
        self.metadata = self.admitted.metadata
        self.costs, self.fence = costs, fence
        if (blend_tariff is not None and (type(blend_tariff) is not BlendTariff
                or costs.extra_setup_fee != blend_tariff.prepaid_setup_fee)):
            raise ValueError("one shared whole base/selector/replanning setup invoice")
        self.terminal_blend = (None if blend_tariff is None else TerminalOutputBlend(
            self.metadata["generation"], blend_tariff))
        self.state = CompositeState(0, 0, 2, 2)
        self.streams, self.current_outputs = {}, {}
        self.journal = {
            "status": "CREATED", "stream_events": {}, "ticks": [],
            "offline_table_executed": False, "primary_error": None,
            "terminal_blend": None if self.terminal_blend is None else self.terminal_blend.journal,
            "terminal_blend_commit_effect": False,
            "terminal_evaluation_started": False,
            "terminal_evaluation_completed": False,
        }

    def _check(self):
        if self.journal["status"] != "ACTIVE":
            raise ValueError("one active nonfailed live episode")
        self.fence.check()
        mean = self.admitted.baselines["image"]
        if (id(mean), mean._version) != self.admitted._mean_version:
            raise ValueError("frozen image baseline changed")
        if self.terminal_blend is not None:
            self.terminal_blend.check_current(self.current_outputs)

    def _fail(self, error):
        self.journal["status"] = "FAILED"
        if self.journal["primary_error"] is None:
            self.journal["primary_error"] = {
                "type": type(error).__name__, "message": str(error)
            }
        if self.terminal_blend is not None:
            self.terminal_blend.abort(error)

    def start(self):
        if self.journal["status"] != "CREATED":
            raise ValueError("a fresh live episode starts once")
        self.journal["status"] = "STARTED"
        try:
            self.fence.check(content=True)
            for kind in KINDS:
                predictor = self.admitted.predictors[kind]
                stream = ContextStream(
                    predictor.model, predictor.head, kind, self.metadata["generation"]
                )
                self.streams[kind] = stream
                self.journal["stream_events"][kind] = stream.events
                stream.encode_once(self.admitted.inputs[kind], self.admitted.lengths[kind])
                self.current_outputs[kind] = self.admitted.baselines[kind]
            if self.terminal_blend is not None:
                self.terminal_blend.observe_start(self.current_outputs)
            self.journal["setup"] = {
                "fresh_live_encode_macs": sum(MACS[k]["encode"] for k in KINDS),
                "fresh_live_encode_fee": sum(MACS[k]["encode"] for k in KINDS)
                                        * self.costs.dense_mac_price,
                "offline_planning_in_this_live_episode": False,
                "external_setup_fee_requires_separate_invoice": self.costs.extra_setup_fee,
                "complete_physical_cost_established": False,
            }
            self.journal["status"] = "ACTIVE"
            return self.outputs()
        except BaseException as error:
            self._fail(error)
            raise

    def outputs(self):
        self._check()
        return tuple(self.current_outputs[k] for k in KINDS)

    def gate_features(self, state):
        self._check()
        if state != self.state:
            raise ValueError("gate reads the actual current live state")
        pieces = [self.streams[k].context for k in KINDS]
        for kind in KINDS:
            pieces.extend(v for pair in self.streams[kind].states for v in pair)
        tail = pieces[0].new_tensor([[
            state.image_steps / 2, state.speech_steps / 2,
            state.budget / 2, state.ticks_left / 2,
        ]])
        result = torch.cat([*pieces, tail], dim=1)
        if result.shape != (1, 324) or not bool(torch.isfinite(result).all()):
            raise ArithmeticError("actual full encoder and fast-state feature")
        return result

    def tick(self, gate, allocation, uniform_word):
        self._check()
        if self.state.forced_stop:
            raise ValueError("forced STOP; no gate or extra model call")
        if type(uniform_word) is not int or not 0 <= uniform_word < SAMPLER_DENOMINATOR:
            raise ValueError("caller-supplied uniform uint32 word")
        row = {
            "index": len(self.journal["ticks"]), "status": "STARTED",
            "state_before": self.state, "uniform_word": uniform_word,
            "gate_started": False, "gate_completed": False,
            "selected_modalities_completed": [], "failed_partial_work_unknown": False,
        }
        self.journal["ticks"].append(row)
        versions = tuple((id(p), p._version) for p in gate.parameters())
        try:
            row["gate_started"] = True
            masks, probabilities = joint_probabilities(self, gate, self.state, allocation)
            row["gate_completed"] = True
            nominal, counts = discrete_law(probabilities)
            cumulative = 0
            selected = None
            for index, count in enumerate(counts):
                cumulative += count
                if uniform_word < cumulative:
                    selected = index
                    break
            if selected is None or sum(counts) != SAMPLER_DENOMINATOR:
                raise ArithmeticError("complete normalized sampler partition")
            mask = masks[selected]
            next_state = self.state.child(*mask)
            row.update(
                mask=mask, normalized_binary64_law=nominal, sampler_counts=counts,
                sampler_denominator=SAMPLER_DENOMINATOR,
                sampler_tv=sum(abs(p - Fraction(n, SAMPLER_DENOMINATOR))
                               for p, n in zip(nominal, counts)) / 2,
                same_event_fee=self.costs.mask_cost(mask),
                tick_rate=Fraction(-1, 64),
                gate_dense_macs=GATE_DENSE_MACS,
            )
            # Only selected modalities execute; the other retained output stays.
            for kind, enabled in zip(KINDS, mask):
                if enabled:
                    self.streams[kind].advance_one()
                    decoded = self.streams[kind].decode()
                    self.current_outputs[kind] = decoded["reconstruction"]
                    row["selected_modalities_completed"].append(kind)
            self.fence.check(content=True)
            if tuple((id(p), p._version) for p in gate.parameters()) != versions:
                raise ValueError("gate changed during the joint draw")
            self.state = next_state
            row.update(status="SUCCEEDED", state_after=self.state)
            if self.terminal_blend is not None:
                self.terminal_blend.capture_successful_tick(
                    row, self.current_outputs, self.streams)
            return self.outputs()
        except BaseException as error:
            row.update(
                status="FAILED", failed_partial_work_unknown=True,
                error_type=type(error).__name__, error=str(error),
            )
            self._fail(error)
            raise

    def tick_fixed(self, action):
        """A genuine deterministic baseline: no gate, latent draw, or CDF."""
        self._check()
        if type(action) is not FixedMask or self.state.forced_stop:
            raise ValueError("a deterministic mask at an active state")
        next_state = self.state.child(*action.mask)
        row = {
            "index": len(self.journal["ticks"]), "status": "STARTED",
            "state_before": self.state, "mask": action.mask,
            "gate_started": False, "gate_completed": False,
            "deterministic_baseline": True, "gate_dense_macs": 0,
            "same_event_fee": self.costs.mask_cost(action.mask, False),
            "tick_rate": Fraction(-1, 64), "selected_modalities_completed": [],
            "failed_partial_work_unknown": False,
        }
        self.journal["ticks"].append(row)
        try:
            for kind, enabled in zip(KINDS, action.mask):
                if enabled:
                    self.streams[kind].advance_one()
                    decoded = self.streams[kind].decode()
                    self.current_outputs[kind] = decoded["reconstruction"]
                    row["selected_modalities_completed"].append(kind)
            self.fence.check(content=True)
            self.state = next_state
            row.update(status="SUCCEEDED", state_after=self.state)
            if self.terminal_blend is not None:
                self.terminal_blend.capture_successful_tick(
                    row, self.current_outputs, self.streams)
            return self.outputs()
        except BaseException as error:
            row.update(status="FAILED", failed_partial_work_unknown=True,
                       error_type=type(error).__name__, error=str(error))
            self._fail(error)
            raise

    def blend_terminal(self, kind, weight_numerator):
        """No target scoring; integrity fences may hash frozen target bytes."""
        try:
            self._check()
            if self.terminal_blend is None:
                raise ValueError("terminal blend was not admitted at episode creation")
            self.journal["status"] = "TERMINAL_SEALED"
            prepared = self.terminal_blend.prepare(
                kind, weight_numerator, self.current_outputs)
            self.fence.check(content=True)
            self.terminal_blend.check_prepared(prepared)
            # One joint output-pair replacement; no hidden state is rewritten.
            self.current_outputs = prepared
            self.journal["terminal_blend_commit_effect"] = True
            self.terminal_blend.note_commit()
            self.journal["status"] = "BLENDED_TERMINAL"
            return tuple(self.current_outputs[k] for k in KINDS)
        except BaseException as error:
            self._fail(error)
            raise

    def stop(self):
        """One research evaluation; deployment may use blend_terminal outputs."""
        try:
            if self.journal.get("terminal_evaluation_started", False):
                raise ValueError("terminal target evaluation is not replayable")
            if self.journal["status"] == "BLENDED_TERMINAL":
                if self.terminal_blend is None:
                    raise ValueError("missing committed terminal port")
                self.fence.check(content=True)
                mean = self.admitted.baselines["image"]
                if (id(mean), mean._version) != self.admitted._mean_version:
                    raise ValueError("frozen image baseline changed")
                self.terminal_blend.check_committed(self.current_outputs)
            else:
                self._check()
            self.journal.update(
                status="STOP_EVALUATING", terminal_evaluation_started=True,
                terminal_evaluation_attempts=[], terminal_target_calls_completed=0)
            values = []
            for kind in KINDS:
                row = {"kind": kind, "status": "STARTED"}
                self.journal["terminal_evaluation_attempts"].append(row)
                terminal_value, mse = terminal(
                    kind, self.current_outputs[kind], self.admitted.targets[kind],
                    self.admitted.lengths[kind])
                values.append(terminal_value[0])
                self.journal["terminal_target_calls_completed"] += 1
                row.update(status="SUCCEEDED", value=terminal_value[0], mse=mse[0])
            quality = (values[0] + values[1]) / 2
            extra_fee = (Fraction(0) if self.terminal_blend is None
                         else self.terminal_blend.completed_fee())
            fee_word = float(extra_fee)
            value = quality if extra_fee == 0 else quality - fee_word
            if not bool(torch.isfinite(value)):
                raise ArithmeticError("finite terminal value after declared port fee")
            output = tuple(self.current_outputs[k] for k in KINDS)
            self.fence.check(content=True)
            if self.terminal_blend is not None:
                if self.journal["terminal_blend_commit_effect"]:
                    self.terminal_blend.check_committed(self.current_outputs)
                else:
                    self.terminal_blend.check_current(self.current_outputs)
                self.terminal_blend.journal.update(
                    status="EVALUATED", declared_port_fee=extra_fee,
                    post_commit_evaluator_target_calls=len(values), evaluation_completed=True)
            self.journal.update(
                status="STOPPED", terminal_state=self.state,
                both_outputs_retained=True, terminal_quality_before_port_fee=quality,
                terminal_port_fee=extra_fee, terminal_port_fee_binary64_hex=fee_word.hex(),
                terminal_value=value, terminal_evaluation_completed=True,
                terminal_value_is_strict_interval=False,
                complete_net_payoff_box_and_H_inverse_domain_verified=False)
            return output, value
        except BaseException as error:
            self._fail(error)
            raise
