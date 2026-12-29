"""Cross-check the physical model and independent native record tests."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(x):
    return hashlib.sha256(x).hexdigest()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def compute(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":")).encode()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("results", type=Path)
    ap.add_argument("tears", type=Path)
    ap.add_argument("prior", type=Path, help="causal_native_composition_20261229/RESULTS.json")
    opts = ap.parse_args()
    p = opts.prior.read_bytes()
    need(sha(p) == "4a7f7b177f2ef2d5171504c013c9b568c189b2eaf9c9828d7f1aaff4e5735352", "prior")
    out = []
    rows = json.loads(opts.results.read_bytes())["rows"]
    stats = json.loads(opts.tears.read_bytes())
    for tag, base, r, s in zip(("0.1B", "0.5B", "1B"), json.loads(p)["rows"], rows, stats, strict=True):
        need(tag == base["size"] == r["size"] == s["size"], "order")
        need(r["metadata"] == base["metadata"], "metadata")
        files = r["files"]
        need(files["state/journal"] == s["journal"] and files["witness/anchors"] == s["witness"], "raw log")
        for seq, name in enumerate(("first", "second"), start=1):
            step, old = r[name], base["steps"][seq-1]
            need(step["ack"] == old["ack"] and step["payload"] == old["payload"] and
                 step["deny_all"] and step["stale_cas_refused"], "physical model")
            payload, ack = old["payload"], old["ack"]
            need(sha(compute(payload)) == ack["payload"] and ack["sequence"] == seq, "tick")
            for k, ext in [("state", ".bin"), ("payload", ".json")]:
                need(files["state/" + ack[k] + ext] == ack[k], "immutable bytes")
            intent = dict(format="HCSN-TX-1", sequence=seq, model=payload["model"], release=payload["release"],
                          event=payload["event_sha256"], pre=payload["before_checkpoint"],
                          before_state=payload["before_state"], after_state=payload["after_state"],
                          payload=ack["payload"])
            need(files[f"state/txn-{seq}"] == sha(compute(intent)), "intent binding")
        j1, j2 = r["journal_bytes"]
        w1, w2 = r["witness_bytes"]
        n, k = j2-j1, w2-w1
        need(n == j1-136 and k == 112 and w1 == 224, "frame layout")
        need(s["prior_anchor_recommit"] == s["latest_anchor_refusal"] == s["journal_low_bit_refusal"] == n,
             "journal coverage")
        need(s["witness_incomplete_refusal"] == k-1 and s["witness_low_bit_refusal"] == k and
             s["witness_missing_last_observes_prefix"], "witness coverage")
        all_points = {"partial-state", "ready-state", "partial-payload", "ready-payload",
                      "partial-intent", "ready-intent", "journal", "witness"}
        need(set(r["cut_points"]) == (all_points if tag == "0.1B" else {"journal"}), "cut coverage")
        for point, proof in r["cut_points"].items():
            need(proof["exit_code"] == 86 and proof["result_sha256"] == sha(compute(files)), "convergence")
            need(proof["log_advanced"] == proof["duplicate_receipt"] == (point in ("journal", "witness")),
                 "duplicate native receipt")
            need(proof["witness_advanced"] == (point == "witness") and proof["cas"] == (point != "witness"),
                 "CAS")
        need(r["repaired_bytes"] == ([1, n//2, n-1] if tag == "0.1B" else []), "end-to-end tail")
        need(len(r["controls"]) == (18 if tag == "0.1B" else 17), "negative count")
        out.append(dict(size=tag, cut_count=len(r["cut_points"]), physical_negative_count=len(r["controls"]),
                        physical_repaired=len(r["repaired_bytes"]), physical_frames_vs_reference=2,
                        journal_record_bytes=n, witness_record_bytes=k, native_cut_recoveries=n,
                        native_refusal_cases=2*n+2*k-1, independent_store_hashes_equal=True))
    print(json.dumps(out, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
