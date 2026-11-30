"""Read completed artifacts without importing a fitter, head, or DP implementation."""
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import time
import zipfile

import numpy as np

ARMS = ("KEEP", "RAW_DIRECT", "RAW_GD", "ALIGNED_DIRECT", "ALIGNED_GD")
FITS = (11, 23, 37, 53, 71)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def rational(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def checked(path, expected):
    raw = path.read_bytes()
    assert pin(raw) == expected
    return raw


def arrays(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert sum(i.file_size for i in archive.infolist()) <= 16 << 20
        assert archive.testzip() is None
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        return {k: archive[k] for k in archive.files}


def aggregate(rows, name, exact=False):
    values = [rational(row["exact_values"][name]) if exact else
              Fraction.from_float(row["reports"][name]["utility"]) for row in rows]
    old = [rational(row["exact_values"]["KEEP"]) if exact else
           Fraction.from_float(row["reports"]["KEEP"]["utility"]) for row in rows]
    delta = [a-b for a, b in zip(values, old)]
    return sum(values, Fraction())/len(rows), sum(delta, Fraction())/len(rows), min(delta), \
        sum(x > 0 for x in delta), sum(x < 0 for x in delta), sum(x == 0 for x in delta)


def compare_summary(rows, summary):
    for name in ARMS:
        for exact in (False, True):
            value = summary[name]["exact_stored_DAG"] if exact else summary[name]
            actual = aggregate(rows, name, exact)
            expected = (rational(value["mean"] if exact else value["mean_of_F64_words"]),
                rational(value["mean_change"]), rational(value["worst_change"]),
                value["improved"], value["harmed"], value["unchanged"])
            assert actual == expected


def main():
    begun_cpu, begun_wall = time.process_time(), time.monotonic()
    root, destination = map(Path, sys.argv[1:])
    request_raw = (root / "REQUEST.json").read_bytes(); request = json.loads(request_raw)
    source = Path(request["source_root"])
    protocol_raw = (source / "PROTOCOL.json").read_bytes(); protocol = json.loads(protocol_raw)
    assert pin(protocol_raw)["sha256"] == request["protocol_sha256"]
    assert protocol["status"] == "FROZEN_FOR_ONE_LOCAL_STUDY"
    for name, expected in protocol["source_files"].items():
        checked(source/name, expected)
    config = json.loads(Path(request["inputs"]).read_bytes()); original_root = Path(config["original_root"])
    original = json.loads(checked(original_root/"ORIGINAL_PROTOCOL.json", protocol["original_protocol"]))
    final_raw = (root/"owner/OWNED_FINAL.json").read_bytes(); final = json.loads(final_raw)
    process_raw = (root/"owner/PROCESS_RESULT.json").read_bytes(); process = json.loads(process_raw)
    outer_raw = (root/"OUTER_EXIT.json").read_bytes(); outer = json.loads(outer_raw)
    assert final["terminal"] == "SUCCEEDED" and final["scientific_complete"] is True and final["readback_error"] is None
    assert final["request_sha256"] == pin(request_raw)["sha256"] and final["protocol_sha256"] == pin(protocol_raw)["sha256"]
    assert final["process"] == process and outer["exit_code"] == 0 and outer["timeout"] is False
    assert outer["request_sha256"] == pin(request_raw)["sha256"]
    assert all(process[k] is True for k in ("child_reaped", "all_children_absent_echild", "cleanup_certain", "scientific_cost_complete"))
    assert process["unexpected_descendants"] is False and not process["errors"]
    assert process["child_exit_code"] == 0 and process["child_signal"] is None and process["timed_out"] is False
    assert final["whole_cpu_seconds"] <= 120 and final["whole_wall_seconds"] <= 150
    archive_raw = (root/"owner/RESULTS.zip").read_bytes()
    assert pin(archive_raw) == {k: final["archive"][k] for k in ("bytes", "sha256")}
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        names = archive.namelist(); assert len(names) == len(set(names)) == 13
        assert archive.testzip() is None
        manifest_raw = archive.read("ARTIFACT_MEMBERS.json"); manifest = json.loads(manifest_raw)
        assert set(names) == set(manifest) | {"ARTIFACT_MEMBERS.json"}
        raw = {name: archive.read(name) for name in manifest}
    for name, value in raw.items():
        assert pin(value) == manifest[name]
        assert (root/"owner/science"/name).read_bytes() == value
    assert sum(len(x) for x in raw.values()) <= 32 << 20
    result = json.loads(raw["RESULT.json"])
    assert result["status"] == "COMPLETE" and result["error"] is None and result["frame_write_unknown"] is False
    assert pin(raw["FRAME_INDEX.json"]) == result["frame_index"]
    index = json.loads(raw["FRAME_INDEX.json"])["frames"]
    count, n_arrays, model_count, action_checks, certificates = 0, 0, 0, 0, 0
    stages, original_inputs = Counter(), 0
    reused_archive = checked(Path(config["fit53_reconstruction"]["archive"]), protocol["fit53_reconstruction"]["archive"])
    with zipfile.ZipFile(io.BytesIO(reused_archive)) as archive:
        prior_targets = {int(name[6:-4]): arrays(archive.read(name)) for name in archive.namelist()
                         if name.startswith("WORLD_") and name.endswith(".npz")}
    for fit in FITS:
        spec = original["fits"][str(fit)]; family = result["fits"][str(fit)]
        assert family["completed"] is True and set(family["arms"]) == set(ARMS)
        for item in [spec["model"], spec["hidden"]] + [g["graph"] for g in spec["graphs"]]:
            checked(original_root/item["path"], {k:item[k] for k in ("bytes", "sha256")}); original_inputs += 1
        parent = json.loads(gzip.decompress((original_root/spec["model"]["path"]).read_bytes()))
        parent_head = np.column_stack((parent["network"]["w2"], parent["network"]["b2"]))
        radius = sum((Fraction.from_float(float(x))**2 for x in parent_head[:3].flat), Fraction())/4
        frames, name = {}, "FIT_"+str(fit)+".frames"
        stream = io.BytesIO(raw[name]); assert stream.read(8) == b"HBFQ1\r\n\x00"
        for expected in [x for x in index if x["path"] == name]:
            offset = stream.tell(); assert offset == expected["offset"]
            header = stream.read(40); size = struct.unpack(">Q", header[:8])[0]
            assert 0 < size <= 8 << 20 and size == expected["payload_bytes"]
            body = stream.read(size); assert pin(body)["sha256"] == header[8:].hex() == expected["payload_sha256"]
            data = arrays(body); meta = json.loads(data.pop("_record").tobytes())
            assert meta["fit"] == fit and meta["stage"] == expected["stage"]
            observed = {k:dict(shape=list(v.shape), dtype=v.dtype.str, bytes=v.nbytes,
                              sha256=pin(v.tobytes(order="C"))["sha256"]) for k,v in data.items()}
            assert observed == meta["arrays"]
            count += 1; n_arrays += len(data); stages[meta["stage"]] += 1
            m = meta["metadata"]; key = (meta["stage"], m.get("world_index"), m.get("arm"))
            assert key not in frames; frames[key] = (m, data)
        assert not stream.read(1)
        for arm in ARMS:
            meta, data = frames[("SAVED_CANDIDATE", None, arm)]
            saved = json.loads(gzip.decompress(data["model_gzip"].tobytes()))
            head = np.column_stack((saved["network"]["w2"], saved["network"]["b2"]))
            assert head.shape == (4, 49) and np.isfinite(head).all() and head.tobytes() == data["head"].tobytes()
            assert pin(head.tobytes())["sha256"] == family["arms"][arm]["head_sha256"] == meta["head_sha256"]
            assert pin(data["model_gzip"].tobytes())["sha256"] == family["arms"][arm]["model_sha256"]
            assert head[3].tobytes() == parent_head[3].tobytes()
            squared = sum(((Fraction.from_float(float(b))-Fraction.from_float(float(a)))**2
                           for a,b in zip(parent_head.flat,head.flat)), Fraction())
            assert squared <= radius
            saved["network"]["w2"],saved["network"]["b2"] = parent["network"]["w2"],parent["network"]["b2"]
            assert canonical(saved) == canonical(parent)
            assert meta["method"] == family["arms"][arm]["method"]
            model_count += 1
        rows = {x["world_index"]:x for x in family["worlds"]}; assert len(rows) == 32
        for item in spec["graphs"]:
            world = item["world_index"]; graph = json.loads(gzip.decompress((original_root/item["graph"]["path"]).read_bytes()))
            mask = np.asarray(graph["masks"], dtype=bool); initial = graph["initial"]
            _, target = frames[("TEACHER_TARGETS",world,None)]
            assert target["legal"].tobytes() == mask[:,1:4].tobytes()
            if fit == 53:
                for key in ("raw_q","aligned_q","actions","terminal_winners"):
                    assert target[key].tobytes() == prior_targets[world][key].tobytes()
            keep = frames[("KEEP_SCORES",world,None)][1]["scores"]
            for arm in ARMS:
                score = keep if arm == "KEEP" else frames[("CANDIDATE_SCORES",world,arm)][1]["scores"]
                stage = "KEEP_POLICY" if arm == "KEEP" else "CANDIDATE_POLICY"
                pm, detail = frames[(stage,world,None if arm == "KEEP" else arm)]
                assert np.isfinite(score).all() and score.shape == mask.shape
                assert score[:,[0,4,5]].tobytes() == keep[:,[0,4,5]].tobytes()
                assert np.where(mask,score,-np.inf).argmax(1).tobytes() == detail["actions"].tobytes()
                assert float(detail["values"][initial]).hex() == float(pm["report"]["utility"]).hex()
                assert all(pm["report"][k] == v for k,v in rows[world]["reports"][arm].items())
                action_checks += 1
                if arm != "KEEP":
                    cm,_ = frames[("EXACT_POLICY_CERTIFICATE",world,arm)]; cert = cm["certificate"]
                    assert cert["new_initial_value"] == rows[world]["exact_values"][arm]
                    assert cert["old_initial_value"] == rows[world]["exact_values"]["KEEP"]
                    assert cert["initial_delta"] == rows[world]["exact_deltas"][arm]
                    assert rational(cert["new_initial_value"])-rational(cert["old_initial_value"]) == rational(cert["initial_delta"])
                    assert rational(cert["exact_PDI_residual"]) == 0
                    certificates += 1
        compare_summary(family["worlds"],family["summary"])
    assert (count,model_count,action_checks,certificates,original_inputs) == (2445,25,800,640,170)
    assert count == len(index) == result["acknowledged_frame_count"]
    compare_summary([row for fit in result["fits"].values() for row in fit["worlds"]],result["all_world_summary"])
    report = dict(schema="hepta-fixed-b-calibration-independent-readback-v1", completed=True,
        request=pin(request_raw), protocol=pin(protocol_raw), owned_final=pin(final_raw), process=pin(process_raw),
        external_exit=pin(outer_raw), archive=pin(archive_raw), result=pin(raw["RESULT.json"]),
        artifact_members=pin(manifest_raw), archive_members=13, frames=count, raw_arrays=n_arrays,
        stages=dict(stages), original_input_file_pin_checks=original_inputs, represented_models=model_count,
        exact_radius_and_nonhead_B49_checks=model_count, saved_score_argmax_replays=action_checks,
        retained_exact_certificate_arithmetic_checks=certificates, fit53_target_reuse_word_checks=32,
        all_CRC_bytes_SHA_and_external_files_equal=True, exact_F64_word_and_stored_DAG_aggregates_equal=True,
        new_neural_forwards=0, new_policy_DP_calls=0, new_Bellman_DP_calls=0, new_solver_calls=0,
        scientific_evaluation_rerun=False, provider_authority_created_here=False,
        cpu_seconds_after_imports=time.process_time()-begun_cpu, wall_seconds_after_imports=time.monotonic()-begun_wall,
        cost_excludes_imports_and_final_record_write=True)
    out = canonical(report)+b"\n"
    with destination.open("xb") as stream:stream.write(out);stream.flush();os.fsync(stream.fileno())
    print(json.dumps({"completed":True,"frames":count,"arrays":n_arrays,"readback":pin(out)},sort_keys=True))


if __name__ == "__main__":
    main()
