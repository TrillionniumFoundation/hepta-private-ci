"""SOURCE_ONLY fixed g002 scalar followup: 3 H inverses, no new isqrt/model.

Run only after independent approval, under the existing bounded scalar owner:
python -I -S -B QUALIFY_G002_STRICT_NODE.py METADATA EVENTS RISK
Full JSON result goes to stdout; this is not a provider/owner wrapper.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
DEPENDENCIES = {
    "dyadic_interval.py": (4622, "bd8c4364d8d93e30180b8a9a65cc5d9f9daf4efc3d191b250851b10cbdffb706"),
    "strict_h.py": (11467, "ccedf731f9b60505d5938231c158d269dd93218197cc7a09096c875ae5a98add"),
    "prepare_g002_node.py": (17661, "04cf9e1ca53b4b818e46de98be136f23917cc8838f2121c9390f4e89ac83a785"),
}
OUTPUT_LIMIT = 4 << 20


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    first_error = None
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError("bounded regular single-link input")
        pieces, remaining = [], before.st_size
        while remaining:
            piece = os.read(fd, min(remaining, 1 << 20))
            if not piece:
                raise OSError("short fixed input read")
            pieces.append(piece)
            remaining -= len(piece)
        if os.read(fd, 1):
            raise OSError("fixed input grew")
        after = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if fields(before) != fields(after):
            raise OSError("fixed input changed during read")
        return b"".join(pieces)
    except BaseException as exc:
        first_error = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as close_error:
            if first_error is None:
                raise
            try:
                sys.stderr.write(json.dumps({"input_close_error_after_primary":
                    {"type": type(close_error).__name__, "message": str(close_error)[:512]}}) + "\n")
                sys.stderr.flush()
            except BaseException:
                pass


def source_snapshot():
    result = {}
    for name, expected in DEPENDENCIES.items():
        raw = read_regular(ROOT / name, 65536)
        actual = pin(raw)
        if actual != expected:
            raise ValueError("fixed dependency identity: " + name)
        result[name] = list(actual)
    own = read_regular(Path(__file__), 65536)
    result[Path(__file__).name] = list(pin(own))
    return result


def encode(value):
    def exact(item):
        if type(item) is Fraction:
            return [str(item.numerator), str(item.denominator)]
        raise TypeError("unsupported output type")
    return (json.dumps(value, default=exact, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def run(argv):
    report = {
        "schema": "hepta.g002.strict-original-H-saved-node.v1",
        "status": "STARTED", "passed": False, "source_before": None, "source_after": None,
        "inverse_attempts": [], "inverse_started": 0, "inverse_completed": 0,
        "new_isqrt_calls": 0, "new_model_forward_backward_updates": 0,
        "new_provider_calls": 0, "new_risk_solver_calls": 0,
        "primary_error": None, "integrity_error": None,
    }
    raw_inputs = []
    try:
        if len(argv) != 3:
            raise ValueError("exact METADATA EVENTS RISK arguments required")
        report["source_before"] = source_snapshot()
        sys.path.insert(0, str(ROOT))
        from prepare_g002_node import prepare_g002_node, META_PIN, EVENT_PIN, RISK_PIN
        from strict_h import inverse_interval, SOURCE_TARGET
        expected = (META_PIN, EVENT_PIN, RISK_PIN)
        for path, identity in zip(argv, expected):
            raw = read_regular(path, identity[0])
            if pin(raw) != identity:
                raise ValueError("fixed scientific input SHA/size")
            raw_inputs.append(raw)
        prepared = prepare_g002_node(*raw_inputs)
        report["prepared"] = prepared
        for spec in prepared["frozen_followup_inverse_inputs"]:
            rhs = Fraction(*map(int, spec["rhs"]))
            row = {"role": spec["role"], "rhs": rhs, "status": "STARTED", "journal": {}}
            report["inverse_attempts"].append(row)
            report["inverse_started"] += 1
            result = inverse_interval(rhs, rhs, SOURCE_TARGET, spec["output_bits"], row["journal"])
            row.update(status="ENCLOSED", result=result)
            report["inverse_completed"] += 1
        if report["inverse_started"] != 3 or report["inverse_completed"] != 3:
            raise ArithmeticError("three fixed point inverse calls")
        calls = [row["result"] for row in report["inverse_attempts"]]
        machine = tuple(calls[0]["bracket"])
        lifted = (calls[1]["bracket"][0], calls[2]["bracket"][1])
        if lifted[0] > lifted[1]:
            raise ArithmeticError("ordered exact-law inverse band")
        from prepare_g002_node import lift_word
        old_machine = lift_word(prepared["old_machine_value_word"])

        def distance_band(interval):
            lower, upper = interval
            return (max(Fraction(0), lower - old_machine, old_machine - upper),
                    max(abs(old_machine - lower), abs(old_machine - upper)))

        report.update(
            machine_summary_rhs_real_inverse=machine,
            exact_saved_word_law_real_inverse=lifted,
            old_machine_value=old_machine,
            old_machine_value_distance_to_summary_rhs_real_inverse=distance_band(machine),
            old_machine_value_distance_to_word_law_real_inverse=distance_band(lifted),
            old_machine_value_is_in_summary_rhs_interval=machine[0] <= old_machine <= machine[1],
            old_machine_value_is_in_word_law_interval=lifted[0] <= old_machine <= lifted[1],
            machine_internal_rhs_directly_observed=False,
            unrounded_waveform_MSE_error_qualified=False,
            simultaneous_multimodal_joint_law=False,
            whole_DAG_evaluated=False,
            scope="three exact real H inverses of already-saved one-node data",
        )
        report["status"], report["passed"] = "ENCLOSED_FIXED_NODE", True
    except BaseException as error:
        report["status"] = "FAILED"
        report["primary_error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
    finally:
        try:
            report["source_after"] = source_snapshot()
            if report["source_before"] is not None and report["source_after"] != report["source_before"]:
                raise OSError("full source changed")
            if raw_inputs:
                report["input_after"] = []
                for path, retained in zip(argv, raw_inputs):
                    after = read_regular(path, len(retained))
                    if after != retained:
                        raise OSError("full scientific input changed")
                    report["input_after"].append(list(pin(after)))
        except BaseException as error:
            report["status"], report["passed"] = "FAILED", False
            report["integrity_error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
    if report["status"] != "ENCLOSED_FIXED_NODE":
        report["passed"] = False
    return report


def main(argv):
    report = run(argv)
    try:
        raw = encode(report)
        if len(raw) > OUTPUT_LIMIT:
            raise ValueError("full scalar result exceeds fixed 4 MiB stdout cap")
    except BaseException as error:
        raw = encode({
            "schema": report["schema"], "status": "FAILED_FINAL_ENCODING", "passed": False,
            "primary_error": report.get("primary_error"), "integrity_error": report.get("integrity_error"),
            "final_error": {"type": type(error).__name__, "message": str(error)[:1024]},
            "inverse_started": report["inverse_started"], "inverse_completed": report["inverse_completed"],
            "full_arithmetic_journal_not_emitted": True,
        })
        report["passed"] = False
    try:
        written = sys.stdout.buffer.write(raw)
        if written != len(raw):
            raise OSError("short final stdout write")
        sys.stdout.buffer.flush()
    except BaseException as error:
        try:
            sys.stderr.write(json.dumps({
                "status": "FAILED_FINAL_STDOUT", "primary_error": report.get("primary_error"),
                "integrity_error": report.get("integrity_error"),
                "final_stdout_error": {"type": type(error).__name__, "message": str(error)[:1024]},
                "inverse_started": report["inverse_started"], "inverse_completed": report["inverse_completed"],
            }, sort_keys=True) + "\n")
            sys.stderr.flush()
        except BaseException:
            pass
        return 1
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
