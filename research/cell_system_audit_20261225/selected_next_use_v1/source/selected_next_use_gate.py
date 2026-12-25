"""Admission for one new, separately budgeted original-owner consumption check."""
import pathlib
import time
from bindings import require, pin, pinned, decode, checked_path, token, numeric_sha
from selected_next_use_contract import (
    ORIGINALS, INHERITED_FIELDS, SCOPE, ADDED, OPERATION, UNIT, SEED, HEAD_SHA,
    BASE_SOURCE_SHA, BASE_INPUTS_SHA, PROFILE_SHA, FIRST_SCORE,
)


def within(deadline):
    require(time.monotonic_ns() < deadline, "the original new 120-second deadline")


def _members(value):
    rows = value["files"]
    result = {r["path"]: (r["bytes"], r["sha256"]) for r in rows}
    require(len(result) == len(rows), "unique complete source paths")
    return result


def _sources(config, source_root, old, deadline):
    require(config["base_source_manifest"] == old["source_manifest"]
            and old["source_manifest"]["sha256"] == BASE_SOURCE_SHA,
            "the exact actual original95 source frontier")
    previous = _members(decode(pinned(old["source_manifest"], 1048576)))
    current = _members(decode(pinned(config["source_manifest"], 1048576)))
    require(len(previous) == 95 and set(current) == set(previous) | ADDED
            and all(current[name] == row for name, row in previous.items()),
            "only five new consumer sources; all original95 bytes unchanged")
    require(config["source_manifest"]["path"] == str(source_root / "SOURCE_MANIFEST.json"),
            "new manifest belongs to this exact source root")
    for name, (size, digest) in current.items():
        within(deadline)
        relative = pathlib.PurePosixPath(name)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "source member stays in its root")
        pinned({"path": str(source_root / name), "bytes": size, "sha256": digest}, 1048576)
    allowed = set(current) | {"SOURCE_MANIFEST.json", "contracts/EXECUTION_INPUTS.json",
                              "contracts/ROOT_GO.json"}
    actual = set()
    for path in source_root.rglob("*"):
        require(not path.is_symlink(), "no source alias")
        if path.is_file():
            actual.add(str(path.relative_to(source_root)))
    require(actual == allowed, "complete new source inventory; no extra executable member")


def _historical(values):
    old, start, result = (values[name] for name in ("v2_inputs", "v2_start", "v2_result"))
    selected, request, terminal, witness = (
        values[name] for name in ("scientific_selection", "v2_request", "v2_exit", "v2_witness"))
    require(start["execution_inputs"] == ORIGINALS["v2_inputs"]
            and start["execution_inputs"]["sha256"] == BASE_INPUTS_SHA
            and start["execution_go"] == ORIGINALS["v2_go"]
            and result["original_start"] == start["original_start"]
            and result["retained_selection"] == ORIGINALS["scientific_selection"]
            and result["selection_has_run"] is True
            and result["conditional_next_use_has_run"] is False,
            "actual completed V2 result and its retained selection")
    owner = start["runtime_owner"]
    require(owner["job_id"] == request["job_id"] == terminal["job_id"] == witness["job_id"]
            and owner["launch_nonce"] == request["launch_nonce"]
                == terminal["launch_nonce"] == witness["launch_nonce"]
            and witness["exit_sha256"] == ORIGINALS["v2_exit"]["sha256"]
            and terminal["exit_code"] == 0 and terminal["output_complete"] is True
            and terminal["output_durable"] is True
            and terminal["cancelled"] is terminal["timed_out"] is False
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1
            and request["executable"] == old["python"]["path"]
            and request["args"][0:3] == ["-I", "-B", str(pathlib.Path(old["source_root"]) / "source/moment_v2_entry.py")]
            and request["args"][3:] == ["--inputs", ORIGINALS["v2_inputs"]["path"],
                "--inputs-sha256", BASE_INPUTS_SHA, "--go", start["execution_go"]["path"],
                "--go-sha256", start["execution_go"]["sha256"]],
            "the original V2 job ended durably; none of its runtime authority is reused")
    require(selected["schema"] == "hepta.learn.moment-v2-scientific-selection.v1"
            and selected["status"] == "CANDIDATE_SELECTED_FOR_SCIENCE_ONLY"
            and selected["selected_side"] == "candidate"
            and selected["selected_scientific_owner"] == ORIGINALS["owner_selection"]
            and selected["selected_source_head"] == old["candidate"]
            and selected["selected_head"]["sha256"] == HEAD_SHA
            and selected["selected_next_use_Reader_calls"] == 0
            and selected["production_adoption_authority"] is False
            and selected["StudyChain_generation_closed"] is False,
            "this exact original scientific selection; no new numeric selection or adoption")


def _original_window(values, config):
    original, call, owner = (values[name] for name in ("original_input", "original_call", "owner_selection"))
    require(original["mode"] == "owned_chunk" and original["phase"] == "validation_candidate"
            and original["ordinal"] == 2 and original["checkpoint_slot"] == "candidate"
            and original["unit_id"] == owner["unit_id"] == UNIT
            and original["arm"] == "box_lsq" and original["seed"] == SEED
            and original["head"] == {"kind": "file", "artifact": values["v2_inputs"]["candidate"]}
            and original["profile"] == config["profile"]
            and original["executable_sha256"] == config["a2_binary"]["sha256"]
            and original["frozen_source_manifest_sha256"] == config["a2_source_manifest"]["sha256"]
            and owner["profile_sha256"] == PROFILE_SHA
            and owner["original_scope_id"] == original["scope_id"]
            and owner["owner_root"] == str(pathlib.Path(original["output_directory"]) / "artifact-owner")
            and len(original["windows"]) == 23, "same original last V2 chunk and selected owner")
    window = original["windows"][0]
    require(set(window) == {"window_id", "source_sha256", "numeric_le_sha256", "values_q24"}
            and len(window["values_q24"]) == 192
            and all(type(v) is int and -349525 <= v <= 349525 for v in window["values_q24"])
            and numeric_sha(window["values_q24"]) == window["numeric_le_sha256"]
            and call["window_id"] == window["window_id"] and call["status"] == "COMPLETE"
            and call["head"] == owner["head"] and call["head"]["json_sha256"] == HEAD_SHA
            and call["score_q24"] == FIRST_SCORE
            and call["checkpoint"]["checkpoint_before"] == "0" * 64
            and call["checkpoint"]["drive_q24"] == call["checkpoint"]["activation_q24"]
                == [FIRST_SCORE, 0, 0, 0, 0],
            "one original fresh-state input and its actual score; no labels or new scoring")
    return window


def admit(config_pin, go_pin, source_root, deadline):
    within(deadline)
    config, go = decode(pinned(config_pin, 1048576)), decode(pinned(go_pin, 65536))
    require(config["schema"] == "hepta.learn.selected-next-use-inputs.v1"
            and config["scope"] == SCOPE and config["originals"] == ORIGINALS,
            "one fixed independently budgeted consumption scope")
    require(go["schema"] == "hepta.learn.selected-next-use-go.v1"
            and go["status"] == "GO" and go["stage"] == "one_original_selected_owner_consumption"
            and go["execution_inputs_sha256"] == config_pin["sha256"]
            and go["source_manifest_sha256"] == config["source_manifest"]["sha256"]
            and go["selection_sha256"] == ORIGINALS["owner_selection"]["sha256"]
            and go["original_input_sha256"] == ORIGINALS["original_input"]["sha256"]
            and go["original_call_sha256"] == ORIGINALS["original_call"]["sha256"]
            and go["scope"] == SCOPE and go["production_adoption_authority"] is False,
            "new narrow root GO, never the old V2 GO or an adoption grant")
    values = {}
    for name, original in ORIGINALS.items():
        within(deadline)
        values[name] = decode(pinned(original, 1048576))
    old = values["v2_inputs"]
    require(all(config[name] == old[name] for name in INHERITED_FIELDS),
            "same qualified original A2, profile, Python, and runtime contract")
    _historical(values)
    source_root = checked_path(source_root)
    require(source_root == checked_path(config["source_root"])
            and source_root != pathlib.Path(old["source_root"])
            and config_pin["path"] == str(source_root / "contracts/EXECUTION_INPUTS.json")
            and go_pin["path"] == str(source_root / "contracts/ROOT_GO.json"), "new exact source/control roots")
    _sources(config, source_root, old, deadline)
    window = _original_window(values, config)
    profile = decode(pinned(config["profile"], 65536))
    require(profile["owner_valid_from_unix_ms"] == config["owner_valid_from_ms"]
            and profile["owner_expires_unix_ms"] == config["owner_expires_ms"]
            and config["profile"]["sha256"] == PROFILE_SHA, "original unrenewed lease")
    token(config["study_id"], "new consumption namespace")
    require(config["study_id"] != old["study_id"], "independent study namespace")
    for suffix in ("scope", "run"):
        token(config["study_id"] + "." + OPERATION + "." + suffix)
    output, transport = (checked_path(config[name]) for name in ("output_directory", "transport_root"))
    historical = [pathlib.Path(old["source_root"]), pathlib.Path(old["output_directory"]),
                  pathlib.Path(old["transport_root"]), pathlib.Path(old["curator_result"]["path"]).parent]
    require(all(not source_root.is_relative_to(p) and not p.is_relative_to(source_root) for p in historical),
            "new source root also stays outside every original V2 source/result/data root")
    protected = [source_root, *historical,
                 pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs"),
                 *[pathlib.Path(r["path"]).parent for r in ORIGINALS.values()],
                 *[pathlib.Path(config[k]["path"]).parent for k in INHERITED_FIELDS
                   if type(config[k]) is dict and set(config[k]) == {"path", "bytes", "sha256"}],
                 *[pathlib.Path(p) for p in ("/usr", "/etc", "/proc", "/sys", "/dev")]]
    require(not output.exists() and output.parent.is_dir()
            and not transport.exists() and transport.parent.is_dir()
            and not output.is_relative_to(transport) and not transport.is_relative_to(output)
            and len(str(transport / OPERATION)) <= 72
            and all(not p.is_relative_to(q) and not q.is_relative_to(p)
                    for p in (output, transport) for q in protected),
            "new disjoint evidence/transport roots, no historical replacement")
    from storage_contract import qualified_a2
    qualified_a2(config)
    within(deadline)
    return config, {"window": window, "expected_call": values["original_call"],
                    "owner": values["owner_selection"], "original_input": values["original_input"]}
