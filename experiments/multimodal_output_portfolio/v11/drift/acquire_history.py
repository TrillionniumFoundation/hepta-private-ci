"""Additional scripted reference recordings, using the pinned V9 CREMA-D decoder.

Cao et al., CREMA-D, ODbL 1.0 / DbCL 1.0. Keep all derived events on site.
Run once in a new private directory. No evaluation audio or video is fetched.
"""
import importlib.util
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Extra phrases for fitting and development actors are outside DFA, TIE, IOM.
# Evaluation actors use only words absent from both V9 evaluation banks.
EARLY = ("TSI", "IWL", "IWW")
LATE = ("DFA", "TIE", "IOM")
WORDS = EARLY + LATE


def eligible(actor, word):
    return 0 <= actor < 91 and word in (EARLY if actor < 64 else LATE)


def main():
    if not __debug__:
        raise RuntimeError("run with checks enabled")
    if len(sys.argv) != 2:
        raise ValueError("supply a new cache directory")
    decoder = Path(__file__).resolve().parents[2] / "v9" / "acquire.py"
    spec = importlib.util.spec_from_file_location("pinned_decoder", decoder)
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    source.words = list(WORDS)
    requests = [f"{p + 1001}_{w}_{e}_XX" for p in range(91)
                for w in WORDS if eligible(p, w) for e in source.emos]
    available = [key for key in requests if key in source.rows]
    with ThreadPoolExecutor(3) as workers:
        states = list(workers.map(source.task, available))
    source.collect(available)
    failures = [key for key, res in zip(available, states, strict=True) if res != "new"]
    (source.D / "missing.json").write_text(json.dumps(failures))
    print(json.dumps(dict(requested=len(requests), listed=len(available),
                          failed=len(failures), retries=len(source.errors))))


if __name__ == "__main__":
    main()
