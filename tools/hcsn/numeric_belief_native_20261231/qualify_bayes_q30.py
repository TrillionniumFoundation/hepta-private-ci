"""Independent finite recovery qualification. The lost 438-call result is not inherited."""
import argparse
import json
from pathlib import Path
import random
import struct
import time

if __package__:
    from .native_bayes_q30 import NativeBayesQ30, Q30, encode_config, encode_state, decode_state, integer_reference, identity
else:
    from native_bayes_q30 import NativeBayesQ30, Q30, encode_config, encode_state, decode_state, integer_reference, identity


def save(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2)+"\n")


def run(args):
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    save(out/"PROTOCOL.json", {"schema": "hepta.native-recovery-kernel-protocol.v2",
        "dimensions": [1, 2, 12, 64], "steps_per_dimension": 6,
        "boundary_dimensions": [1, 64], "boundary_p": [1, 65535], "boundary_h": [0, 32768],
        "invalid_cases": 18, "expected_owned_calls": 60,
        "source": identity(Path(__file__).with_name("bayes_q30.hepta").read_bytes()),
        "prior_438_qualification_inherited": False, "training_calls": 0})
    started = time.perf_counter()
    checks = []
    with NativeBayesQ30(args.hepta_root, out/"native") as native:
        def check(label, config, state, observed, expected_status=None):
            refcode, reference = integer_reference(config, state, observed)
            code, actual, receipt = native.step(config, state, observed)
            if (code, actual) != (refcode, reference):
                raise AssertionError("native/reference mismatch: "+label)
            if expected_status is not None and code != expected_status:
                raise AssertionError("status mismatch: "+label)
            if code and actual != state:
                raise AssertionError("rejection changed state")
            if not code:
                decoded = decode_state(actual)
                deficit = Q30-sum(decoded["a"])-sum(decoded["b"])
                if not 0 <= deficit <= 2*decoded["k"]-1:
                    raise AssertionError("normalization mass deficit bound")
            checks.append({"label": label, "status": code, "before": identity(state), "after": identity(actual)})
            return actual

        cfg = encode_config([49152], [32768])
        state = encode_state([3*Q30//4], [Q30//4])
        first = check("first-observation-no-transition", cfg, state, 1, 0)
        second = check("later-transition", cfg, first, 1, 0)
        if decode_state(first)["a"] == decode_state(second)["a"]:
            raise AssertionError("test did not distinguish first and later transition")
        for k in (1, 2, 12, 64):
            rng = random.Random(617+k)
            cfg = encode_config([rng.randrange(1, 65536) for _ in range(k)],
                                [rng.randrange(32769) for _ in range(k)])
            raw = [rng.randrange(1, 10001) for _ in range(2*k)]
            values = [x*Q30//sum(raw) for x in raw]
            state = encode_state(values[::2], values[1::2])
            for step in range(6):
                state = check(f"dimension-{k}-step-{step}", cfg, state, rng.randrange(2), 0)
        for k in (1, 64):
            for p in (1, 65535):
                for h in (0, 32768):
                    cfg = encode_config([p]*k, [h]*k)
                    state = encode_state([Q30//(2*k)]*k, [Q30//(2*k)]*k)
                    for obs in (0, 1):
                        state = check(f"boundary-{k}-{p}-{h}-{obs}", cfg, state, obs, 0)

        cfg = encode_config([40000]*12, [1024]*12)
        state = encode_state([Q30//24]*12, [Q30//24]*12)
        def replace(raw, offset, value):
            return raw[:offset]+struct.pack("<I", value)+raw[offset+4:]
        invalid = [
            ("short-config", b"", state, 1, 10),
            ("short-state", cfg, b"short", 1, 10),
            ("config-magic", b"FAIL"+cfg[4:], state, 1, 10),
            ("state-magic", cfg, b"FAIL"+state[4:], 1, 10),
            ("k-zero", encode_config([], []), encode_state([], []), 1, 10),
            ("k-65", encode_config([40000]*65, [1024]*65), encode_state([1]*65, [1]*65), 1, 10),
            ("k-mismatch", cfg, replace(state, 4, 11), 1, 10),
            ("config-extent", cfg+b"x", state, 1, 10),
            ("state-extent", cfg, state+b"x", 1, 10),
            ("observation", cfg, state, 2, 10),
            ("cursor-overflow", cfg, replace(state, 8, 0xffffffff), 1, 13),
            ("p-zero", replace(cfg, 8, 0), state, 1, 11),
            ("p-max", replace(cfg, 8, 65536), state, 1, 11),
            ("h-too-large", replace(cfg, 12, 32769), state, 1, 11),
            ("component-too-large", cfg, replace(state, 12, Q30+1), 1, 11),
            ("global-mass", cfg, encode_state([Q30]*12, [0]*12), 1, 11),
            ("zero-likelihood-mass", cfg, encode_state([0]*12, [0]*12), 1, 12),
            ("late-invalid-p", replace(cfg, 8+8*11, 0), state, 1, 11)]
        for label, c, s, o, status in invalid:
            check(label, c, s, o, status)
        if len(native.calls) != 60:
            raise AssertionError("qualification call count changed")
        result = {"schema": "hepta.native-recovery-kernel-result.v2", "status": "passed",
            "owned_native_calls": len(native.calls), "integer_reference_mismatches": 0,
            "rejections": len(invalid), "rejections_preserve_entire_state": True,
            "elapsed_seconds": time.perf_counter()-started, "build": native.receipt,
            "checks": checks, "prior_438_qualification_inherited": False, "training_calls": 0}
        save(out/"NATIVE_CALLS.json", native.calls)
    save(out/"RESULT.json", result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("checks", "build")}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", required=True)
    parser.add_argument("--output", required=True)
    run(parser.parse_args())
