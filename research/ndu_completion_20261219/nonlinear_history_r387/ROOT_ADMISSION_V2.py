"""Read-only source and physical preflight; imports no qualification modules."""
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "r386_nonlinear_history_root_v1"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    packet_raw = (ROOT / "COMPLETE_SOURCE_PACKET.original.json").read_bytes()
    assert pin(packet_raw) == {
        "bytes": 456288,
        "sha256": "e644ba7089e1f190a572fbc7ce62045a91b83c80d6b55770f254ff03bc9d5724"}
    packet = json.loads(packet_raw)
    assert len(packet["files"]) == 32
    seen, all_pins = set(), {}
    for row in packet["files"]:
        name = row["name"]
        assert name not in seen and not Path(name).is_absolute() and ".." not in Path(name).parts
        seen.add(name)
        raw = row["text"].encode("utf-8")
        assert pin(raw) == {k: row[k] for k in ("bytes", "sha256")}
        assert (ROOT / name).read_bytes() == raw
        if "blob" in row:
            assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["blob"]
        all_pins[name] = pin(raw)
    freeze_raw = (ROOT / "RUN_FREEZE.json").read_bytes()
    freeze = json.loads(freeze_raw)
    request = json.loads((ROOT / "LOCAL_REQUEST.json").read_bytes())
    assert pin(freeze_raw) == request["freeze"]
    assert freeze["operation_key"] == request["operation_key"] == "ndu-nonlinear-history-fixed16-282018-r386-v1"
    assert len(freeze["files"]) == 22
    assert all(all_pins[name] == expected for name, expected in freeze["files"].items())
    source_names = sorted(n for n in freeze["files"] if n.startswith("source/"))
    assert len(source_names) == 18
    unchanged = []
    for name in source_names:
        previous = OLD / name
        if previous.exists():
            assert previous.read_bytes() == (ROOT / name).read_bytes()
            unchanged.append(name)
    assert len(unchanged) == 11
    original_owner = (ROOT / "history/GENERAL_H_RUN_OWNER.original.py").read_text()
    actual_old_owner = (ROOT.parent / "r386_general_h_fixed16_v1/RUN_OWNER.py").read_text()
    assert original_owner == actual_old_owner
    substitutions = [
        ("Create-only owner for the frozen independent nonlinear real-H fixed16 run.",
         "Create-only owner for the frozen nonlinear-history fixed16 integration."),
        ("ndu-general-real-h-fixed16-282018-r386-v1", "ndu-nonlinear-history-fixed16-282018-r386-v1"),
        ("STRICT_NONLINEAR_REAL_H_FIXED16_ONLY", "FINITE_HISTORY_VARIANCE_F_LOGCOSH_H_FIXED16_ONLY"),
        ("from qualify_r381_real_h16 import run_fixed", "from qualify_nonlinear_history16 import run_fixed"),
        ("hepta.general-real-H.fixed16.local-actual.v1", "hepta.nonlinear-history.fixed16.local-actual.v1"),
        ("BOUNDED_REAL_H_AND_INDEPENDENT_POSITIVE_SERIES_REFERENCE", "FROZEN_HISTORY_F_H_WITH_INDEPENDENT_MOMENTS_AND_H_ENDPOINTS"),
        ('report.get("candidate_expected_refusals")', 'report.get("expected_refusals")')]
    owner = original_owner
    for before, after in substitutions:
        assert owner.count(before) == 1
        owner = owner.replace(before, after)
    assert owner == (ROOT / "RUN_OWNER.py").read_text()
    launcher = (ROOT / "RUN_ONCE.py").read_bytes()
    assert launcher == (ROOT / "history/GENERAL_H_RUN_ONCE.original.py").read_bytes()
    assert launcher == (ROOT.parent / "r386_general_h_fixed16_v1/RUN_ONCE.py").read_bytes()
    for name in source_names + ["RUN_OWNER.py", "RUN_ONCE.py"]:
        ast.parse((ROOT / name).read_text(), filename=name)
    executable = Path(freeze["interpreter"]["path"])
    assert executable.resolve() == executable
    assert pin(executable.read_bytes()) == freeze["interpreter"]["pin"]
    version = subprocess.run([str(executable), "-I", "-S", "-B", "--version"],
                             capture_output=True, timeout=5, check=True)
    assert version.stdout.decode().strip() == "Python " + freeze["interpreter"]["expected_version"]
    assert version.stderr == b""
    execution = Path(request["execution_root"])
    outer = Path(request["fresh_outer_directory"])
    assert str(execution) == freeze["execution_root"]
    assert request["argv"] == ["-I", "-S", "-B", str(execution / "RUN_ONCE.py"), pin(freeze_raw)["sha256"]]
    assert not execution.exists() and not execution.is_symlink()
    assert not outer.exists() and not outer.is_symlink()
    available = shutil.disk_usage(execution.parent).free
    assert available >= 256 << 20
    result = dict(schema="hepta.nonlinear-history.root-preflight.v1", status="PASS",
                  scope="SOURCE_IDENTITY_AST_AND_LIFECYCLE_ONLY_NOT_SCIENTIFIC_EXECUTION",
                  packet=pin(packet_raw), packet_git_blob="47df6155d4a7ae73daa78f8ca168c0e1eca19cc8",
                  full_packet_members=32, frozen_members=22, source_modules=18,
                  exact_unchanged_candidate_dependencies=unchanged,
                  owner_exact_string_substitutions=len(substitutions),
                  launcher_identical_to_reviewed_actual=True,
                  AST_only_files=source_names + ["RUN_OWNER.py", "RUN_ONCE.py"],
                  interpreter=freeze["interpreter"], interpreter_version_stdout=version.stdout.decode(),
                  execution_root_absent=True, external_capture_root_absent=True,
                  disk_free_bytes=available, freeze=pin(freeze_raw), files=all_pins,
                  scientific_candidate_or_reference_imported=False,
                  mathematical_entry_calls=0, model_calls=0, provider_calls=0,
                  root_review="Five new qualification modules, the fixed output/work budget and request were read in full. Eleven candidate/dependency modules are byte-identical to the already reviewed source. The seven owner substitutions preserve the reviewed lifecycle.")
    output = ROOT / "ROOT_ADMISSION.json"
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"status": "PASS", "result": pin(output.read_bytes()),
                      "mathematical_entry_calls": 0, "frozen_members": 22}))


if __name__ == "__main__":
    main()
