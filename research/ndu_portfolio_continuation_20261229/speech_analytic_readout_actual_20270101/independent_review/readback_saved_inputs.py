"""Read-only causal audit of already saved speech inputs/results; no training."""
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import argparse
import hashlib
import io
import json
import math
import re
import struct
import sys
import subprocess
import tempfile
import zipfile

import numpy as np

ARCHIVES = {
    "inputs": ("EXACT_SPEECH_INPUTS_9915839_20270101_288d085a.private.zip", 2301902,
               "762a373294c526932c6b2903d6dc976355658a0dd1fe7436db14a8198a883b92"),
    "actual": ("NDU_Speech_Readout_9915839_20270101_288d085a_Actual.private.zip", 157550,
               "02826df69c1738d25efc62de0de6f0708eb9b319fce068828f6959f64f185797"),
    "handoff": ("NDU_Speech_Readout_9915839_20270101_288d085a_Handoff.private.zip", 301883,
                "e7a5f4938966a1706dc9a9c0d51d75d8b16174780ec2007f90131cc9a9880b44"),
}
MANIFEST_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"
RESULT_SHA = "4eb63840a948599b3a21c4b7487c323cb40a97ca54d00763c74a62cfc9b5fd58"
SELECTION_SHA = "5e1270e4395a43c32a22e755e32a2e1a10b8300963852341c75ddaadb4df477a"
FREEZE_SHA = "9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474"
TENSOR_METADATA_SHA = "feb8ed9e3b2c86030155f1b67e4a1dc7d1dd826cb9652b022e20fc340e2dee0d"


def identity(b):
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def read_archive(kind, directory):
    name, size, digest = ARCHIVES[kind]
    raw = (directory / name).read_bytes()
    assert identity(raw) == dict(bytes=size, sha256=digest)
    z = zipfile.ZipFile(io.BytesIO(raw))
    assert len(z.namelist()) == len(set(z.namelist()))
    return z


def close(a, b, atol=2e-15):
    assert math.isfinite(a) and math.isfinite(b) and abs(a-b) <= atol, (a, b, atol)


def main():
    if not __debug__:
        raise ValueError("assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", required=True, type=Path)
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    reader = Path(__file__).with_name("readback_speech.py")
    reader_identity = identity(reader.read_bytes())
    assert reader_identity["sha256"] == "a274e44dcccef64b563309474a4ff26ea60a540add98e9dc1cc152ab02c3b59f"
    with tempfile.TemporaryDirectory(prefix="hepta-speech-readback-") as temp:
        base_output = Path(temp)/"READBACK.json"
        base_run = subprocess.run([sys.executable, "-I", "-B", str(reader),
            "--results", str(args.results), "--output", str(base_output)],
            check=True, capture_output=True, text=True)
        base_raw = base_output.read_bytes()
        assert identity(base_raw) == dict(bytes=7616,
            sha256="fb45a57d1e8ee98b4fc80ff2231d848c823917412884b5434ece943d2fb8188e")
        base_report = json.loads(base_raw)
        assert base_report["passed"] and not base_run.stderr
    original = read_archive("inputs", args.archives)
    actual = read_archive("actual", args.archives)
    handoff = read_archive("handoff", args.archives)
    raw_manifest = original.read("inputs/INPUT_MANIFEST.json")
    assert identity(raw_manifest)["sha256"] == MANIFEST_SHA
    manifest = json.loads(raw_manifest)
    for name, pin in manifest["files"].items():
        assert identity(original.read("inputs/"+name)) == pin
    result_raw = actual.read("results/RESULT.json")
    selection_raw = actual.read("results/SELECTION.json")
    assert identity(result_raw)["sha256"] == RESULT_SHA
    assert identity(selection_raw)["sha256"] == SELECTION_SHA
    assert result_raw == (args.results/"RESULT.json").read_bytes()
    assert selection_raw == (args.results/"SELECTION.json").read_bytes()
    result, selection = json.loads(result_raw), json.loads(selection_raw)
    freeze_raw = handoff.read("wrapper_v3/frozen_payload/SOURCE_FREEZE.json")
    assert identity(freeze_raw)["sha256"] == FREEZE_SHA
    freeze = json.loads(freeze_raw)
    for row in freeze["files"]:
        data = handoff.read("wrapper_v3/frozen_payload/science_repo/"+row["path"])
        assert identity(data) == {k: row[k] for k in ("bytes", "sha256")}
    assert len(freeze["files"]) == 36
    assert selection["selected"] == result["selected"] == "silence"
    assert selection["test_used_for_selection"] is False
    assert result["speech_perceptual_or_semantic_quality_tested"] is False
    assert result["speech_development_mse_below_silence"] is False
    assert result["production_adoption_authorized"] is False
    assert result["candidates"] == selection["candidates"]

    records, energies = {}, {}
    speaker_sets, filename_sets = {}, {}
    a = result["gain_diagnostic"]["train_fit"]["gain"]
    assert 0 < a < 1
    for split in ("train", "validation", "test"):
        pcm_raw = original.read(f"inputs/speech.{split}.s16le")
        lengths_raw = original.read(f"inputs/speech.{split}.valid.u32le")
        pcm = np.frombuffer(pcm_raw, dtype="<i2").reshape(64, 4096)
        lengths = np.frombuffer(lengths_raw, dtype="<u4")
        assert lengths.shape == (64,) and all(0 < n <= 4096 for n in lengths)
        pcm64 = pcm.astype(np.float32)/np.float32(32768)
        pcm64 = pcm64.astype(np.float64)
        assert np.array_equal(pcm64, pcm.astype(np.float64)/32768.0)
        silence = result["baselines"][split]["silence_summary"]
        old = result["baselines"][split]["original_summary"]
        gained = result["gain_diagnostic"][split]
        selected = actual.read(f"results/private/SELECTED.{split}.pt")
        with zipfile.ZipFile(io.BytesIO(selected)) as tensor:
            prefix = "SELECTED."+split+"/"
            assert tensor.read(prefix+"byteorder") == b"little"
            # The complete identical pickle was disassembled, not executed.
            # It describes contiguous CPU DoubleStorage(262144), shape [64,4096],
            # plus CPU LongStorage(64) lengths and the exact source manifest.
            assert identity(tensor.read(prefix+"data.pkl"))["sha256"] == TENSOR_METADATA_SHA
            storage = tensor.read(prefix+"data/0")
            assert len(storage) == 64*4096*8 and not any(storage)
            selected_lengths = struct.unpack("<64q", tensor.read(prefix+"data/1"))
            assert selected_lengths == tuple(map(int, lengths))
        rows = manifest["speech"]["split_records"][split]["selected_records"]
        assert len(rows) == 64
        per, inferred, labels = [], [], []
        speaker_energy = defaultdict(list)
        for i, (q, n, row) in enumerate(zip(pcm, lengths, rows)):
            n = int(n)
            assert n == row["valid_samples"]
            assert not np.any(q[n:])
            assert identity(pcm_raw[i*8192:(i+1)*8192])["sha256"] == row["pcm_prefix_sha256"]
            c = float(Fraction(sum(int(v)*int(v) for v in q[:n]), n*(1 << 30)))
            assert c > 0
            close(c, silence["per_example_mse"][i], 2e-18)
            close(c, result["final"][split]["per_example_mse"][i], 2e-18)
            m, ma = old["per_example_mse"][i], gained["per_example_mse"][i]
            A = (ma-c-a*(m-c))/(a*a-a)
            B = (A-m+c)/2
            assert A > 0 and B*B <= A*c+1e-17
            inferred.append((A, B, c))
            per.append(c)
            match = re.fullmatch(r"([0-9])_([a-z]+)_([0-9]+)\.wav", row["filename"])
            assert match and match[2] == row["speaker"]
            labels.append(int(match[1]))
            speaker_energy[row["speaker"]].append(c)
        energies[split] = per
        speaker_sets[split] = {r["speaker"] for r in rows}
        filename_sets[split] = {r["filename"] for r in rows}
        A, B, C = [math.fsum(x[k] for x in inferred)/64 for k in range(3)]
        close(C, silence["speech_mean_mse"])
        label_counts = Counter(labels)
        records[split] = dict(
            exact_integer_energy_mean=C,
            pcm_int16_min=int(pcm.min()), pcm_int16_max=int(pcm.max()),
            nonzero_target_rows=sum(c > 0 for c in per),
            clipped_int16_limit_samples=int(np.sum((pcm == -32768) | (pcm == 32767))),
            length_min=int(lengths.min()), length_max=int(lengths.max()),
            length_at_4096_count=int(np.sum(lengths == 4096)),
            exact_unit_conversion=True, correct_zero_padding=True,
            raw_energy_matches_all_64_saved_silence_losses=True,
            selected_storage_all_zero=True, selected_lengths_match_input=True,
            selected_artifact_identity=identity(selected),
            filename_derived_digit_counts=dict(sorted(label_counts.items())),
            filename_labels_are_metadata_not_auditory_transcription=True,
            identifiability_bound_scope="fixed deterministic waveform-only classifier; no input, lengths, filename, speaker or row-index side channel",
            constant_waveform_only_digit_accuracy_upper_bound=max(label_counts.values())/64,
            constant_waveform_only_balanced_accuracy_upper_bound=1/len(label_counts),
            speaker_energy_means={key: math.fsum(v)/len(v) for key, v in speaker_energy.items()},
            inferred_original_prediction_second_moment_A=A,
            inferred_original_prediction_target_cross_moment_B=B,
            inferred_original_uncentered_alignment=B/math.sqrt(A*C),
            negative_or_zero_cross_moment_rows=sum(x[1] <= 0 for x in inferred),
            original_worse_than_silence_rows=sum(m > c for m, c in zip(old["per_example_mse"], per)),
            original_mean_relative_energy_loss=math.fsum(m/c for m, c in zip(old["per_example_mse"], per))/64,
            posthoc_scalar_optimum_not_a_candidate=max(0., min(1., B/A)),
            inference_scope="moments reconstructed from already rounded saved original/gain/silence losses",
            silence_minus_original_common_ndu=silence["common_ndu"]["value"]-old["common_ndu"]["value"],
        )
    for x, y in (("train", "validation"), ("train", "test"), ("validation", "test")):
        assert not speaker_sets[x] & speaker_sets[y]
        assert not filename_sets[x] & filename_sets[y]

    candidate_rows, eligible = [], []
    for candidate in result["candidates"]:
        row = dict(name=candidate["name"])
        for split in ("train", "validation"):
            mse = math.fsum(candidate[split]["per_example_mse"])/64
            close(mse, candidate[split]["speech_mean_mse"])
            ceiling = min(result["baselines"][split][name]["speech_mean_mse"]
                          for name in ("silence_summary", "original_summary"))
            close(ceiling, candidate[split+"_ceiling"])
            retained = mse <= ceiling+2e-12+2e-10*abs(ceiling)
            assert retained == candidate[split+"_retained"]
            row[split+"_retained"] = retained
            row[split+"_mse"] = mse
            row[split+"_beats_silence_rows"] = sum(
                loss < c for loss, c in zip(candidate[split]["per_example_mse"], energies[split]))
        if row["train_retained"] and row["validation_retained"]:
            eligible.append(candidate["name"])
        candidate_rows.append(row)
    assert eligible == ["silence"]

    # Check every saved scalar from fixed image moments and each speech loss array.
    # This verifies cross-candidate aggregation without reconstructing image predictions
    # or executing another scalar root. Inferred image moments are not new raw evidence.
    scalar_checks, worst = 0, 0.
    for split in ("train", "validation", "test"):
        base = result["baselines"][split]["silence_summary"]
        ys = [-.25-.5*x for x in base["per_example_mse"]]
        base_m, base_v = base["common_ndu"]["mean"], base["common_ndu"]["variance"]
        im = 2*base_m-math.fsum(ys)/64
        i2 = 2*(base_v+base_m*base_m)-math.fsum(x*x for x in ys)/64
        summaries = list(result["baselines"][split].values())+[result["final"][split], result["gain_diagnostic"][split]]
        if split != "test":
            summaries += [c[split] for c in result["candidates"]]
        for summary in summaries:
            ys = [-.25-.5*x for x in summary["per_example_mse"]]
            mean = (im+math.fsum(ys)/64)/2
            variance = (i2+math.fsum(x*x for x in ys)/64)/2-mean*mean
            rhs = mean-.1*(math.sqrt(1+variance)-1)
            old_scalar = summary["common_ndu"]
            u = old_scalar["value"]
            for left, right in ((mean, old_scalar["mean"]), (variance, old_scalar["variance"]),
                                (rhs, old_scalar["rhs"]), (1.02*u+.005*math.log(math.cosh(u)), rhs)):
                close(left, right)
                worst = max(worst, abs(left-right))
            scalar_checks += 1

    events = [json.loads(line) for line in actual.read("results/EVENTS.jsonl").splitlines()]
    committed = [e for e in events if e["kind"] == "selection.committed"]
    assert len(committed) == 1
    assert committed[0]["detail"]["identity"] == identity(selection_raw)
    first_test = min(e["sequence"] for e in events
                     if e["kind"] == "model.begin" and e["detail"]["split"] == "test")
    assert committed[0]["sequence"] < first_test
    report = dict(
        schema="hepta.saved-speech-causal-audit.v1",
        reused_original_reader_identity=reader_identity,
        reused_original_reader_report_identity=identity(base_raw),
        reused_original_reader_report_passed=True,
        audit_environment=dict(python=sys.version.split()[0], numpy=np.__version__),
        source_result_identity=identity(result_raw), source_input_manifest_identity=identity(raw_manifest),
        source_selection_identity=identity(selection_raw), source_freeze_identity=identity(freeze_raw),
        archive_identities={k: dict(name=v[0], bytes=v[1], sha256=v[2]) for k, v in ARCHIVES.items()},
        exact_source_files_verified=36, exact_input_files_verified=14,
        manifest_flags={key: manifest[key] for key in ("heldout_kind", "pristine_confirmation",
            "validation_test_previously_exposed", "labels_fed_to_model", "labels_used_for_selection",
            "same_semantic_multimodal_context")},
        splits=records, candidates=candidate_rows, eligible_candidates=eligible,
        saved_scalar_summaries_checked=scalar_checks, maximum_scalar_consistency_error=worst,
        selection_sequence=committed[0]["sequence"], first_test_forward_sequence=first_test,
        actual_model_forwards_added=0, gradient_calls_added=0, fits_added=0, root_solves_added=0,
        objective_or_threshold_changed=False, original_scientific_sources_modified=False,
        perceptual_or_semantic_quality_measured=False, new_pristine_holdout=False,
        actual_silence_failure_preserved=True, implementation_bug_demonstrated=False,
        cost_is_external_work_accounting_not_candidate_specific_utility_deduction=True,
        diagnostic_only_no_candidate_adoption=True,
    )
    body = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()
    with args.output.open("xb") as stream:
        stream.write(body)
    print(json.dumps(dict(report=identity(body), passed=True, new_model_calls=0,
        new_fit_calls=0, new_inverse_solves=0, exact_input_files_verified=14,
        private_pcm_published=False), sort_keys=True))


if __name__ == "__main__":
    main()
