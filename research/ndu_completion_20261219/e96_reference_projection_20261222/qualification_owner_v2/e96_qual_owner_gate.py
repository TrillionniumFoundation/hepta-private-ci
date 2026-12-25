"""Fixed source and retained NumPy/stdlib identity for synthetic qualification only."""
import os
from pathlib import Path
import sys
from e96_qual_owner_io import inventory,need

STDLIB = Path("/usr/lib/python3.14")
SITE = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages")
RNG = ("bit_generator","_bounded_integers","_common","_generator","_mt19937",
       "_pcg64","_philox","_sfc64","mtrand")


def bundle(book,spec):
    root = Path(spec["root"])
    manifest,pin = book.json(root/"SOURCE_MANIFEST.json",spec["manifest"])
    expected = {n:{k:v[k] for k in ("bytes","sha256")} for n,v in manifest["files"].items()}
    need(expected == spec["files"],"fixed_bundle_manifest_members")
    expected["SOURCE_MANIFEST.json"] = pin
    actual = inventory(root,book.checkpoint,1 << 20,64)
    need(set(actual["files"]) == set(expected),"closed_source_bundle")
    observed = {}
    for name,wanted in sorted(expected.items()):
        need("/" not in name and name not in (".",".."),"flat_published_source")
        observed[name] = book.read(root/name,wanted)
    return observed


def own_source(book,root,manifest_pin):
    manifest,pin = book.json(root/"SOURCE_MANIFEST.json",manifest_pin)
    need(manifest["schema"] == "hepta.e96.qualification-owner-source.v1","owner_manifest_schema")
    expected = {n:{k:v[k] for k in ("bytes","sha256")} for n,v in manifest["files"].items()}
    expected["SOURCE_MANIFEST.json"] = pin
    actual = inventory(root,book.checkpoint,1 << 20,64)
    need(set(actual["files"]) == set(expected),"closed_qualification_owner_source")
    for name,wanted in sorted(expected.items()):
        need("/" not in name and name not in (".",".."),"flat_owner_source")
        need(book.read(root/name,wanted) == wanted,"owner_source_pin")
    return expected


def target(book,row,nlink):
    for link in row.get("links",[]):
        need(os.readlink(link["path"]) == link["target"],"retained_runtime_link")
    path = Path(row["path"])
    need(str(path.resolve(strict=True)) == row["resolved"],"retained_runtime_resolution")
    value = book.read(Path(row["resolved"]),row,64 << 20,nlink=nlink)
    for link in row.get("links",[]):
        need(os.readlink(link["path"]) == link["target"],"runtime_link_unchanged")
    need(str(path.resolve(strict=True)) == row["resolved"],"runtime_resolution_unchanged")
    return value


def runtime(book,retained,extra):
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
         and sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little"
         and sys.version == retained["python_version"] and sys.executable == retained["executable"],
         "fixed_qualification_interpreter")
    need(STDLIB.resolve(strict=True) == STDLIB and SITE.resolve(strict=True) == SITE,
         "fixed_qualification_runtime_roots")
    for link in retained["link_chain"]:
        need(os.readlink(link["path"]) == link["target"],"retained_interpreter_link")
    rows = [retained["python_binary"],retained["venv_config"],retained["libpython"]]
    rows += retained["packages"]["numpy"]["files"]
    base = {}
    for row in rows:
        nlink = 10 if row["resolved"] == str(SITE/"numpy-2.3.5.dist-info/METADATA") else 1
        base[row["path"]] = target(book,row,nlink)
    need(retained["packages"]["numpy"]["version"] == "2.3.5"
         and extra["schema"] == "hepta.selected-qplus-path.runtime-extra.v1",
         "fixed_numpy_and_stdlib_profile")
    paths,dirs = set(),0
    for basepath,names,files in os.walk(STDLIB,followlinks=False):
        book.checkpoint()
        dirs += 1
        need(dirs < 5000 and len(names)+len(files) < 5000,"bounded_stdlib_inventory")
        for name in names:
            need(not (Path(basepath)/name).is_symlink(),"no_stdlib_directory_link")
        for name in files:
            path = Path(basepath)/name
            if path.suffix in (".py",".so"):
                paths.add(str(path))
        need(len(paths) < 5000,"bounded_stdlib_files")
    need((SITE/"numpy/random").resolve(strict=True) == SITE/"numpy/random","fixed_rng_directory")
    paths.update(str(SITE/"numpy/random"/(name+".cpython-314-x86_64-linux-gnu.so")) for name in RNG)
    paths.update(str(SITE/"numpy/random"/name) for name in ("__init__.py","_pickle.py"))
    zipfile = Path("/usr/lib/python314.zip")
    need(not zipfile.exists() and not zipfile.is_symlink() and paths == set(extra["files"]),
         "exact_saved_stdlib_and_rng_inventory")
    files = {path:target(book,row,row["nlink"]) for path,row in sorted(extra["files"].items())}
    return dict(base=base,extra=files,numpy_version="2.3.5",
        scope="Pinned interpreter/libpython, four NumPy files, stdlib .py/.so and eleven RNG files; not every package dependency.")


def publication(value,manifest,known=None):
    commit = value["observed_commit"]
    need(type(commit) is str and len(commit) == 40 and all(c in "0123456789abcdef" for c in commit)
         and (known is None or commit == known)
         and value["source_manifest_sha256"] == manifest
         and value["normal_ref_full_content_and_blob_equal"] is True
         and value["verified_ref_update_succeeded"] is True,
         "actual_connector_publication_projection")


def authorize(auth,spec,own_pin):
    need(auth["schema"] == "hepta.e96.qualification-owner-authorization.v2"
         and auth["stage"] == "fixed_60_synthetic_cases"
         and auth["idempotency_key"] == "ndu-e96-finite-qualification-282018167c22-v1"
         and auth["run_root"] == "/home/qian-qi/.cache/ndu-e96-qualification-result-282018167c22-v1"
         and auth["new_scientific_stage_authorized"] is False,"single_fixed_qualification_authorization")
    need(set(auth["publications"]) == {"owner","core","driver","qualification"},
         "four_complete_source_publications")
    publication(auth["publications"]["owner"],own_pin["sha256"])
    for name,binding in spec.items():
        known = {"core":"dcdbfe219e814d54764bbdeb46e783eecafddba5",
                 "driver":"c2aef8cc4bd5e3f87258fdf5a912a8292b54710e",
                 "qualification":"a1f87e3b82ac7da1ac27660ea88b95fa79669613"}.get(name)
        publication(auth["publications"][name],binding["manifest"]["sha256"],known)


def modules(roots,expected_paths):
    need(sys.path == expected_paths and "sitecustomize" not in sys.modules
         and "usercustomize" not in sys.modules,"only_explicit_qualification_import_paths")
    result = {}
    source_roots = tuple(Path(p) for p in roots)
    for name,module in sorted(sys.modules.items()):
        need(not (name == "torch" or name.startswith("torch.") or name in ("model","reference_graph")),
             "no_qualification_scientific_model_import")
        value = getattr(module,"__file__",None)
        if value is None:
            continue
        path = Path(value).resolve(strict=True)
        need(path.is_relative_to(STDLIB) or path.is_relative_to(SITE)
             or any(path.is_relative_to(root) for root in source_roots),"declared_qualification_module_origin")
        result[name] = str(path)
    need("numpy" in sys.modules and Path(sys.modules["numpy"].__file__).resolve(strict=True)
         == SITE/"numpy/__init__.py" and sys.modules["numpy"].__version__ == "2.3.5",
         "actual_numpy_entry_version")
    return result
