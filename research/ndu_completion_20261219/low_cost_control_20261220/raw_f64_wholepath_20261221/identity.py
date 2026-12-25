"""Complete source/asset identities; freeze is a separately authorized byte-only step."""
import argparse
from pathlib import Path

from common import ASSETS, HERE, PARENT, PARENTS, PLAN, SOURCES, identity, read_json, read_plan, require, write_json


def paths(plan, role="full"):
    require(role in ("full", "qualification"), "Explicit identity role")
    result = {"source/" + name: HERE / name for name in SOURCES}
    result.update({"parent/" + name: PARENT / name for name in PARENTS})
    assets = Path(plan["assets"])
    for name in ASSETS:
        if role == "qualification" and name == "inputs.npz":
            continue
        result["asset/" + name] = assets / name
    result["tool/python"] = Path(plan["python"])
    site = Path(plan["python"]).parent.parent / "lib/python3.14/site-packages"
    roots = ("numpy", "numpy.libs", "numpy-2.3.5.dist-info")
    for root in roots:
        directory = site / root
        require(directory.is_dir(), "Required fixed NumPy installation tree: " + root)
        for path in sorted(directory.rglob("*")):
            if path.is_file() and (root == "numpy.libs" or path.suffix in (".py", ".so") or path.name in ("METADATA", "RECORD", "WHEEL")):
                result["environment/" + path.relative_to(site).as_posix()] = path
    require(any(name.endswith(".so") for name in result if name.startswith("environment/")), "NumPy native closure")
    for name in ("libc.so.6", "libm.so.6"):
        result["system/" + name] = (Path("/usr/lib/x86_64-linux-gnu") / name).resolve(strict=True)
    audit = Path(plan["audit_root"])
    for name in ("MANIFEST.json", "RESULT.json", "audit/AUDIT.json", "audit/MANIFEST.json"):
        result["predecessor/" + name] = audit / name
    result["predecessor/actual_terminal.json"] = Path(plan["audit_terminal"])
    for seed in (1103, 2207, 3301):
        relative = f"bundle/run/qualification/stages/build_actor_pre_{seed}_confidence/inner"
        leaf = audit / relative
        for path in sorted(leaf.iterdir()):
            require(path.is_file(), "Qualified build contains regular files only")
            result["predecessor/" + relative + "/" + path.name] = path
    return result


def collect(plan, role="full"):
    observed = {name: identity(path) for name, path in paths(plan, role).items()}
    for name, expected in ASSETS.items():
        if role == "qualification" and name == "inputs.npz":
            continue
        require(observed["asset/" + name]["sha256"] == expected, "Retained asset changed: " + name)
    return observed


def verify(plan, freeze_sha256, role="full"):
    require(identity(HERE / "SOURCE_FREEZE.json")["sha256"] == freeze_sha256, "Fixed published freeze")
    freeze = read_json(HERE / "SOURCE_FREEZE.json")
    require(freeze["schema"] == "hepta.raw96.wholepath.source-freeze.v1" and freeze["parameters"] == PLAN,
            "Complete predeclared experiment parameters")
    observed = collect(plan, role)
    expected = {k: v for k, v in freeze["identities"].items()
                if not (role == "qualification" and k == "asset/inputs.npz")}
    require(observed == expected, "Exact role-scoped source/environment/asset closure")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True)
    args = parser.parse_args()
    plan = read_plan(args.plan)
    write_json(HERE / "SOURCE_FREEZE.json",
        dict(schema="hepta.raw96.wholepath.source-freeze.v1", parameters=PLAN,
             identities=collect(plan), candidate_imported=False, weights_decoded=False,
             input_arrays_decoded=False, model_executed=False, native_executed=False,
             scope="Byte identity includes both old input files; qualification excludes the external input file"))


if __name__ == "__main__":
    main()
