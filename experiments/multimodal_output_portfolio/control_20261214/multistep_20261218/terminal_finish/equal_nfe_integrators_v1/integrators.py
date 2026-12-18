"""Two fixed equal-NFE paths using the unchanged upstream sampler and field."""
import time

import torch

from prefix_cursor import PrefixCursor, array_sha


def finite_state(value):
    return (
        isinstance(value, torch.Tensor)
        and value.dtype == torch.float32
        and value.device.type == "cpu"
        and tuple(value.shape) == (8, 1, 768)
        and bool(torch.isfinite(value).all())
    )


class FixedIntegrator:
    """A consumed path owns one 16-call allowance; failed calls are never refunded."""

    def __init__(self, model, space, context, noise, binding, meter,
                 completed, method, steps, nfe_budget=16):
        if (method, steps) not in (("euler", 8), ("heun", 4)):
            raise ValueError("Only the registered Euler8 and Heun4 paths are admitted")
        if type(nfe_budget) is not int or nfe_budget != 16:
            raise ValueError("The complete path requires exactly a 16-NFE allowance")
        if torch.get_default_dtype() != torch.float32:
            raise ValueError("The original float32 clock default is required")
        self.cursor = PrefixCursor(model, space, context, noise, binding, nfe_budget=16)
        scheduler = space["JiTFlowScheduler"](noise_scale=1., denom_eps=.05, pred_type="v")
        self.sampler = space["FlowSampler"](
            scheduler, steps=steps, cfg_scale=4., cfg_rescale_phi=0.,
            denom_eps=.05, method=method, schedule="linear")
        self.grid = self.sampler.make_timestep_grid(0., 1., torch.device("cpu"))
        expected = torch.tensor([j / steps for j in range(steps + 1)], dtype=torch.float32)
        if (self.grid.dtype != torch.float32 or self.grid.device.type != "cpu"
                or tuple(self.grid.shape) != (steps + 1,)
                or array_sha(self.grid) != array_sha(expected)):
            raise ValueError("The registered exact dyadic upstream clock differs")
        self.method, self.steps = method, steps
        self.meter, self.completed = meter, completed
        self._consumed = False
        self.arrays = {}
        self.receipt = {
            "method": method, "steps": steps, "allowance_batch_nfe": 16,
            "grid": self.grid.tolist(), "grid_sha256": array_sha(self.grid),
            "context_sha256": array_sha(self.cursor.context),
            "initial_noise_sha256": array_sha(self.cursor.state),
            "complete": False, "fields": [], "accepted_steps": [],
        }

    def run(self):
        if self._consumed:
            raise RuntimeError("A consumed integrator cannot run again")
        self._consumed = True
        meter, cursor, sampler = self.meter, self.cursor, self.sampler
        base = meter.calls, self.completed(), meter.macs
        started, cpu = time.perf_counter(), time.process_time()
        upstream_velocity = sampler._predict_velocity
        captures = []

        def observed_velocity(z, positions, u, model, y, y_null, z_cond=None):
            if meter.calls - base[0] + 2 > 16:
                raise ValueError("Insufficient remaining physical CFG allowance")
            before = meter.calls, self.completed(), meter.macs
            record = {
                "index": len(self.receipt["fields"]), "u": float(u),
                "input_sha256": array_sha(z), "trace_offset": meter.calls,
                "complete": False,
            }
            self.receipt["fields"].append(record)
            original_state = z.detach().clone()
            tick, local_cpu = time.perf_counter(), time.process_time()
            try:
                velocity = upstream_velocity(
                    z, positions, u, model, y, y_null, z_cond=z_cond)
            finally:
                record.update(
                    entered_batch_nfe=meter.calls - before[0],
                    completed_batch_nfe=self.completed() - before[1],
                    linear_mac=meter.macs - before[2],
                    instrumented_field_wall_seconds=time.perf_counter() - tick,
                    instrumented_field_cpu_seconds=time.process_time() - local_cpu,
                )
            if isinstance(velocity, torch.Tensor):
                self.arrays["field" + str(record["index"]) + "_velocity"] = (
                    velocity.detach().cpu().numpy().copy())
                record["velocity_sha256"] = array_sha(velocity)
            if not finite_state(velocity) or array_sha(z) != record["input_sha256"]:
                raise RuntimeError("Invalid field or mutation of its input state")
            if (record["entered_batch_nfe"], record["completed_batch_nfe"],
                    record["linear_mac"]) != (2, 2, 1097859072):
                raise AssertionError("A field must enter both real CFG branches")
            events = meter.trace[before[0]:meter.calls]
            clock = sampler.scheduler.denoising_state(u.expand(8)).tolist()
            alpha, sigma = sampler.scheduler.alpha_sigma(u.expand(8))
            raw_sha = array_sha(z * (alpha + sigma).reshape(8, 1, 1))
            for event, label, context_sha in zip(
                    events, ("conditional", "unconditional_context_none"),
                    (array_sha(cursor.context), None), strict=True):
                if (event["context"] != label or event["raw_shape"] != [8, 1, 768]
                        or event["raw_sha256"] != raw_sha or event["time"] != clock
                        or event["class_labels"] != [0] * 8
                        or event["context_sha256"] != context_sha):
                    raise AssertionError("Actual field input trace differs")
            captures.append((original_state, velocity.detach().clone()))
            record["complete"] = True
            return velocity

        sampler._predict_velocity = observed_velocity
        try:
            cursor._validate()
            state = cursor.state.detach().clone()
            for j in range(self.steps):
                captures.clear()
                row = {
                    "step": j, "u": float(self.grid[j]),
                    "u_next": float(self.grid[j + 1]),
                    "input_sha256": array_sha(state), "complete": False,
                }
                self.receipt["accepted_steps"].append(row)
                count_before = meter.calls
                tick, local_cpu = time.perf_counter(), time.process_time()
                try:
                    accepted = sampler.step(
                        state, cursor.grid_pos, self.grid[j], self.grid[j + 1],
                        cursor.model, cursor.y, cursor.y_null,
                        z_cond=cursor.context, method=self.method)
                finally:
                    row.update(
                        entered_batch_nfe=meter.calls - count_before,
                        instrumented_step_wall_seconds=time.perf_counter() - tick,
                        instrumented_step_cpu_seconds=time.process_time() - local_cpu,
                    )
                fields = 1 if self.method == "euler" else 2
                if len(captures) != fields or row["entered_batch_nfe"] != 2 * fields:
                    raise AssertionError("Fresh field evaluations required at every stage")
                ac, sc = sampler.scheduler.alpha_sigma(self.grid[j].expand(8))
                an, sn = sampler.scheduler.alpha_sigma(self.grid[j + 1].expand(8))
                dtau = (an / (an + sn) - ac / (ac + sc)).reshape(8, 1, 1)
                trial = state + dtau * captures[0][1]
                expected = trial
                if self.method == "heun":
                    if array_sha(captures[1][0]) != array_sha(trial):
                        raise AssertionError("Heun second slope must use its predictor")
                    expected = state + dtau * (captures[0][1] + captures[1][1]) * .5
                    row["predictor_sha256"] = array_sha(trial)
                    row["embedded_rms_unscaled"] = float(
                        (accepted.double() - trial.double()).square().mean().sqrt())
                if isinstance(accepted, torch.Tensor):
                    self.arrays["step" + str(j) + "_accepted"] = (
                        accepted.detach().cpu().numpy().copy())
                    row["accepted_sha256"] = array_sha(accepted)
                if not finite_state(accepted) or array_sha(accepted) != array_sha(expected):
                    raise AssertionError("Accepted state differs from source float operations")
                row.update(complete=True, accepted_sha256=array_sha(accepted),
                           source_float_operations_byte_equal=True)
                state = accepted
            output = state[:, 0, :].detach().clone()
            cursor._validate()
            if (meter.calls - base[0], self.completed() - base[1],
                    meter.macs - base[2], len(self.receipt["fields"])) != (
                    16, 16, 8782872576, 8):
                raise AssertionError("Complete equal-NFE path accounting differs")
            self.receipt.update(
                complete=True, terminal_sha256=array_sha(output),
                original_context_noise_preserved=True, terminal_model_time=1.,
                endpoint_field_calls=sum(r["entered_batch_nfe"]
                                         for r in self.receipt["fields"] if r["u"] == 1.),
            )
            return output
        finally:
            sampler._predict_velocity = upstream_velocity
            self.receipt.update(
                entered_batch_nfe=meter.calls - base[0],
                completed_batch_nfe=self.completed() - base[1],
                new_linear_mac=meter.macs - base[2],
                instrumented_path_wall_seconds=time.perf_counter() - started,
                instrumented_path_cpu_seconds=time.process_time() - cpu,
            )
