"""Use the unchanged pinned fresh-child observer on the version-5 finite response."""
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
    def call(label, raw, capacity=215, wanted=192):
        record, output = invoke(args.output, label, image, raw, capacity=capacity,
                                workspace_size=17, workspace_fill=0x3C)
        nk.require(record.get("status") == "returned" and record.get("abi_status") == 0
                   and record.get("core_u32") == wanted and record.get("source_unchanged") is True
                   and record.get("forbidden_compiler_modules_loaded") == [], "Fresh-child call failed")
        nk.require(all(value == int.from_bytes(bytes([0x3C]) * 8, "little")
                       for value in record["workspace_header"].values()), "Workspace changed")
        if wanted == 192:
            nk.require(output[:192] == nk.expected(raw) and output[192:] == bytes([0xA5]) * (capacity - 192),
                       "Fresh-child native reply or suffix mismatch")
        else:
            nk.require(output == bytes([0xA5]) * capacity, "Rejected output changed")
        observations.append(record)
        return output
    def prefix(label, tau, candidate, events):
        old, response, clock, states = 0, 0, 0, []
        for index, (now, drive) in enumerate(events, 1):
            reply = call(label + "-" + str(index), nk.packet(old, response, drive, 0, tau, candidate,
                         0 if not clock else now - clock, clock != 0))
            old = int.from_bytes(reply[88:104], "little", signed=True)
            response = int.from_bytes(reply[104:120], "little", signed=True)
            clock = now
            states.append({"trace_q61": str(old), "response_q61": str(response)})
        return {"tau": tau, "candidate": candidate, "events": events, "states": states}
    extreme = prefix("maximum-clock-prefix", nk.MAX_TAU, 1, [(1, -nk.H), (nk.U64, nk.H)])
    first = prefix("plateau-tau-one", 1, nk.MAX_TAU, [(1, 0), (2, 1)])
    second = prefix("plateau-tau-two", 2, 1, [(1, 0), (2, 1)])
    call("whole-value-negative-remainder", nk.packet(-1, 0, 1, 0, 1, nk.MAX_TAU, 1, True))
    call("whole-value-positive-remainder", nk.packet(1, 0, -1, 0, nk.MAX_TAU, 1, 1, True))
    call("short-output", nk.packet(0, 0, 1, 0, 1, 1, 1, True), capacity=191, wanted=0xFFFFFFFE)
    call("joint-invalid-before-short", nk.packet(nk.LIMIT, 1, 0, 0, 1, 1, 1, True), capacity=0, wanted=0xFFFFFFFF)
    result = {"schema": "hepta.research.temporal-secant-q61.original-observer.v1", "status": "passed",
              "image_sha256": build["image_sha256"], "physical_native_calls": len(observations),
              "observations": observations, "maximum_original_clock_prefix": extreme,
              "plateau_prefixes": [first, second], "real_owner_input_prefixes": 0,
              "original_owner_charged_ndu": None, "original_observer_unmodified": True,
              "code_sha256": {p.name: nk.sha(p.read_bytes()) for p in (Path(__file__), Path(nk.__file__))}}
    (args.output / "ORIGINAL_OBSERVER_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "physical_native_calls": len(observations)}))

if __name__ == "__main__":
    main()
