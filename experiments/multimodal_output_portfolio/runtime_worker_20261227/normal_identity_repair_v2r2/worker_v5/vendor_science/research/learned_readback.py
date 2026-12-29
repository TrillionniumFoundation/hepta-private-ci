"""All recorded captures, one complete grouped-journal scan; no model replay."""
import hashlib
import json
from pathlib import Path
import n4_fraction
import n4_return_reader as reader
from integration_io import raw_json, save
from learned_baseline import plain_saved
from learned_contract import CALLS, CAPTURES, EVENTS, FRAMES

def verify(source, output, meter, original_kernel):
    source = Path(source); output = Path(output)
    registry = json.loads((source/"TYPED_REGISTRY.json").read_bytes())
    classes = registry["classes"]; rows = []; maxima = 0; observed_classes = {}
    final_names = [n for n in meter.store.names if n.endswith("_complete_result_return_before_assert")]
    if len(final_names) != 1: raise ValueError("Unique complete result capture")
    final_index = meter.final_index()
    if (len(meter.store.names) != CAPTURES or final_index["counts"]["actual_returned_calls"] != CALLS
        or final_index["actual_returned_ids"] != final_index["durable_ids"]
        or final_index["actual_returned_ids"] != final_index["recorded_ids"]):
        raise ValueError("Actual calls and complete recorded/durable coverage")
    original_json = raw_json(original_kernel)
    expected = {row["capture"]: (int(k), row) for k, row in final_index["calls"].items()}
    all_calls = set(); error = None; final_equal = False
    try:
        for name, capture in reader.read_captures(output/"records", sorted(meter.store.names)):
            counts = {"arrays":0,"bytes_values":0,"fractions":0,"maximum_integer_bits":0,"classes":{}}
            def walk(x):
                if x is None or type(x) in (str, bool): return
                if type(x) is int:
                    bits = abs(x).bit_length()
                    if bits > 4096: raise ValueError("Fixed integer recording domain")
                    counts["maximum_integer_bits"] = max(counts["maximum_integer_bits"], bits); return
                if type(x) is list:
                    for value in x: walk(value)
                    return
                if type(x) is not dict: raise ValueError("Typed reader descriptor domain")
                if set(x) == n4_fraction.FIELDS:
                    q = n4_fraction.decode(x); counts["fractions"] += 1
                    counts["maximum_integer_bits"] = max(counts["maximum_integer_bits"],
                        abs(q.numerator).bit_length(), q.denominator.bit_length()); return
                if "class" in x:
                    cls = x["class"]
                    if cls not in classes: raise ValueError("Unlisted retained class: " + cls)
                    names = [k for k, _ in x["fields"]]
                    fields = classes[cls]
                    if fields is not None and names != fields: raise ValueError("Exact retained dataclass fields: " + cls)
                    counts["classes"][cls] = counts["classes"].get(cls, 0) + 1
                if "array" in x: counts["arrays"] += 1
                if set(x) == {"python_bytes", "length"}: counts["bytes_values"] += 1
                for value in x.values(): walk(value)
            walk(capture["value"])
            manifest = capture["manifest"]
            if name in expected:
                call_id, original = expected[name]; meta = manifest["computation_returned"]
                if (meta["id"] != call_id or meta["operation"] != original["operation"]
                    or meta["phase"] != original["phase"] or meta["case"] != original["case"]
                    or meta["parent"] != original["parent"] or meta["role"] != "actual_return_before_any_assert"
                    or manifest["frame_sequence"] != original["frame_sequence"]):
                    raise ValueError("Actual call-return typed manifest binding")
                all_calls.add(call_id)
            if name == final_names[0]:
                # Inert dictionary/tuple/Fraction reconstruction only. No
                # Owner/Tape/Tree constructors, no new physical or C0 call.
                final_equal = raw_json(plain_saved(capture)) == original_json
                if not final_equal: raise ValueError("Full final-result typed original differs")
            maxima = max(maxima, counts["maximum_integer_bits"])
            for cls, n in counts["classes"].items(): observed_classes[cls] = observed_classes.get(cls, 0) + n
            rows.append({"name":name,"frame_sequence":manifest["frame_sequence"],
                "frame_sha256":manifest["frame"]["sha256"],"graph":manifest["graph"],
                "array_bytes":sum(len(x) for x in capture["array_bytes"].values()),
                "immutable_bytes":sum(len(x) for x in capture["byte_values"].values()),"statistics":counts})
            del capture
        if (len(rows) != CAPTURES or all_calls != set(meter.returned_calls)
            or not final_equal or maxima < 1074 or maxima > 4096
            or observed_classes.get("learned_mass_readout.Owner",0) <= 0
            or observed_classes.get("learned_mass_readout.Tape",0) <= 0):
            raise ValueError("Complete typed capture/call/new-readout coverage")
    except BaseException as caught:
        error = {"type":type(caught).__name__,"message":str(caught)}
        raise
    finally:
        # This final report is separate from the closed scientific journal.
        # A readback error remains a real overall failure, with its prefix.
        report = {"passed":error is None and len(rows)==CAPTURES and final_equal,
            "error":error,"capture_rows":rows,"captures_read":len(rows),
            "all_actual_call_returns_read":len(all_calls),"maximum_integer_bits":maxima,
            "class_snapshots":observed_classes,"original_result_words_equal":final_equal,
            "whole_journal_scans":1,"expected_captures":CAPTURES,
            "expected_events":EVENTS,"expected_frames":FRAMES,"new_model_or_qualification_calls":0}
        save(output/"TYPED_READBACK.original.json", report)
    return report
