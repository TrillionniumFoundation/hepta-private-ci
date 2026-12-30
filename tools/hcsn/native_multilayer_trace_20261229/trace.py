"""New small paired forward capture; independent interval verification is separate."""
import argparse
import copy
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = "research/cell_system_review_20261229/native_bready_integration/"
SCALE = 1 << 24
MODEL_SEED, INPUT_SEED = 2026122901, 2026122902
PINS = {
    "tools/hcsn/native_bready_20261229/driver.py": "d8661a2610a9afcc5286818f046ee4b0aa17416ec9918cca036b3889970a5a9e",
    "tools/hcsn/native_bready_20261229/domain_v2.py": "64c2ecad72985653db0b6405d8fe58fb139f7326cd2b34240d6b32bb79b6cfeb",
    "tools/hcsn/native_bready_20261229/managed_session.py": "f0407f1f5376d2f8232edf3b45ae984efa81455b8de76bc9e071955b001b135a",
    EVIDENCE + "pinned_upstream/model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    EVIDENCE + "pinned_upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    EVIDENCE + "witness/candidate.so": "13d854ab3a678b81c9aea5ea0a611965c7ada1b1e6a65f1a061648cea879073f",
}


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    temporary = path.with_name(path.name + ".partial")
    temporary.write_bytes(raw)
    temporary.replace(path)


def verify_sources(manifest_path, output):
    manifest = json.loads(manifest_path.read_bytes())
    for name, expected in PINS.items():
        if manifest.get(name, {}).get("sha256") != expected:
            raise ValueError("missing dependency binding: " + name)
    if str(Path(__file__).resolve().relative_to(ROOT)) not in manifest:
        raise ValueError("capture source absent from input manifest")
    for name, record in manifest.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid source path")
        raw = (ROOT / relative).read_bytes()
        if len(raw) != record["bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError("source changed: " + name)
        path = output / "sources" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    write_json(output / "SOURCE_MANIFEST.json", manifest)


class TensorStore:
    def __init__(self, output, torch):
        self.output, self.torch, self.index = output, torch, {}

    def store(self, name, raw, shape, dtype, **extra):
        relative = Path("tensor_bytes") / (name + ".bin")
        if relative.is_absolute() or ".." in relative.parts or name in self.index:
            raise ValueError("invalid or duplicate tensor name")
        path = self.output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(raw)
        record = dict(dtype=dtype, shape=list(shape), raw_little_endian_hex=raw.hex(),
                      bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                      raw_file=relative.as_posix(), **extra)
        self.index[name] = record
        write_json(self.output / "TENSOR_INDEX.json", self.index)
        return record

    def tensor(self, name, value):
        if value.dtype != self.torch.float32 or value.device.type != "cpu":
            raise ValueError("CPU float32 tensor required")
        words = value.detach().contiguous().view(self.torch.int32).reshape(-1).tolist()
        raw = b"".join(struct.pack("<i", word) for word in words)
        finite = bool(self.torch.isfinite(value).all())
        record = self.store(name, raw, value.shape, "float32", finite=finite)
        if not finite:
            raise ValueError("nonfinite tensor retained: " + name)
        return record

    def scalar64(self, name, value):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("nonfinite configuration")
        return self.store(name, struct.pack("<d", value), [], "float64",
                          python_hex=value.hex(), finite=True)

    def tree(self, name, value):
        if self.torch.is_tensor(value):
            return self.tensor(name, value)
        if isinstance(value, (tuple, list)):
            return [self.tree(name + "/" + str(i), item) for i, item in enumerate(value)]
        raise TypeError("unexpected cache value: " + name)


class NativeAudit:
    def __init__(self, output):
        self.calls, self.transitions, self.initial_states = [], [], []
        self.context = None
        self.call_log = (output / "NATIVE_CALLS.jsonl").open("x")
        self.transition_log = (output / "TRANSITIONS.jsonl").open("x")

    @staticmethod
    def append(handle, value):
        handle.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        handle.flush()

    def instrument(self, native):
        actual_function = native._function

        def forward(*words):
            record = dict(id=len(self.calls), context=dict(self.context), abi_words=list(words))
            self.calls.append(record)
            self.append(self.call_log, dict(event="call", **record))
            returned = int(actual_function(*words))
            record["returned_word"] = returned
            self.append(self.call_log, dict(event="return", id=record["id"], returned_word=returned))
            return returned

        # Forward the actual ABI call; never substitute a host numerical return.
        native._function = forward

    def close(self):
        self.call_log.close()
        self.transition_log.close()


def block_class(upstream, torch, quantize_coefficients, quantize_state):
    class TracedBlock(upstream.HCSNBlock):
        def __init__(self, config, native, audit, layer, tensors):
            super().__init__(config, device="cpu", dtype=torch.float32)
            self.native, self.audit = native, audit
            self.layer, self.tensors = layer, tensors

        def normalize(self, value):
            prefix = "candidate_prefix/layer_" + str(self.layer)
            self.tensors.tensor(prefix + "/input", value)
            normalized = super().normalize(value)
            self.tensors.tensor(prefix + "/normalized_input", normalized)
            return normalized

        def flow_from_preact(self, drive_pre, time_pre, initial_state=None, scan_mode=None):
            if torch.is_grad_enabled() or scan_mode not in (None, "sequential"):
                raise ValueError("sequential inference required")
            if initial_state is not None or list(drive_pre.shape) != [1, 8, 4]:
                raise ValueError("fresh configured state and frozen shape required")
            q = upstream.affine_coefficients(drive_pre, time_pre,
                                            self.config.dt_min, self.config.dt_max)
            prefix = "candidate_prefix/layer_" + str(self.layer)
            self.tensors.tensor(prefix + "/drive_pre", drive_pre)
            self.tensors.tensor(prefix + "/time_pre", time_pre)
            for name, value in q.items():
                self.tensors.tensor(prefix + "/coefficients/" + name, value)
            b0 = torch.full_like(q["dt"][:, 0], self.config.initial_boundary)
            r0 = torch.full_like(b0, self.config.initial_ready)
            bw = [[quantize_state(float(value)) for value in row] for row in b0]
            rw = [[quantize_state(float(value)) for value in row] for row in r0]
            self.audit.initial_states.append(
                dict(layer=self.layer, b=copy.deepcopy(bw), ready=copy.deepcopy(rw)))
            self.tensors.tensor(prefix + "/configured_initial_b", b0)
            self.tensors.tensor(prefix + "/configured_initial_ready", r0)
            initial_b = torch.tensor([[v / SCALE for v in row] for row in bw], dtype=torch.float32)
            initial_r = torch.tensor([[v / SCALE for v in row] for row in rw], dtype=torch.float32)
            bs, ready = torch.empty_like(q["dt"]), torch.empty_like(q["dt"])
            names = ("db", "g", "rb", "da", "ra")
            for token in range(8):
                for channel in range(4):
                    values = [float(q[name][0, token, channel]) for name in names]
                    words = quantize_coefficients(values)
                    coeff = dict(zip(names, words))
                    previous = dict(b=bw[0][channel], ready=rw[0][channel])
                    numerators = dict(
                        b=coeff["db"] * previous["b"] + coeff["g"] * previous["ready"]
                          + coeff["rb"] * SCALE,
                        ready=coeff["da"] * previous["ready"] + coeff["ra"] * SCALE)
                    first = len(self.audit.calls)
                    row = dict(layer=self.layer, batch=0, token=token, channel=channel,
                               coefficients_q24=coeff, previous=previous, numerators=numerators,
                               call_ids=dict(b=first, ready=first + 1))
                    self.audit.context = dict(layer=self.layer, batch=0, token=token, channel=channel)
                    self.audit.append(self.audit.transition_log, dict(event="before", **row))
                    nb, nr = self.native.pair(previous["b"], previous["ready"], words)
                    if len(self.audit.calls) != first + 2:
                        raise RuntimeError("state pair did not make two native calls")
                    row["next"] = dict(b=nb, ready=nr)
                    self.audit.transitions.append(row)
                    self.audit.append(self.audit.transition_log, dict(event="after", **row))
                    bw[0][channel], rw[0][channel] = nb, nr
                    bs[0, token, channel], ready[0, token, channel] = nb / SCALE, nr / SCALE
            previous_b = torch.cat((initial_b[:, None], bs[:, :-1]), dim=1)
            previous_ready = torch.cat((initial_r[:, None], ready[:, :-1]), dim=1)
            lam = .5 + q["hit"]
            events = q["hit"] * (q["equilibrium"] * q["dt"]
                - (previous_ready - q["equilibrium"]) * torch.expm1(-lam * q["dt"]) / lam)
            return dict(q, b=bs, ready=ready, previous_b=previous_b,
                        previous_ready=previous_ready, boundary=6 * (bs - .375), events=events,
                        final_state=(bs[:, -1], ready[:, -1]))

    return TracedBlock


def encode_result(name, result, tensors):
    blocks = []
    for index, cache in sorted(result["cache"]["blocks"].items()):
        encoded = {key: tensors.tree(name + "/layer_" + str(index) + "/" + key, value)
                   for key, value in sorted(cache.items())}
        blocks.append(dict(index=index, cache=encoded))
    return dict(
        embedding=tensors.tensor(name + "/embedding", result["cache"]["embedding"]),
        blocks=blocks, hidden=tensors.tensor(name + "/hidden", result["hidden"]),
        heads={key: tensors.tensor(name + "/heads/" + key, value)
               for key, value in result["heads"].items()},
        final_state=[dict(b=tensors.tensor(name + "/state_" + str(i) + "/b", b),
                          ready=tensors.tensor(name + "/state_" + str(i) + "/ready", ready))
                     for i, (b, ready) in enumerate(result["state"])])


def execute(args):
    import torch
    from research.cell_system_review_20261229.native_bready_integration.pinned_upstream import model as upstream
    from research.cell_system_review_20261229.native_bready_integration.pinned_upstream.config import HCSNConfig
    from tools.hcsn.native_bready_20261229.domain_v2 import quantize_coefficients
    from tools.hcsn.native_bready_20261229.driver import quantize_state, NATIVE_SHA256
    from tools.hcsn.native_bready_20261229.managed_session import ManagedNativeWitness, API_VERSION

    start = time.perf_counter_ns()
    torch.set_default_dtype(torch.float32)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    write_json(args.output / "ENVIRONMENT.json",
               dict(python=sys.version, platform=platform.platform(), torch=str(torch.__version__),
                    torch_git_version=torch.version.git_version, device="cpu", dtype="float32",
                    threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
                    deterministic_algorithms=torch.are_deterministic_algorithms_enabled()))
    (args.output / "torch_build_config.txt").write_text(torch.__config__.show())
    config = HCSNConfig(width=4, layers=2, input_dim=4,
                       heads={"audit_logits": dict(kind="ce", dim=3),
                              "audit_regression": dict(kind="mse", dim=1)},
                       dt_min=.05, dt_max=1., rms_eps=1e-6,
                       initial_boundary=.5, initial_ready=.5, scan_mode="sequential")
    tensors = TensorStore(args.output, torch)
    model_record = dict(config=asdict(config), config_float64={}, constants_float64={},
                        model_seed=MODEL_SEED, input_seed=INPUT_SEED,
                        source_sha256=dict(model_py=PINS[EVIDENCE + "pinned_upstream/model.py"],
                                           config_py=PINS[EVIDENCE + "pinned_upstream/config.py"]))
    for key in ("dt_min", "dt_max", "rms_eps", "initial_boundary",
                "initial_ready", "effective_residual_scale"):
        model_record["config_float64"][key] = tensors.scalar64("config/" + key, getattr(config, key))
    for key in ("CALL_A", "CALL_U", "CALL_W", "CHANNEL_BIAS", "BOUNDARY_RATE"):
        model_record["constants_float64"][key] = tensors.scalar64("constants/" + key, getattr(upstream, key))
    torch.manual_seed(MODEL_SEED)
    reference = upstream.HCSNStem(config, device="cpu", dtype=torch.float32).eval()
    candidate = copy.deepcopy(reference)
    before = {name: value.detach().clone() for name, value in reference.state_dict().items()}
    model_record["state_dict"] = {name: tensors.tensor("weights/" + name, value)
                                  for name, value in before.items()}
    model_record["parameter_count"] = sum(value.numel() for value in before.values())
    if model_record["parameter_count"] != 200 or len(before) != 22:
        raise RuntimeError("unexpected architecture allocation")
    write_json(args.output / "WEIGHTS.json", model_record)
    generator = torch.Generator(device="cpu").manual_seed(INPUT_SEED)
    inputs = 2 * torch.rand((1, 8, 4), generator=generator, dtype=torch.float32) - 1
    input_record = tensors.tensor("input", inputs)
    audit = NativeAudit(args.output)
    try:
        with ManagedNativeWitness(args.image) as native:
            audit.instrument(native)
            Block = block_class(upstream, torch, quantize_coefficients, quantize_state)
            for index, block in enumerate(reference.blocks):
                replacement = Block(config, native, audit, index, tensors)
                replacement.load_state_dict(block.state_dict(), strict=True)
                candidate.blocks[index] = replacement
            candidate.eval()
            for name, value in candidate.state_dict().items():
                if not torch.equal(value.view(torch.int32), before[name].view(torch.int32)):
                    raise RuntimeError("paired weights differ")
            with torch.inference_mode():
                baseline = reference(inputs, return_edit_cache=True, scan_mode="sequential")
                reference_path = encode_result("reference", baseline, tensors)
                changed = candidate(inputs, return_edit_cache=True, scan_mode="sequential")
                candidate_path = encode_result("candidate", changed, tensors)
            for model in (reference, candidate):
                for name, value in model.state_dict().items():
                    if not torch.equal(value.view(torch.int32), before[name].view(torch.int32)):
                        raise RuntimeError("forward modified a weight")
            if native.native_calls != 128 or len(audit.calls) != 128 or len(audit.transitions) != 64:
                raise RuntimeError("native trace incomplete")
            if any("returned_word" not in item for item in audit.calls):
                raise RuntimeError("missing native return")
            calls = native.native_calls
        trace = dict(schema="hepta.hcsn.numerical-contract.trace.v1", model=model_record,
                     input=input_record, reference=reference_path, candidate=candidate_path,
                     native=dict(scale=SCALE, elf_sha256=NATIVE_SHA256, managed_api=API_VERSION,
                                 initial_states=audit.initial_states,
                                 transitions=audit.transitions, calls=audit.calls))
        write_json(args.output / "TRACE.json", trace)
        differences = {name: float((baseline["heads"][name] - changed["heads"][name]).abs().max())
                       for name in baseline["heads"]}
        report = dict(schema="hepta.hcsn.native-multilayer-capture-result.v1",
                      status="captured_pending_independent_interval_verification",
                      native_calls=calls, transitions=64, state_dict_tensors=22, parameters=200,
                      weights_identical_and_unchanged=True, native_session_closed=native.closed,
                      observed_float32_head_max_abs_difference=differences,
                      observed_argmax_changes=int((baseline["heads"]["audit_logits"].argmax(-1)
                          != changed["heads"]["audit_logits"].argmax(-1)).sum()),
                      capture_wall_ns=str(time.perf_counter_ns() - start),
                      whole_network_contract_certified=False, training_performed=False,
                      new_hia_proof=False, production_adoption=False,
                      input_manifest_sha256=hashlib.sha256(args.input_manifest.read_bytes()).hexdigest())
        write_json(args.output / "RESULT.json", report)
        print(json.dumps(report, sort_keys=True))
    finally:
        audit.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--input-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        verify_sources(args.input_manifest, args.output)
        if args.image.resolve() != (ROOT / (EVIDENCE + "witness/candidate.so")).resolve():
            raise ValueError("frozen image path required")
        execute(args)
    except BaseException as error:
        write_json(args.output / "ERROR.json",
                   dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc(),
                        status="capture_failed", full_trace_claimed=False))
        raise


if __name__ == "__main__":
    main()
