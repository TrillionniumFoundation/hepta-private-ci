"""Use the unchanged pinned fresh-child observer on Q61 boundary prefixes."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_kernel as nk


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(args.hepta_root.resolve()))
    from tools.qualify_hia_selfhost import invoke
    build = json.loads((args.build / "BUILD_RESULT.json").read_text())
    image = args.build / build["image_file"]
    nk.require(build["status"] == "passed" and nk.sha(image.read_bytes()) == build["image_sha256"], "Build mismatch")
    observations = []

    def call(label, raw, capacity=135, wanted=112):
        record, output = invoke(args.output, label, image, raw, capacity=capacity,
                                workspace_size=17, workspace_fill=0x3C)
        nk.require(record.get("status") == "returned" and record.get("abi_status") == 0
                   and record.get("core_u32") == wanted and record.get("source_unchanged") is True
                   and record.get("forbidden_compiler_modules_loaded") == [], "Fresh-child call failed")
        nk.require(all(v == int.from_bytes(bytes([0x3C]) * 8, "little")
                       for v in record["workspace_header"].values()), "Observed workspace words changed")
        if wanted == 112:
            nk.require(output[:112] == nk.expected(raw) and output[112:] == bytes([0xA5]) * (capacity - 112),
                       "Fresh-child native integer reply/suffix mismatch")
        else:
            nk.require(output == bytes([0xA5]) * capacity, "Rejected output changed")
        observations.append(record)
        return output

    def prefix(label, tau, events):
        old, clock, states, values = 0, 0, [], []
        for index, (now, drive) in enumerate(events, 1):
            reply = call(label + "-" + str(index), nk.packet(old, drive, 0, tau,
                         0 if not clock else now - clock, clock != 0))
            old, clock = int.from_bytes(reply[64:80], "little", signed=True), now
            states.append(old)
            values.append(int.from_bytes(reply[80:88], "little", signed=True))
        return {"tau": tau, "events": events, "state_q61": states, "activation_q24": values}

    extreme = prefix("maximum-clock-prefix", nk.MAX_TAU, [(1, -nk.H), (nk.U64, nk.H)])
    plateau = prefix("plateau-baseline", 1000, [(1, 0), (2, 1)])
    candidate = prefix("plateau-candidate", 999, [(1, 0), (2, 1)])
    nk.require(plateau["state_q61"][-1] != candidate["state_q61"][-1]
               and plateau["activation_q24"][-1] == candidate["activation_q24"][-1] == 0,
               "Quantization plateau was not preserved")
    call("whole-value-negative-remainder", nk.packet(-1, 1, 0, 1, 1, True))
    call("whole-value-positive-remainder", nk.packet(1, -1, 0, 1, 1, True))
    call("short-output", nk.packet(0, 1, 0, 1, 1, True), capacity=111, wanted=0xFFFFFFFE)
    call("invalid-before-short", nk.packet(nk.LIMIT + 1, 1, 0, 1, 1, True),
         capacity=0, wanted=0xFFFFFFFF)
    result = {"schema": "hepta.research.temporal-q61.original-observer.v1", "status": "passed",
              "image_sha256": build["image_sha256"], "physical_native_calls": len(observations),
              "observations": observations, "maximum_original_clock_prefix": extreme,
              "quantization_plateau": {"baseline": plateau, "candidate": candidate, "actual_response_q24": 0},
              "real_owner_input_prefixes": 0, "original_owner_charged_ndu": None,
              "original_observer_unmodified": True,
              "code_sha256": {p.name: nk.sha(p.read_bytes()) for p in (Path(__file__), Path(nk.__file__))}}
    (args.output / "ORIGINAL_OBSERVER_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "physical_native_calls": len(observations)}))


if __name__ == "__main__":
    main()
