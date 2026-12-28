"""Post-freeze review probes; does not modify the frozen timing implementation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from references import load_references
from run import defaults


def main():
    if not __debug__:
        raise RuntimeError("review probes require assertions enabled")
    data, inherited, baseline, _ = defaults()
    _, _, _, _, _, restoration = load_references(inherited, data, baseline)
    import numpy as np
    import fast_guard as fast
    records = []
    for cls in [fast.IntegerRidgeState, fast.ExactBlasIntegerRidgeState]:
        state = cls(1, 2, 1)
        state.add([0], np.asarray([[1]], dtype=np.uint8), np.asarray([0]))
        for delta, expected in [(-1, 0), (0, None), (1, None)]:
            candidate = np.asarray([[1. + delta / fast.Q24, 0.]], dtype=np.float64)
            witness = state.witness(candidate, "q24_exact")
            decision = witness.decide(np.asarray([[1]], dtype=np.uint8))[0]
            if decision.action != expected:
                raise AssertionError((cls.__name__, delta, decision))
            records.append(dict(engine=cls.__name__, delta_q24=delta, action=decision.action,
                                proposed=decision.proposed, reason=decision.reason,
                                residual=witness.residual.tolist()))
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="r17-optimized-rejection-") as directory:
        optimized = subprocess.run([sys.executable, "-O", str(here / "run.py"), "--mode", "unit",
                                    "--output", directory], capture_output=True, text=True, check=False)
    if optimized.returncode == 0 or "verification must not run under Python -O" not in optimized.stderr:
        raise AssertionError("optimized Python verification did not fail closed")
    result = dict(q24_strict_boundary=records, source_restoration=restoration,
                  optimized_mode=dict(exit_code=optimized.returncode, expected_rejection=True),
                  scope="post-freeze correctness probes, no timing or generalization evidence")
    (here / "additional_checks.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
