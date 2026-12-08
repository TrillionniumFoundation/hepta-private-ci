"""Create a readable new transport template from previously qualified primitives."""
import ast
import hashlib
from pathlib import Path


ROOT = Path("/workspace/scratch/88bf4ebef313")
OLD = ROOT / "cloud_evidence/paired_global_kaggle_envelope_v1.py.in"
NEW = ROOT / "cloud_evidence/dynamic_actor_kaggle_envelope_v1.py.in"
assert hashlib.sha256(OLD.read_bytes()).hexdigest() == "8f71f3bf4256f3c8282a1aa4ebd07b879b85c7c2a186ef7842deb26175d22a2c"
text = OLD.read_text()
tree = ast.parse(text)

inventory = '''def inventory(root):
    rows = []
    def fail(error):
        raise error
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        for name in sorted(dirs + files):
            path = Path(directory) / name
            require(not path.is_symlink(), "Links cannot establish complete raw retention")
            if path.is_file():
                require(path.stat().st_nlink == 1, "A raw file has an unexpected hard link")
                rows.append({"path": path.relative_to(root).as_posix(),
                             "bytes": path.stat().st_size, "sha256": sha(path)})
            else:
                require(path.is_dir(), "Unexpected nonregular raw artifact")
    return sorted(rows, key=lambda row: row["path"])
'''

registration = '''def verify_registration(study):
    source = study / "source"
    contract_path = source / "dynamic_actor_qualification_contract_v1.py"
    require(sha(contract_path) == CONFIG["contract_sha256"]
            and sha(study / CONFIG["runner_path"]) == CONFIG["runner_sha256"], "Reviewed source bytes differ")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("sealed_dynamic_actor_file_admission", contract_path)
    contract = importlib.util.module_from_spec(spec); spec.loader.exec_module(contract)
    protocol = contract.read_protocol(study / CONFIG["protocol_path"], CONFIG["protocol_sha256"])
    contract.verify_source(study / CONFIG["source_manifest_path"], protocol)
    contract.verify_inputs(study / "inputs", protocol)
    require(protocol["resources"] == contract.RESOURCES
            and contract.RESOURCES["provider_job_seconds"] == 600
            and contract.RESOURCES["science_seconds"] == 480
            and contract.RESOURCES["retention_reserve_seconds"] == 120
            and contract.RESOURCES["complete_export_max_bytes"] == MAX_EXPORT_BYTES
            and contract.RESOURCES["complete_export_max_files"] == MAX_EXPORT_FILES
            and contract.RESOURCES["archive_part_max_bytes"] == MAX_PART_BYTES
            and contract.RESOURCES["local_raw_archives_copies_max_bytes"] == CONFIG["task_storage_budget_bytes"] == 2 * 1024**3
            and contract.RESOURCES["dispatch_free_disk_min_bytes"] == CONFIG["minimum_free_disk_bytes"] == 8 * 1024**3,
            "Operations differ from sealed resource gates")
    plan = contract.read_pinned(study / CONFIG["execution_plan_path"], CONFIG["execution_plan_sha256"])
    require(plan == {"schema": contract.PROFILE + ".execution-plan", "protocol_sha256": CONFIG["protocol_sha256"],
        "source_manifest_sha256": CONFIG["source_manifest_sha256"], "tasks": contract.task_rows(CONFIG["protocol_sha256"])},
        "Original four-task execution plan differs")
    matches = [row for row in plan["tasks"] if row["execution_key"] == CONFIG["execution_key"]]
    require(len(matches) == 1 and matches[0]["mode"] == CONFIG["mode"] == "ancestor"
            and matches[0]["ancestor"] == CONFIG["ancestor"]
            and matches[0]["logical_task_id"] == CONFIG["logical_task_id"]
            and matches[0]["runtime_profile"] == CONFIG["profile"], "Different original scientific task")
    require("torch" not in sys.modules, "Input admission must not import Torch")
    return {"protocol_sha256": CONFIG["protocol_sha256"], "source_manifest_sha256": CONFIG["source_manifest_sha256"],
        "execution_plan_sha256": CONFIG["execution_plan_sha256"], "logical_task_id": CONFIG["logical_task_id"],
        "execution_key": CONFIG["execution_key"], "all_nine_sources_and_all_original_inputs_verified": True,
        "private_predecessor_mount_used": False, "new_neural_or_optimizer_calls": 0}
'''

replacements = {"inventory": inventory, "verify_registration": registration}
for node in sorted([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in replacements],
                   key=lambda n: n.lineno, reverse=True):
    lines = text.splitlines(keepends=True)
    text = "".join(lines[:node.lineno-1]) + replacements[node.name] + "".join(lines[node.end_lineno:])


def change(before, after):
    global text
    assert text.count(before) == 1, before
    text = text.replace(before, after)


change("One original paired/global qualification task; awaiting final sealed CONFIG.",
       "One new original dynamic actor qualification task; awaiting sealed CONFIG.")
change('"HeptaPairedGlobal/immutable-input-v1"', '"HeptaDynamicActor/immutable-input-v1"')
change('CONFIG["mode"] in ("components", "ancestor")', 'CONFIG["mode"] == "ancestor"')
text = text.replace("hepta.paired-global.kaggle-original-intent.v1", "hepta.dynamic-actor.kaggle-original-intent.v1")
text = text.replace("hepta.paired-global.kaggle-original-envelope.v1", "hepta.dynamic-actor.kaggle-original-envelope.v1")
text = text.replace("hepta.paired-global.complete-archive-parts.v1", "hepta.dynamic-actor.complete-archive-parts.v1")
change('"--mode", CONFIG["mode"], "--runtime-profile", CONFIG["profile"],\n', '')
change('"--ancestor-manifest", str(study / CONFIG["ancestor_manifest_path"]),\n                "--runtime-probe", str(study / CONFIG["runtime_probe_path"]),',
       '"--execution-plan", str(study / CONFIG["execution_plan_path"]),\n                "--execution-plan-sha256", CONFIG["execution_plan_sha256"],')
change('for path in sorted(root.rglob("*")):\n            if path.is_file():\n                archive.add(path, arcname=path.relative_to(root).as_posix(), recursive=False)',
       'for row in rows + [{"path": "COMPLETE_TREE.json"}]:\n            path = root / row["path"]\n            archive.add(path, arcname=row["path"], recursive=False)')
change('"new_study_not_old_unknown_replay": True,',
       '"new_study_not_old_unknown_replay": True, "private_predecessor_mount_used": False,')
change('"scientific_qualification_claimed": False}\n    child = None',
       '"scientific_qualification_claimed": False, "ancestor": CONFIG["ancestor"],\n                "mode": "ancestor", "all_same_account_collect_operations_must_be_serial": True}\n    child = None')
ast.parse(text)
with NEW.open("x") as stream:
    stream.write(text)
print(len(text.splitlines()), len(NEW.read_bytes()), hashlib.sha256(NEW.read_bytes()).hexdigest())
