"""Exact statistics from pinned old public binary64 atoms; never call a model."""
import hashlib
import json
import struct
import sys
from fractions import Fraction as F
from pathlib import Path

def identity(b):
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())

def rat(x):
    return dict(numerator=str(x.numerator), denominator=str(x.denominator))

def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    p = json.loads(source.read_bytes())
    assert p["original_input_pins"] == p["current_input_pins"]
    assert len(p["original_input_pins"]) == 14
    assert p["original_parameter_identities"] == p["current_parameter_identities"]
    assert len(p["original_parameter_identities"]) == 44
    assert all(x["dtype"] == "torch.float64" and x["device"] == "cpu"
               for x in p["original_parameter_identities"].values())
    assert len(p["source_basis_33_matches"]) == 33
    assert all(x["matches"] for x in p["source_basis_33_matches"])
    cases = []
    subset = b""
    for item in p["selected_lines"]:
        raw = item["text"].encode()
        assert identity(raw) == {k:item[k] for k in ("bytes","sha256")}
        row = json.loads(raw)
        assert row["index"] == item["event_index"]
        q = row["payload"]
        assert row["phase"] == "full_distribution.forward_complete"
        assert q["atoms"] == 128 and q["chunks"] == 16
        split = q["split"]
        losses = q["image"]["per_example_mse"]
        y = q["continuation"][:64]
        assert len(losses) == len(y) == 64
        assert all(a == -.25-b for a,b in zip(y, losses))
        fy = [F.from_float(x) for x in y]
        assert all(F(-5,4) <= x <= F(-1,4) for x in fy)
        mu = sum(fy, F())/64
        second = sum((x*x for x in fy),F())/64
        variance = second-mu*mu
        old_s = q["speech"]["per_example_mse"]
        new_s = p["current_speech_baselines"][split]["original_summary"]["per_example_mse"]
        differences = [F.from_float(a)-F.from_float(b) for a,b in zip(old_s,new_s)]
        cases.append(dict(split=split,label=q["label"],event_index=row["index"],
            source_line=item["line"],original_line_identity=identity(raw),
            generation=q["generation"],atoms=64,
            original_image_atom_hex=[x.hex() for x in y],
            image_atom_mean_exact=rat(mu),image_atom_second_moment_exact=rat(second),
            image_atom_variance_exact=rat(variance),
            task_mixture_image_first_moment_contribution_exact=rat(mu/2),
            task_mixture_image_second_moment_contribution_exact=rat(second/2),
            display_only=dict(mean=float(mu),second_moment=float(second),variance=float(variance)),
            image_loss_mean_recorded=q["image"]["mean_mse"],
            old_vs_current_speech_loss=dict(equal_words=sum(x==0 for x in differences),
                compared_words=64, maximum_absolute_difference=rat(max(map(abs,differences))),
                maximum_absolute_difference_display=float(max(map(abs,differences)))),
            current_image_atom_interval=[rat(F(-5,4)),rat(F(-1,4))],
            current_image_mean_interval=[rat(F(-5,4)),rat(F(-1,4))],
            current_image_second_moment_interval=[rat(F(1,16)),rat(F(25,16))],
            interval_bridge_scope="Sigmoid/normalized-target support only. No tight old-to-current output/reduction roundoff bridge; old atoms must not replace missing current atoms." ))
        subset += raw
    result=dict(schema="hepta.original-image-atom-recovery.v1",
        source_parent=p["event_parent"],source_event_indices=[42,77,112],
        original_subset_identity=identity(subset),cases=cases,
        exact_input_pin_matches=14,exact_parameter_identity_matches=44,
        original_basis_source_matches=p["source_basis_33_matches"],
        parameter_dtype="torch.float64",source_and_target_row_order="image 0..63 from unchanged frozen training_data; speech rows retain original split contract",
        original_input_pins=p["original_input_pins"],
        parameter_identity_equality_proof=dict(original=p["original_parameter_identities"],
            current=p["current_parameter_identities"],
            old_arm_git_blob="50d63f0aeceea65a3ae2b73ebca85589077aa2e7",
            current_result_identity=p["current_result_pin"]),
        loss_reduction_boundary=dict(old="Torch per-image squared error reshape(8,-1).mean(dim=1)",
            current="NumPy per-image squared error reshape(64,-1).mean(axis=1)",
            same_per_example_model_batch=8,
            current_per_image_loss_atoms_saved=False,
            identical_version_and_source_not_bitwise_numerical_certificate=True),
        original_atoms_are_executed_binary64_not_unrounded_real_outputs=True,
        new_model_calls=0,new_roots=0,new_scoring=0,new_fits=0,
        exact_rational_statistics_from_saved_atoms_only=True)
    out.mkdir(exist_ok=False)
    data=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (out/"ORIGINAL_IMAGE_ATOMS_READBACK.json").open("xb") as f:f.write(data)
    with (out/"ORIGINAL_FORWARD_EVENTS.subset.jsonl").open("xb") as f:f.write(subset)
    print(json.dumps(dict(result=identity(data),subset=identity(subset),
        moments=[dict(split=x["split"],**x["display_only"],
            speech_word_differences=64-x["old_vs_current_speech_loss"]["equal_words"],
            max_speech_loss_difference=x["old_vs_current_speech_loss"]["maximum_absolute_difference_display"]) for x in cases]),sort_keys=True))
if __name__ == "__main__":
    main()
