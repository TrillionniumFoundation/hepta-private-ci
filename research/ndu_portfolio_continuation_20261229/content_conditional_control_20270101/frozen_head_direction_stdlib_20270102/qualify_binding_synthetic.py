"""Synthetic parser/provenance checks; never reads the seven real data files."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import time

def main():
    began = time.perf_counter()
    directory = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("alpha_binding_control_target", directory / "alpha_input_binding.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    rows = []
    def check(name, action, reject=False):
        try:
            result = action()
        except (ValueError, TypeError, KeyError, OSError) as exc:
            passed = reject
            error_type = type(exc).__name__
        else:
            passed = not reject and result is not False
            error_type = None
        rows.append({"name": name, "passed": passed, "expected_rejection": reject, "exception_type": error_type})
        if not passed:
            raise AssertionError(name)
    def npy(values, shape=(2, 2), descr="<f8", order=False, extra=b""):
        header = repr({"descr": descr, "fortran_order": order, "shape": shape}).encode("ascii")
        header += b" " * ((-(10 + len(header) + 1)) % 64) + b"\n"
        return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + struct.pack("<" + "d" * len(values), *values) + extra
    def parsed(raw, hidden=False):
        return module.parse_npy_f64(raw, (2, 2), module.Meter(), hidden=hidden)
    good = npy([0.0, -0.0, 1.0, -1.0])
    check("f64_word_exact_signed_zero", lambda: parsed(good).words == (0, 1 << 63, 0x3ff0000000000000, 0xbff0000000000000))
    check("hidden_closed_support", lambda: parsed(good, hidden=True).shape == (2, 2))
    check("f64_subnormal_retained", lambda: parsed(npy([5e-324, 0.0, 0.0, 0.0])).words[0] == 1)
    check("reject_nan", lambda: parsed(npy([float("nan"), 0., 0., 0.])), True)
    check("reject_inf", lambda: parsed(npy([float("inf"), 0., 0., 0.])), True)
    check("reject_hidden_outside", lambda: parsed(npy([1.0000000000000002, 0., 0., 0.]), hidden=True), True)
    check("reject_fortran_order", lambda: parsed(npy([0.] * 4, order=True)), True)
    check("reject_integer_false_fortran_flag", lambda: parsed(npy([0.] * 4, order=0)), True)
    check("reject_big_endian", lambda: parsed(npy([0.] * 4, descr=">f8")), True)
    check("reject_object_dtype", lambda: parsed(npy([0.] * 4, descr="|O")), True)
    check("reject_wrong_shape", lambda: parsed(npy([0.] * 4, shape=(4,))), True)
    check("reject_extra_payload", lambda: parsed(npy([0.] * 4, extra=b"x")), True)
    check("reject_wrong_npy_version", lambda: parsed(good[:6] + b"\x02\x00" + good[8:]), True)
    check("reject_duplicate_json", lambda: module.decode_json(b'{"x":1,"x":2}'), True)
    check("reject_json_nonfinite", lambda: module.decode_json(b'{"x":NaN}'), True)
    check("reject_json_positive_exponent_overflow", lambda: module.decode_json(b'{"x":1e10000}'), True)
    check("reject_json_negative_exponent_overflow", lambda: module.decode_json(b'{"x":-1e10000}'), True)
    check("json_finite_regular", lambda: module.decode_json(b'{"x":1}') == {"x": 1})
    bindings = json.loads((directory / "INPUT_BINDINGS.json").read_bytes())
    check("frozen_binding_structure", lambda: module.check_bindings(bindings))
    wrong = copy.deepcopy(bindings); wrong["candidate_provenance"]["actual_selected"] = "rank8"
    check("reject_conflated_selected_head", lambda: module.check_bindings(wrong), True)
    wrong2 = copy.deepcopy(bindings); wrong2["candidate_provenance"]["rank8_candidate_adopted"] = True
    check("reject_unobserved_candidate_adoption", lambda: module.check_bindings(wrong2), True)
    with tempfile.TemporaryDirectory(prefix="ndu-alpha-binding-control-", dir="/tmp") as temporary:
        root = Path(temporary); file = root / "a.bin"; file.write_bytes(b"abc")
        pin = module.identity(b"abc"); meter = module.Meter()
        check("exact_regular_read_and_meter", lambda: module.exact_read(str(file), pin, meter) == b"abc" and meter.counts["filesystem_bytes_read"] == 3)
        link = root / "link.bin"; link.symlink_to(file)
        check("reject_file_symlink", lambda: module.exact_read(str(link), pin, module.Meter()), True)
        alias = root / "alias"; alias.symlink_to(root, target_is_directory=True)
        check("reject_parent_symlink", lambda: module.exact_read(str(alias / "a.bin"), pin, module.Meter()), True)
        check("reject_wrong_sha", lambda: module.exact_read(str(file), module.identity(b"xyz"), module.Meter()), True)
        check("reject_wrong_size", lambda: module.exact_read(str(file), module.identity(b"abcd"), module.Meter()), True)
    pcm = b"\0" * 524288
    prefix = hashlib.sha256(b"\0" * 8192).hexdigest()
    records = [{"source_row": row, "valid_samples": 1,
                "canonical_original_record_sha256": format(i, "064x"), "pcm_prefix_sha256": prefix}
               for i, row in enumerate(module.TRAIN_ROWS)]
    manifest = {
        "schema": "hepta.global-ndu-development64-inputs.v1", "samples_per_modality_per_split": 64,
        "labels_fed_to_model": False, "labels_used_for_selection": False,
        "validation_test_previously_exposed": True, "pristine_confirmation": False,
        "same_semantic_multimodal_context": False,
        "files": {k:v for k,v in bindings["original_fourteen_input_pins"].items() if k != "INPUT_MANIFEST.json"},
        "speech": {"split_records": {"train": {"source_rows": list(module.TRAIN_ROWS),
                    "pcm_output": "speech.train.s16le", "valid_output": "speech.train.valid.u32le",
                    "selected_records": records}}}}
    meta = {
        "schema": "hepta.speech-speakerfold-rank8-hidden-cache.v1", "split": "train",
        "shape": [64,64], "dtype": "float64", "hidden_file": "HIDDEN.train.npy",
        "hidden_identity": bindings["inputs"]["HIDDEN.train.npy"],
        "input_manifest_sha256": module.MANIFEST_SHA, "scientific_source_freeze_sha256": module.SOURCE_SHA,
        "original_checkpoint_identity": bindings["original_fourteen_input_pins"]["speech.pt"],
        "original_parameter_identities": bindings["original_speech_parameter_identities"],
        "extraction": bindings["hidden_extraction"],
        "rows": [{"local_row": i, **record} for i, record in enumerate(records)]}
    def validated(m=meta):
        return module.validate_train_metadata(manifest, m, pcm, (1,)*64, bindings, module.Meter())
    check("synthetic_meta_row_prefix_positive", validated)
    wrong_manifest = copy.deepcopy(manifest)
    wrong_meta = copy.deepcopy(meta)
    short_prefix_hash = hashlib.sha256(b"\0\0").hexdigest()
    wrong_manifest["speech"]["split_records"]["train"]["selected_records"][0]["pcm_prefix_sha256"] = short_prefix_hash
    wrong_meta["rows"][0]["pcm_prefix_sha256"] = short_prefix_hash
    check("reject_valid_only_prefix_hash",
          lambda: module.validate_train_metadata(wrong_manifest, wrong_meta, pcm, (1,)*64, bindings, module.Meter()), True)
    bad = copy.deepcopy(meta); bad["rows"][0]["source_row"] = 64
    check("reject_meta_row_reorder", lambda: validated(bad), True)
    bad2 = copy.deepcopy(meta); bad2["rows"][0]["valid_samples"] = 2
    check("reject_meta_length_change", lambda: validated(bad2), True)
    bad3 = copy.deepcopy(meta); bad3["original_parameter_identities"]["speech.decoder.0.bias"]["sha256"] = "f"*64
    check("reject_upstream_parameter_change", lambda: validated(bad3), True)
    bad4 = copy.deepcopy(meta); bad4["original_checkpoint_identity"] = bindings["candidate_provenance"]["excluded_selected_checkpoint"]
    check("reject_selected_silence_as_original_checkpoint", lambda: validated(bad4), True)
    bad5 = copy.deepcopy(meta); bad5["split"] = "validation"
    check("reject_nontrain_hidden", lambda: validated(bad5), True)
    result = {
        "schema": "hepta.speech-zero-direction-binding-synthetic-control.v2",
        "passed": all(r["passed"] for r in rows), "checks": rows, "check_count": len(rows),
        "source": module.identity((directory / "alpha_input_binding.py").read_bytes()),
        "input_bindings": module.identity((directory / "INPUT_BINDINGS.json").read_bytes()),
        "scope": "synthetic padded-prefix parsing/provenance controls; no real seven-file read or train algebra",
        "python": sys.version, "seconds": time.perf_counter()-began,
        "real_train_data_read": False, "new_model_calls": 0, "real_data_dot_products": 0,
        "new_tanh_calls": 0, "new_fits_or_svd": 0, "new_ndu_roots": 0,
    }
    print(json.dumps(result, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

