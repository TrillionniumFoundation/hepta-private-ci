"""Read-only restoration of authenticated complete context commits.

The original owner must authenticate the prior H/source/epoch and every input
byte before calling this function. New work still creates the fixed next INTENT
exclusively in the same namespace; an existing partial INTENT blocks replay.
"""
import hashlib
import json
from single_path_support import need
from holdout_at_budget import new_book, validate_resume, FIRST_ID, GROUP_SIZE
from holdout_at_reward import factor_bounds
from holdout_at_study import binding_digest, cumulative
from holdout_at_storage import CAPS


def restore_complete_prefix(binding, factor_raw, commit_raws, *, work):
    need(type(work) is dict and not work, "fresh_read_only_restore_work")
    work.update(schema="hepta.usps-next512.restore-work.v1", complete=False, first_error=None,
                records=0, input_bytes=0, reencoded_bytes=0, model_calls=0, exp_calls=0)
    try:
        need(type(factor_raw) is bytes and 0 < len(factor_raw) <= CAPS["factor"]
             and type(commit_raws) in (tuple, list) and len(commit_raws) <= 512,
             "fixed_restore_record_bounds")
        factor = json.loads(factor_raw)
        canonical = (json.dumps(factor, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                                allow_nan=False) + "\n").encode("ascii")
        work["input_bytes"] += len(factor_raw)
        work["reencoded_bytes"] += len(canonical)
        need(canonical == factor_raw, "canonical_original_factor_bytes")
        factor_bounds(factor)
        book = new_book(binding)
        book["factor"], book["factor_pin"] = factor, dict(bytes=len(factor_raw),
            sha256=hashlib.sha256(factor_raw).hexdigest())
        source_binding, _ = binding_digest(binding)
        for index, raw in enumerate(commit_raws):
            need(type(raw) is bytes and 0 < len(raw) <= CAPS["commit"], "fixed_commit_byte_cap")
            work["input_bytes"] += len(raw)
            record = json.loads(raw)
            canonical = (json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                                    allow_nan=False) + "\n").encode("ascii")
            work["reencoded_bytes"] += len(canonical)
            need(canonical == raw, "canonical_original_commit_bytes")
            pin = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            meta = record["metadata"]
            need(record["schema"] == "hepta.usps-next512.context-commit.v1"
                 and record["complete"] is True and record["committed_after"] == index + 1
                 and meta["index"] == index and meta["identity"] == FIRST_ID + index
                 and meta["group"] == index // GROUP_SIZE and meta["source_binding"] == source_binding
                 and meta["output_namespace"] == binding["output_namespace"]
                 and meta["factor_pin"] == book["factor_pin"]
                 and meta["original_training_C512"] is False
                 and meta["prospective_external_block"] == [512, 1024]
                 and meta["real_holdout_qualified"] is False
                 and record["previous_commit"] == (None if index == 0 else book["commits"][-1]["commit"]),
                 "exact_complete_commit_chain")
            totals = record["scientific_totals"]
            old = cumulative(book)
            need(set(totals) == set(old), "all_scientific_totals_retained")
            for key, value in totals.items():
                if type(value) is dict:
                    need(set(value) == set(old[key])
                         and all(set(value[p]) == set(old[key][p]) for p in value)
                         and all(type(v) is int and v >= old[key][p][n]
                                 for p in value for n, v in value[p].items()),
                         "monotone_saved_operation_totals")
                else:
                    need(type(value) is int and value >= old[key], "monotone_saved_scalar_totals")
            for key in ("audit", "score"):
                expected = record[key]
                need(type(expected) is dict and set(expected) == {"bytes", "sha256"}
                     and type(expected["bytes"]) is int and 0 < expected["bytes"] <= CAPS[key],
                     "fixed_original_output_pin")
            book.update(totals)
            book["commits"].append(dict(index=index, identity=FIRST_ID + index,
                group=index // GROUP_SIZE, audit=record["audit"], score=record["score"], commit=pin))
            book["committed"] = index + 1
            validate_resume(book, binding)
            work["records"] += 1
        work["complete"] = True
        return book
    except BaseException as error:
        work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
