"""Validate the stored no-BP Rust parity and Q24 replay summaries offline."""
import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check():
    original = json.loads((ROOT / "results.json").read_bytes())
    rust = json.loads((ROOT / "direct_results.json").read_bytes())
    replay = json.loads((ROOT / "direct_replay.json").read_bytes())
    if (rust["strict_failure"] is not None or rust["original_tests"] != 3
            or rust["source_sha256"] != sha256((ROOT / "hx.rs").read_bytes()).hexdigest()
            or rust["source_sha256"] != original["source_sha256"]
            or rust["fixtures"]["table_sha256"] != original["fixtures"]["table_sha256"]):
        raise ValueError("Rust tests, source or reference table mismatch")
    digest = sha256((ROOT.parent / "active_edit.json").read_bytes()).hexdigest()
    if digest != replay["active_edit_sha256"] or digest != rust["fixtures"]["active_edit_sha256"]:
        raise ValueError("direct weight source mismatch")
    for task, size in (("digits", 360), ("audio", 1440)):
        data = replay["tasks"][task]
        if (data["direct_sha256"] != rust["fixtures"][task]["model_sha256"]
                or data["adam_npz_sha256"] != original["fixtures"][task]["npz_sha256"]):
            raise ValueError("model identity mismatch")
        cases = rust["cases"][task]
        if len(cases) != 3 or not all(c["strict_pass"] and c["predicted"] == c["expected"]
                                     and max(c["wire_max_abs"], c["logits_max_abs"]) <= 2e-12
                                     for c in cases):
            raise ValueError("synthetic parity failure")
        for kind in ("direct", "adam13"):
            overall = data[kind]["all"]
            rows = data[kind]["by_true_class"]
            if set(rows) != set(map(str, range(10))) or sum(v["n"] for v in rows.values()) != size:
                raise ValueError("unexpected class support")
            if overall["n"] != size:
                raise ValueError("test panel size mismatch")
            for group in ("float64", "q24"):
                for k in ("correct", "sequences_crossing", "cell_steps", "downward", "repeated_cells"):
                    if sum(v[group][k] for v in rows.values()) != overall[group][k]:
                        raise ValueError("class totals disagree")
            for pair in ("q24_vs_exact", "q24_vs_table", "table_vs_exact"):
                delta = overall[pair]
                for k in ("logits_max_abs", "margin_max_abs", "wire_max_abs"):
                    if delta[k] != max(v[pair][k] for v in rows.values()):
                        raise ValueError("class extrema disagree")
                for k in ("changed_classes", "changed_events"):
                    if delta[k] or any(v[pair][k] for v in rows.values()):
                        raise ValueError("class or crossing changes")
            delta, ref = overall["q24_vs_exact"], overall["float64"]
            if not (2*delta["logits_max_abs"] < ref["min_gap"]
                    and delta["margin_max_abs"] < ref["min_abs_margin"]):
                raise ValueError("perturbation too large for observed margins")
    return "Rust 6/6 and four Q24 panels (40 class groups) verified"


if __name__ == "__main__":
    print(check())
