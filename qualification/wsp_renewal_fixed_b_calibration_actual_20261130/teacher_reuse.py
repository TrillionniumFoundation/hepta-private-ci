"""Frozen-byte consistency of the completed fit53 reconstruction.

The enclosing trusted controller supplies the prior pins. This does not create
a provider signature, recover an absent execution or rerun the exact teacher.
"""
import io
from pathlib import Path
import zipfile

from records import parsed, sha


def checked(path, pin, cap=32 << 20):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > cap:
        raise ValueError("bounded regular input")
    raw = path.read_bytes()
    if dict(bytes=len(raw), sha256=sha(raw)) != pin:
        raise ValueError("complete bound input bytes differ")
    return raw


def load(paths, pins, original, np):
    names = ("request", "protocol", "final", "process", "outer_exit", "result", "archive", "readback")
    if set(paths) != set(names) or set(pins) != set(names):
        raise ValueError("complete original reconstruction custody objects")
    raw = {k: checked(paths[k], pins[k]) for k in names}
    obj = {k: parsed(v) for k, v in raw.items() if k != "archive"}
    final, process, protocol, result = (obj[k] for k in ("final", "process", "protocol", "result"))
    if (final["schema"] != "hepta-single-python-owned-final-v1" or final["terminal"] != "SUCCEEDED"
            or final["scientific_complete"] is not True or final["readback_error"] is not None
            or final["process"] != process or type(obj["outer_exit"]["exit_code"]) is not int
            or obj["outer_exit"]["exit_code"] != 0 or final["request_sha256"] != pins["request"]["sha256"]
            or final["protocol_sha256"] != pins["protocol"]["sha256"]
            or obj["request"]["protocol_sha256"] != pins["protocol"]["sha256"]
            or final["archive"]["bytes"] != pins["archive"]["bytes"]
            or final["archive"]["sha256"] != pins["archive"]["sha256"]):
        raise ValueError("completed original owner and external exit")
    required_true = ("child_reaped", "all_children_absent_echild", "cleanup_certain", "scientific_cost_complete")
    if (any(process[k] is not True for k in required_true) or process["unexpected_descendants"] is not False
            or process["timed_out"] is not False or process["child_signal"] is not None or process["errors"]
            or type(process["child_exit_code"]) is not int or process["child_exit_code"] != 0
            or not 0 <= final["whole_cpu_seconds"] <= 120 or not 0 <= final["whole_wall_seconds"] <= 150):
        raise ValueError("original terminal/cleanup/cost qualification")
    if (protocol["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY"
            or result["status"] != "COMPLETE" or result["protocol_sha256"] != pins["protocol"]["sha256"]
            or result["all_original_numerical_word_identities_match"] is not True
            or result["all_original_input_files_unchanged"] is not True
            or result["work"]["new_fixed_b_exact_DPs_completed"] != 32
            or obj["readback"]["all_crc_bytes_sha_and_external_files"] is not True
            or obj["readback"]["archive"] != pins["archive"]):
        raise ValueError("complete source-bound new exact target computation")
    expected_original = protocol["original_protocol"]
    if result["original_inputs"]["ORIGINAL_PROTOCOL.json"] != expected_original:
        raise ValueError("original protocol link")
    spec = original["fits"]["53"]
    for item in [spec["model"], spec["hidden"]] + [x["graph"] for x in spec["graphs"]]:
        if result["original_inputs"].get(item["path"]) != {k: item[k] for k in ("bytes", "sha256")}:
            raise ValueError("reused teacher original data differ")
    by_world = {x["world_index"]: x for x in result["worlds"]}
    if len(by_world) != 32 or set(by_world) != {x["world_index"] for x in spec["graphs"]}:
        raise ValueError("complete fixed original teacher worlds")
    answer = {}
    with zipfile.ZipFile(io.BytesIO(raw["archive"])) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or len(names) != 70 or archive.testzip() is not None:
            raise ValueError("whole original target archive CRC/membership")
        manifest = parsed(archive.read("ARTIFACT_MEMBERS.json"))
        if set(names) != set(manifest) | {"ARTIFACT_MEMBERS.json"} or archive.read("RESULT.json") != raw["result"]:
            raise ValueError("archive and external result identity")
        for name, pin in manifest.items():
            data = archive.read(name)
            if dict(bytes=len(data), sha256=sha(data)) != pin:
                raise ValueError("complete original member identity")
        for item in spec["graphs"]:
            index = item["world_index"]; recorded = by_world[index]
            if (recorded["graph_pin"] != {k: item["graph"][k] for k in ("bytes", "sha256")}
                    or recorded["state_order_sha256"] != item["state_order_sha256"]):
                raise ValueError("source/target world binding")
            name = "WORLD_" + str(index) + ".npz"
            data = archive.read(name)
            if dict(bytes=len(data), sha256=sha(data)) != recorded["arrays"]:
                raise ValueError("whole target arrays pin")
            with np.load(io.BytesIO(data), allow_pickle=False) as arrays:
                targets = {"raw_q", "aligned_q", "scores", "actions", "terminal_winners"}
                if len(arrays.files) != 8 or set(arrays.files) != targets | {"matrix", "inner", "outer"}:
                    raise ValueError("exact retained target keys")
                count = recorded["rows"]
                if type(count) is not int or not 0 <= count <= 200000:
                    raise ValueError("original per-world constraint count")
                for key in ("matrix", "inner", "outer"):
                    value = arrays[key]
                    shape = (count, 147) if key == "matrix" else (count,)
                    if value.dtype != np.dtype("<f8") or value.shape != shape or not np.isfinite(value).all():
                        raise ValueError("complete retained constraint-array layout")
                answer[index] = {k: arrays[k] for k in targets}
            if sha(answer[index]["scores"].tobytes()) != recorded["scores_word_sha256"]:
                raise ValueError("recorded full six-score identity")
    return answer, dict(pins=pins, scientific_cost_complete=True,
        prior_owner_cost={k: final[k] for k in ("whole_cpu_seconds", "whole_wall_seconds", "unmeasured_tail")},
        prior_external_cost=obj["outer_exit"], original_target_work=result["work"],
        target_only_CPU_not_separable_from_prior_reconstruction=True,
        prior_cost_not_zero_or_added_twice=True, provider_authority_checked_here=False,
        new_teacher_DP_calls_here=0, exact_initial_UB_not_saved=True)
