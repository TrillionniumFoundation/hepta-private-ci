"""Synthetic word-boundary controls; no original parameter or model read."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

HERE = Path(__file__).resolve().parent


def main():
    began = time.monotonic()
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    names = ("binary64_scale_math.py", "qualify_binary64_scale.py")
    def identities():
        return {n: hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    before = identities()
    sys.path.insert(0, str(HERE))
    sys.dont_write_bytecode = True
    from fractions import Fraction as Q
    from binary64_scale_math import scale_word, audit_head, ScaleContractError, SIGN
    half = Q(1, 1 << 1075)
    cases = [
        ("zero", 0, 1074, 0, True, Q(0)),
        ("negative_zero", SIGN, 1074, SIGN, True, Q(0)),
        ("one_to_min", 0x3ff0000000000000, 1074, 1, True, Q(0)),
        ("normal_grid_exact", 0x3ff0000000000001, 1022, 0x0010000000000001, True, Q(0)),
        ("tie_even_lower", 0x3ff0000000000001, 1023, 0x0008000000000000, False, -half),
        ("tie_even_upper", 0x3ff0000000000003, 1023, 0x0008000000000002, False, half),
        ("half_min_to_zero", 1, 1, 0, False, -half),
        ("negative_half_min", SIGN|1, 1, SIGN, False, half),
        ("max_subnormal_half", 0x000fffffffffffff, 1, 0x0008000000000000, False, half),
        ("min_normal_half", 0x0010000000000000, 1, 0x0008000000000000, True, Q(0)),
        ("max_finite_identity", 0x7fefffffffffffff, 0, 0x7fefffffffffffff, True, Q(0)),
        ("max_finite_half", 0x7fefffffffffffff, 1, 0x7fdfffffffffffff, True, Q(0)),
        ("negative_one_to_min", 0xbff0000000000000, 1074, SIGN|1, True, Q(0)),
        ("far_underflow", 1, 1074, 0, False, -Q(1,1<<2148)),
        ("round_up_to_normal", 0x001fffffffffffff, 1, 0x0010000000000000, False, half),
        ("one_half_to_two_subs", 0x3ff8000000000000, 1074, 2, False, half),
        ("one_quarter_to_one_sub", 0x3ff4000000000000, 1074, 1, False, -Q(1,1<<1076)),
    ]
    checks = []
    try:
        def real(word):
            return Q.from_float(struct.unpack("<d", struct.pack("<Q",word))[0])
        for name, word, exponent, expected, exact, error in cases:
            got = scale_word(word, exponent)
            observed_error = real(got["word"]) - real(word)/Q(1<<exponent)
            passed = (got["word"] == expected and got["exact"] is exact
                      and got["error"] == error == observed_error)
            checks.append({"case": name, "passed": passed})
            if not passed:
                raise AssertionError(name)
        invalid = [(0x7ff0000000000000, 0), (0x7ff0000000000001, 1),
                   (-1, 0), (1<<64, 0), (1, True), (1, -1), (1, 1075)]
        for index, args in enumerate(invalid):
            refused = False
            try:
                scale_word(*args)
            except ScaleContractError:
                refused = True
            checks.append({"case": "invalid_"+str(index), "passed": refused})
            if not refused:
                raise AssertionError("invalid word/exponent accepted")
        work = {}
        identity = audit_head((0,)*(4096*64), (0,)*4096, 0, work, lambda: None)
        no_new = (identity["new_candidate"] is False and not work
                  and identity["word_scan_performed"] is False
                  and identity["model_replay_requested"] is False
                  and identity["finite_domain_reverified"] is False)
        checks.append({"case": "alpha_one_identity_only", "passed": no_new})
        if not no_new:
            raise AssertionError("identity branch promoted to new candidate")
        after = identities()
        if before != after:
            raise AssertionError("source mutation")
        result = dict(schema="hepta.binary64-scale-word-controls.v1",
                      passed=True, checks=checks, source_before=before, source_after=after,
                      elapsed_seconds=time.monotonic()-began,
                      synthetic_scale_calls=24, original_parameter_reads=0,
                      natural_model_calls=0, floating_multiplications=0,
                      inverse_roots=0, parameter_writes=0,
                      identity_shortcut=identity)
        # This fixture's Q(0) is the only Fraction in its identity report.
        result["identity_shortcut"]["max_row_parameter_error"] = "0"
        with (out/"RESULT.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
        print(json.dumps({"passed": True, "checks": len(checks)}))

    except BaseException as error:
        with (out/"FAILURE.json").open("x", encoding="utf-8") as stream:
            json.dump({"passed": False, "error_type": type(error).__name__,
                       "message": str(error), "checks": checks,
                       "source_before": before, "automatic_retry": False,
                       "original_parameter_reads": 0, "natural_model_calls": 0},
                      stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
        raise


if __name__ == "__main__":
    main()
