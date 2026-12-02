"""Read a previously authenticated archive; perform no neural execution."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import zipfile

C = {2505, 5097}
EOS = 151643
TEMPLATES = ("train", "qa", "arrow", "word_answer")


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def trim(ids):
    return ids[:ids.index(EOS) + 1] if EOS in ids else ids


def main(args):
    audit_path = Path(args.artifact_audit)
    need(audit_path.stat().st_size < 262144, "bounded prior audit")
    audit_raw = audit_path.read_bytes()
    need(digest(audit_raw) == args.artifact_audit_sha256, "pinned prior audit")
    prior = json.loads(audit_raw)
    need(prior["schema"] == "hepta.wsp.icl.artifact-audit.v1"
         and prior["status"] == "ARTIFACT_COHERENCE_PASS", "prior complete artifact authentication")
    pin = prior["original_archive"]
    path = Path(args.archive)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == pin["bytes"]
         and 0 < pin["bytes"] <= 134217728, "bounded original archive")
    raw = path.read_bytes()
    need(digest(raw) == pin["sha256"], "same complete original archive")
    z = zipfile.ZipFile(io.BytesIO(raw))
    # The exact archive has already passed member/CRC/expanded-size authentication.
    details, summaries = [], {}
    for template in TEMPLATES:
        base = [json.loads(line) for line in z.read("science/base__" + template + ".jsonl").splitlines()]
        edited = [json.loads(line) for line in z.read("science/released__" + template + ".jsonl").splitlines()]
        need(len(base) == len(edited) == 129, "all original test examples")
        counts = Counter()
        for a, b in zip(base, edited):
            need(all(a[k] == b[k] for k in ("index", "input", "gold", "prompt", "input_ids", "attention_mask")),
                 "paired actual prompt and tokenization")
            active = [token for token, mask in zip(a["input_ids"], a["attention_mask"]) if mask]
            left, right = trim(a["generated_ids"]), trim(b["generated_ids"])
            prompt_changed = any(x in C for x in active)
            first = next((i for i, (x, y) in enumerate(zip(left, right)) if x != y), None)
            need(first is not None or left == right, "no unobserved truncated sequence divergence")
            common = left[:first] if first is not None else left
            prefix_changed = any(x in C for x in common)
            applies = first is not None and not prompt_changed and not prefix_changed
            involved = (left[first] in C or right[first] in C) if first is not None else None
            violation = applies and not involved
            counts.update(examples=1, identical_complete_sequences=int(left == right),
                          prompts_containing_changed_rows=int(prompt_changed),
                          first_divergences=int(first is not None),
                          ideal_necessary_condition_applicable=int(applies),
                          ideal_necessary_condition_violations=int(violation),
                          base_correct=int(a["correct"]), edited_correct=int(b["correct"]))
            details.append({"template": template, "index": a["index"], "input": a["input"],
                "prompt_has_C": prompt_changed, "common_prefix_has_C": prefix_changed,
                "base_trimmed_generated_ids": left, "edited_trimmed_generated_ids": right,
                "first_divergence": first, "divergent_token_in_C": involved,
                "ideal_condition_applies": applies, "ideal_condition_violated": violation,
                "base_correct": a["correct"], "edited_correct": b["correct"]})
        summaries[template] = dict(counts)
    report = {"schema": "hepta.wsp.icl.two-row-mechanism-audit.v1", "status": "DESCRIPTIVE_AUDIT_COMPLETE",
        "original_archive": pin, "prior_artifact_audit_sha256": args.artifact_audit_sha256,
        "changed_rows": sorted(C), "EOS": EOS, "summary": summaries, "records": details,
        "new_model_forward_calls": 0, "new_fit_calls": 0, "new_editor_API_calls": 0,
        "actual_hidden_or_logit_word_equivalence_proved": False,
        "violations_trigger_no_model_retry_or_reselection": True,
        "interpretation": "Necessary condition in ideal arithmetic; any disagreement is reported as an execution-semantics/numerical discrepancy without selecting another result."}
    with Path(args.output).open("x") as f:
        json.dump(report, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"status": report["status"], "summary": summaries}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--artifact-audit", required=True)
    parser.add_argument("--artifact-audit-sha256", required=True)
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
