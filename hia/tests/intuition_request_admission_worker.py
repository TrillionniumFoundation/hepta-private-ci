"""One bounded native entry comparison; the parent admits the full current build."""
import sys
sys.dont_write_bytecode = True

from pathlib import Path
import ctypes
import hashlib
import json

from intuition_request_admission_cases import protocol_cases, request_cases
from intuition_request_admission_dependencies import identity, write_json
from intuition_request_admission_native import compare_reviewed

CALLS = 3266
LIMITS = {
    "wall_seconds": 60, "cpu_seconds": 60, "address_space_bytes": 268_435_456,
    "stack_bytes": 8_388_608, "maximum_file_bytes": 134_217_728,
    "native_calls": CALLS, "child_processes": 0, "automatic_retries": 0,
}


class CountedEntry:
    def __init__(self, entry, symbol, stream):
        self.entry, self.symbol, self.stream = entry, symbol, stream
        labels = [case.label for case in request_cases()]
        self.labels = labels + [case.label for case in protocol_cases()]
        repeated = {"count-valid-1", "count-valid-128", "maximum-canonical-preimage-25391"}
        self.labels.extend(f"{label}-work-{fill}"
                           for label in labels if label in repeated for fill in (0, 255))
        if len(self.labels) != CALLS:
            raise ValueError("fixed native trace inventory differs")
        self.attempted = 0
        self.completed = 0

    @property
    def argtypes(self):
        return self.entry.argtypes

    @argtypes.setter
    def argtypes(self, value):
        self.entry.argtypes = value

    @property
    def restype(self):
        return self.entry.restype

    @restype.setter
    def restype(self, value):
        self.entry.restype = value

    def __call__(self, *arguments):
        if self.attempted >= CALLS:
            raise ValueError("fixed native call budget exhausted")
        index = self.attempted
        self.attempted += 1
        self.stream.write(json.dumps({
            "event": "attempt", "index": index, "label": self.labels[index],
            "symbol": self.symbol, "source_bytes": arguments[1],
            "output_capacity": arguments[3], "workspace_bytes": arguments[5],
            "source_sha256": hashlib.sha256(
                ctypes.string_at(arguments[0], arguments[1])).hexdigest(),
        }, sort_keys=True) + "\n")
        self.stream.flush()
        result = self.entry(*arguments)
        self.completed += 1
        self.stream.write(json.dumps({"event": "returned", "index": index,
                                      "symbol": self.symbol, "result_u64": result},
                                     sort_keys=True) + "\n")
        self.stream.flush()
        return result


def check_inputs(control):
    actual = []
    seen = set()
    for row in control["inputs"]:
        if row["path"] in seen:
            raise ValueError("duplicate native worker input")
        seen.add(row["path"])
        value = identity(row["path"])
        if value != row:
            raise ValueError("native worker input identity differs")
        actual.append(value)
    required = {str(Path(__file__).resolve()), control["library"],
                control["vectors"], control["original_result"]}
    required.update(str(Path(__file__).resolve().parent / name) for name in (
        "intuition_request_admission_native.py", "intuition_request_admission_cases.py",
        "intuition_request_admission_dependencies.py"))
    if not required.issubset(seen):
        raise ValueError("native worker input closure is incomplete")
    return actual


def main():
    if len(sys.argv) != 2:
        raise ValueError("one bound native control is required")
    control_path = Path(sys.argv[1]).resolve(strict=True)
    control_identity = identity(control_path)
    control = json.loads(control_path.read_bytes())
    if (control["schema"] != "codex.hia.intuition-request-native-worker.v1"
            or control["limits"] != LIMITS):
        raise ValueError("native worker control or fixed budget differs")
    names = {"f0": "intuition_request_admission.so",
             "codex_hia_intuition_request_admission":
                 "libcodex_hia_intuition_request_admission.so"}
    if Path(control["library"]).name != names.get(control["symbol"]):
        raise ValueError("native worker entry differs")
    output, transcript = Path(control["report"]), Path(control["transcript"])
    if output.exists() or transcript.exists():
        raise ValueError("fresh native worker outputs are required")
    report = {"passed": False, "attempted": 0, "completed": 0, "verified": 0,
              "symbol": control["symbol"], "control": control_identity,
              "native_calls_from_count_helpers": 0, "child_processes": 0,
              "consumer_tests_run": False, "whole_product_qualified": False}
    failure = None
    try:
        report["inputs_before"] = check_inputs(control)
        original = json.loads(Path(control["original_result"]).read_bytes())
        with transcript.open("x", encoding="ascii") as stream:
            library = ctypes.CDLL(control["library"], mode=ctypes.RTLD_LOCAL)
            probe = CountedEntry(getattr(library, control["symbol"]), control["symbol"], stream)
            try:
                compared = compare_reviewed(probe, Path(control["vectors"]), original)
                if compared["native_calls"] != CALLS:
                    raise ValueError("fixed native comparison count differs")
                report.update(verified=CALLS, comparisons=compared, passed=True)
            finally:
                stream.flush()
                report.update(attempted=probe.attempted, completed=probe.completed)
        if report["attempted"] != CALLS or report["completed"] != CALLS:
            raise ValueError("partial native worker transcript")
        report["inputs_after"] = check_inputs(control)
        if identity(control_path) != control_identity:
            raise ValueError("native worker control changed")
        report["inputs_unchanged"] = report["inputs_before"] == report["inputs_after"]
    except BaseException as error:
        failure = error
        report.update(passed=False, verified=0, error=f"{type(error).__name__}: {error}")
    finally:
        if transcript.exists():
            report["transcript"] = identity(transcript)
        write_json(output, report)
    if failure is not None:
        raise failure
    print(json.dumps({"passed": True, "symbol": report["symbol"],
                      "verified": report["verified"]}, sort_keys=True))


if __name__ == "__main__":
    main()
