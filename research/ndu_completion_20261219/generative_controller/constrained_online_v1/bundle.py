"""Bind the predeclared online source to an actual fitted primary gate, without execution."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists(), "Refuse to overwrite a previously frozen online bundle"
    catalog_raw = (HERE/"SOURCE_MANIFEST.json").read_bytes()
    catalog = json.loads(catalog_raw)
    for item in catalog["files"]:
        assert Path(item["path"]).name == item["path"]
        assert identity((HERE/item["path"]).read_bytes()) == {key: item[key] for key in ("bytes", "sha256")}
    modules, dependencies = {}, catalog["bundled_dependencies"]
    for item in dependencies:
        name = Path(item["name"])
        assert not name.is_absolute() and ".." not in name.parts and 1 <= len(name.parts) <= 2
        raw = (ROOT/item["source_path"]).read_bytes()
        assert identity(raw) == {key: item[key] for key in ("bytes", "sha256")}
        compile(raw, item["name"], "exec")
        modules[item["name"]] = raw.decode("utf-8")
    assert len(modules) == len(dependencies) == 11
    originals = {"INPUTS.json": (HERE/"INPUTS.json").read_bytes().decode("utf-8")}
    for name in ("ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json"):
        path = args.fit/name
        assert path.stat().st_size <= 16384, "Only bounded fitted gate/marker payloads are accepted"
        originals[name] = path.read_bytes().decode("utf-8")
    plan = json.loads((HERE/"PLAN_TEMPLATE.json").read_text())
    assert plan["frozen_artifacts"] is None
    identities = {name: identity(raw.encode("utf-8")) for name, raw in originals.items()}
    plan["frozen_artifacts"] = identities
    plan["frozen_source_manifest"] = identity(catalog_raw)
    plan["decoder_module_identities"] = dependencies
    plan["controller"]["weight_binding"] = "Frozen fitted primary gate and pre-test marker; no online parameter selection"
    sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/"ascii_mask_decoder")]
    from online_contract import admit
    admit(plan, json.loads(originals["INPUTS.json"]), json.loads(originals["ONLINE_GATE.json"]),
          json.loads(originals["CRITICS_FIXED_BEFORE_TEST_SCORING.json"]), identities)
    originals["PLAN.json"] = json.dumps(plan, indent=2, sort_keys=True, allow_nan=False)+"\n"
    source = (HERE/"run_cloud.py").read_bytes().decode("utf-8")
    bundle = "import hashlib,json\nSOURCE_ORIGINALS="+repr(originals)+"\n"
    for variable, name in (("PLAN", "PLAN.json"), ("INPUTS", "INPUTS.json"), ("GATE", "ONLINE_GATE.json"),
                           ("CRITIC_FIXED", "CRITICS_FIXED_BEFORE_TEST_SCORING.json")):
        bundle += variable+"=json.loads(SOURCE_ORIGINALS["+repr(name)+"])\n"
    bundle += ("DECODER_SOURCES="+repr(modules)+"\nDECODER_SOURCE_IDENTITIES="+repr(dependencies)+
        "\nSOURCE="+repr(source)+"\nSOURCE_SHA256="+repr(identity(source.encode())["sha256"])+
        "\nassert hashlib.sha256(SOURCE.encode()).hexdigest()==SOURCE_SHA256\n"+
        "exec(compile(SOURCE,'frozen_constrained_online.py','exec'))\n")
    compile(bundle, "cloud_task.py", "exec")
    assert len(bundle.encode("utf-8")) <= 262144, "Cloud source exceeds the existing router limit"
    args.out.mkdir(parents=True, exist_ok=False)
    for name, text in originals.items():
        (args.out/name).write_bytes(text.encode("utf-8"))
    (args.out/"cloud_task.py").write_bytes(bundle.encode("utf-8"))
    files = [{"path": name, **identity((args.out/name).read_bytes())}
             for name in (*originals, "cloud_task.py")]
    manifest = {"schema": "hepta.ndu.frozen-constrained-online-source.v1", "files": files,
                "source_catalog": identity(catalog_raw), "bundled_dependencies": dependencies,
                "model_calls": 0, "scoring_targets_read": False}
    (args.out/"SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"bundle": identity(bundle.encode()), "output": str(args.out), "model_calls": 0}))


if __name__ == "__main__":
    main()
