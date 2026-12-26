"""Recover conservative counts from original A2 failure artifacts, never run a model."""
import pathlib
from bindings import Q, require, read, pinned, pin, decode, sha, integer

def clock_id(clock):
    require(type(clock["boot_id"]) is str and type(clock["time_namespace"]) is str,
            "original boot and time namespace")
    return "CLOCK_MONOTONIC|" + clock["boot_id"] + "|" + clock["time_namespace"]

def observe(input_pin):
    invocation = decode(pinned(input_pin, 1048576))
    root, cap = pathlib.Path(invocation["output_directory"]), len(invocation["windows"])
    count = {"lower": 0, "upper": cap, "exact": None, "head_decodes_lower": 0,
             "result": None, "timing": None, "verified_result": False, "errors": [], "originals": []}
    try:
        admitted = decode(read(root / "INVOCATION.json", 1048576))
        require(admitted == invocation, "same original admitted invocation, not merely same cap")
        begun = decode(read(root / "BEGIN.json", 65536))
        require(begun["schema"] == "hepta.research.har.a2-begin.v1"
                and begun["maximum_reader_attempts"] == cap
                and begun["original_clock_contract"] == invocation["clock"],
                "original begin/cap/clock binding")
        count["originals"] += [pin(root / "INVOCATION.json", 1048576), pin(root / "BEGIN.json", 65536)]
        require(invocation["clock"]["caller_monotonic_ns"] <= begun["clock"]["monotonic_ns"],
                "original admitted start follows caller")
        result_path = root / "RESULT.json"
        if not result_path.exists():
            return dict(count, missing_terminal=True, admitted_original=True)
        result = decode(read(result_path, 1048576))
        count["originals"].append(pin(result_path, 1048576))
        require(result["schema"] == "hepta.research.har.a2-result.v1"
                and result["status"] in ("SUCCEEDED", "FAILED") and result["reader_attempt_cap"] == cap
                and result["native_calls"] == 0 and result["new_retry_or_replacement_invocations"] == 0,
                "original A2 result schema and reservation")
        timing = result["timing"]
        require(timing["start"] == begun["clock"]
                and timing["end"]["monotonic_ns"] >= timing["start"]["monotonic_ns"],
                "result's actual start/end belongs to original BEGIN")
        count["timing"] = timing
        rows = result["completed_rows"]
        require(type(rows) is list and len(rows) <= cap, "bounded original completed rows")
        full_head = read(root / "SELECTED_HEAD.bytes", 65536)
        identity = decode(read(root / "HEAD_IDENTITIES.json", 65536))
        require(identity["json_sha256"] == sha(full_head) and identity["json_bytes"] == len(full_head),
                "actual complete original head bytes")
        if invocation["head"]["kind"] == "file":
            require(full_head == pinned(invocation["head"]["artifact"], 65536), "same original input head")
        else:
            selection = decode(pinned(invocation["head"]["selection"], 65536))
            require(selection["head"]["json_sha256"] == sha(full_head), "same original selected owner head")
        for index, entry in enumerate(rows):
            require(entry["index"] == index
                    and pathlib.Path(entry["original_record"]["path"]) == root / f"CALL_{index:03}_RESULT.json",
                    "same-directory ordered original receipt")
            call = decode(pinned(entry["original_record"], 65536))
            start = decode(read(root / f"CALL_{index:03}_BEGIN.json", 65536))
            window = invocation["windows"][index]
            require(start["index"] == index and call["status"] == "COMPLETE"
                    and call["window_id"] == start["binding"]["window_id"] == window["window_id"]
                    and call["head"] == start["binding"]["head"] == identity
                    and type(call["score_q24"]) is int and 4 <= call["score_q24"] <= Q-4,
                    "actual original window/head/complete Reader row")
            require(begun["clock"]["monotonic_ns"] <= start["clock"]["monotonic_ns"]
                    <= call["actual_terminal_clock"]["monotonic_ns"] <= timing["end"]["monotonic_ns"],
                    "original result encloses actual completed receipt")
            if invocation["mode"] == "owned_chunk":
                require(call["checkpoint"]["scope"]["run"] == invocation["run_id"]
                        and start["binding"]["original_clock"] == invocation["clock"],
                        "original owned scope/clock")
            else:
                require(invocation["mode"] == "train_batch" and call["attention_pairs"] == 136,
                        "actual training Reader completion")
            count["lower"] += 1
        lower = count["lower"]
        require(result["reader_confirmed_from_complete_receipts"] == lower,
                "reported lower bound equals all checked original complete rows")
        pending = integer(result["reader_unknown_upper_bound"], 0, 1, "one actual outstanding stage")
        started = integer(result["durable_stage_or_reader_begins"], 0, cap, "actual stage begins")
        require(started == lower + pending and result["unattempted"] == cap-started
                and result["outstanding_index"] == (lower if pending else None)
                and result["reader_exact_count"] == (None if pending else lower),
                "complete partial-count/outstanding/unattempted consistency")
        if pending:
            start = decode(read(root / f"CALL_{lower:03}_BEGIN.json", 65536))
            require(start["index"] == lower
                    and start["binding"]["window_id"] == invocation["windows"][lower]["window_id"]
                    and start["binding"]["head"] == identity
                    and begun["clock"]["monotonic_ns"] <= start["clock"]["monotonic_ns"]
                    <= timing["end"]["monotonic_ns"], "original unresolved BEGIN")
        count.update(upper=lower+pending, exact=None if pending else lower, result=result,
                     verified_result=True, admitted_original=True,
                     head_decodes_lower=integer(result["successful_original_head_decodes"], 0, 1024, "head decode count"))
    except (ValueError, KeyError, TypeError, IndexError, OSError) as error:
        # Verified prefix lower may survive, but malformed/missing binding never
        # turns the rest of the original reservation into exact zero.
        count.update(upper=cap, exact=None, verified_result=False, result=None)
        count["errors"].append(type(error).__name__ + ": " + str(error))
    return count
