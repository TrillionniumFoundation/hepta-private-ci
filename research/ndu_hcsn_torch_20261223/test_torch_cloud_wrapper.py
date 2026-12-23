"""Offline wrapper tests only: standard-library fixtures, no scientific imports."""
import ast
import base64
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

import build_torch_cloud as builder
import torch_cloud_io as transport
import torch_cloud_runtime as runtime
import torch_cloud_validation as validation


def archive_bytes(files, wrapped=False):
    manifest = {name: validation.identity(raw) for name, raw in files.items()}
    document = dict(files=manifest) if wrapped else manifest
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files.items():
            archive.writestr(name, raw)
        archive.writestr("FILE_MANIFEST.json", json.dumps(document))
    return stream.getvalue()


def dumps(value):
    return json.dumps(value, sort_keys=True).encode()


def fixture():
    env = dict(python="3.13.18",
        packages=dict(numpy="2.4.6", scipy="1.16.3", mpmath="1.3.0", torch="2.14.1+cpu"))
    entry = dict(module_file="__init__.py", module_file_bytes=1,
                 module_file_sha256="a"*64)
    observed = dict(python=env["python"], actual_torch_version=env["packages"]["torch"],
        torch_compiled_cuda=None, computation_device="cpu", package_versions=env["packages"],
        actual_modules={name: dict(entry, version=version)
                        for name, version in env["packages"].items()})
    source, audit = b"synthetic-source\n", dumps(dict(passed=True))
    source_manifest = dumps(dict(synthetic=True))
    config = dict(environment=env, scientific_sources={"fixture/source.py": validation.identity(source)},
        source_manifest=validation.identity(source_manifest),
        vjp_audit=dict(raw_identity=validation.identity(audit)))
    status = dict(validation.COUNTS, completed=True, complete_evidence=True,
        evidence=dict(logical_cases=493), passed=True,
        semantic_groups={g: True for g in ("numerical", "finite_difference", "structure", "invalid")},
        invariants={g: True for g in ("input_models_physics_unchanged",
                    "source_unchanged", "original_archives_unchanged")})
    gates = ("actual_import_versions_match_distribution", "torch_threads_one",
             "torch_interop_threads_one", "deterministic_algorithms",
             "cpu_autocast_disabled", "requested_blas_threads_one",
             "observed_blas_threads_one_or_unavailable")
    status.update(runtime_before={g: True for g in gates}, runtime_after={g: True for g in gates})
    files, index = {}, {}
    # This tests the byte-envelope interface, not NPZ mathematics or the reader.
    for i in range(493):
        name = "synthetic_case_%03d" % i
        path = "arrays/"+name+".npz"
        raw = ("synthetic-not-a-scientific-NPZ-%d" % i).encode()
        files[path] = raw
        index[name] = dict(path=path, **validation.identity(raw))
    files.update({"QUALIFICATION_STATUS.json": dumps(status),
        "EVIDENCE_INDEX.json": dumps(index),
        "ENVIRONMENT_BEFORE.json": dumps(observed), "ENVIRONMENT_AFTER.json": dumps(observed),
        "execution_source/fixture/source.py": source,
        "execution_source/SOURCE_CLOSURE.json": source_manifest,
        "VJP_PREREQUISITE.json": audit,
        "MODEL_INPUT_IDENTITIES.json": dumps(dict(
            selected_model_keys=[[s,a,4] for s in (1103,2207,3301)
                                 for a in ("phase_fixed","phase_trainable")],
            decoded_dataset_keys=["x","id"], no_labels_targets_validation_or_test_decoded=True,
            selected_original_train_ids=list(range(8))))})
    for group in status["semantic_groups"]:
        files[group.upper()+"_RESULTS.json"] = dumps(dict(passed=True))
    return files, config


def completed(files, config):
    raw = archive_bytes(files)
    status=json.loads(files["QUALIFICATION_STATUS.json"])
    delivery = dict(archive=dict(validation.identity(raw),members=len(files)+1,crc_passed=True),
        completed=True,scientific_passed=status["passed"],artifact_cap_bytes=33554432,
        within_cap=len(raw)<=33554432,original_archive_preserved=True)
    return validation.completed_science(raw, delivery, config)


class WrapperTests(unittest.TestCase):
    def test_build_is_deterministic_and_22_sources_unchanged(self):
        a, af = builder.build()
        b, bf = builder.build()
        self.assertEqual((a, af), (b, bf))
        self.assertLessEqual(len(a), 262144)
        self.assertEqual(af["scientific_files_unchanged"], 22)
        tree = ast.parse(a)
        assignments = {n.targets[0].id: n.value for n in tree.body
                       if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
        config = json.loads(ast.literal_eval(assignments["CONFIG"].args[0]))
        payload = ast.literal_eval(assignments["PAYLOAD"])
        raw = zlib.decompress(base64.b64decode(payload, validate=True))
        self.assertEqual(validation.identity(raw), config["source_bundle"])
        sources = json.loads(raw)
        self.assertEqual(len(sources), af["embedded_files"])
        for name, value in sources.items():
            self.assertEqual(validation.identity(value.encode()), config["embedded_sources"][name])

    def test_materialize_exact_unicode_and_nested_paths(self):
        sources = {"folder/source.py": "# exact UTF-8: 界\n"}
        raw = dumps(sources)
        config = dict(source_bundle=validation.identity(raw),
                      embedded_sources={k: validation.identity(v.encode()) for k,v in sources.items()})
        payload = base64.b64encode(zlib.compress(raw)).decode()
        with tempfile.TemporaryDirectory() as d:
            observed = transport.materialize(config,payload,Path(d))
            self.assertEqual(observed,config["embedded_sources"])
            self.assertEqual((Path(d)/"folder/source.py").read_bytes(),sources["folder/source.py"].encode())
        config["source_bundle"]["sha256"]="0"*64
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                transport.materialize(config,payload,Path(d))

    def test_prerequisite_container_and_original_both_bound(self):
        raw=dumps(dict(passed=True))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"audit.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("audit.json",raw)
            spec=dict(member="audit.json",raw_identity=validation.identity(raw))
            self.assertEqual(transport.prerequisite(spec,p,root/"out.json"),validation.identity(raw))
            spec["raw_identity"]["sha256"]="0"*64
            with self.assertRaises(ValueError):transport.prerequisite(spec,p,root/"bad.json")

    def test_complete_negative_and_missing_coverage(self):
        files,config=fixture()
        self.assertTrue(completed(files,config)["scientific_passed"])
        status=json.loads(files["QUALIFICATION_STATUS.json"])
        status["passed"]=False
        status["semantic_groups"]["numerical"]=False
        files["QUALIFICATION_STATUS.json"]=dumps(status)
        files["NUMERICAL_RESULTS.json"]=dumps(dict(passed=False))
        self.assertFalse(completed(files,config)["scientific_passed"])
        status["finite_difference_stencils"]=1343
        files["QUALIFICATION_STATUS.json"]=dumps(status)
        with self.assertRaises(ValueError):completed(files,config)

    def test_changed_source_audit_or_import_rejected(self):
        for key in ("execution_source/fixture/source.py","VJP_PREREQUISITE.json"):
            files,config=fixture()
            files[key]+=b"\n"
            with self.assertRaises(ValueError):completed(files,config)
        files,config=fixture()
        env=json.loads(files["ENVIRONMENT_AFTER.json"])
        env["actual_modules"]["torch"]["module_file_sha256"]="b"*64
        files["ENVIRONMENT_AFTER.json"]=dumps(env)
        with self.assertRaises(ValueError):completed(files,config)

    def test_missing_case_and_duplicate_json_rejected(self):
        files,config=fixture()
        index=json.loads(files["EVIDENCE_INDEX.json"])
        index.pop(next(iter(index)))
        files["EVIDENCE_INDEX.json"]=dumps(index)
        with self.assertRaises(ValueError):completed(files,config)
        with self.assertRaises(ValueError):validation.unique_json('{"a":1,"a":2}')

    def test_nonzero_exit_and_exception_keep_logs(self):
        for ending in ("raise SystemExit(7)","raise ValueError('synthetic failure')"):
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                script=root/"fixture.py"
                script.write_text("import sys\nprint('stdout')\nprint('stderr',file=sys.stderr)\n"+ending+"\n")
                with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                    result=transport.run_frozen(script,[],root/"out",root/"err")
                self.assertNotEqual(result["exit_code"],0)
                self.assertEqual((root/"out").read_text(),"stdout\n")
                self.assertIn("stderr",(root/"err").read_text())

    def test_capacity_counts_status_and_preserves_oversize(self):
        for cap,expected in ((65536,True),(128,False)):
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                for n in transport.OUTPUTS:(root/n).write_bytes(b"")
                (root/transport.OUTPUTS[0]).write_bytes(b"x"*256)
                status=dict(phase="passed")
                with patch.object(transport,"CAP",cap):total=transport.final_status(status,root)
                observed=json.loads((root/transport.OUTPUTS[1]).read_text())
                self.assertEqual(observed["declared_artifact_total_bytes"],total)
                self.assertEqual(total,sum((root/n).stat().st_size for n in transport.OUTPUTS))
                self.assertEqual(observed["artifact_complete_within_profile"],expected)
                self.assertEqual((root/transport.OUTPUTS[0]).read_bytes(),b"x"*256)

    def test_pre_science_failure_preserves_complete_diagnostics(self):
        import os
        before=Path.cwd()
        config=dict(scientific_public_commit="synthetic",source_bundle=dict(bytes=1,sha256="0"*64))
        with tempfile.TemporaryDirectory() as d:
            try:
                os.chdir(d)
                with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(runtime.main(config,"not-base64"),1)
                status=json.loads(Path("execution_status.json").read_text())
                self.assertEqual(status["artifact_kind"],"complete_failed_attempt_evidence")
                self.assertTrue(status["artifact_archive_complete"])
                self.assertNotIn("runner",status)
                archive,_=validation.checked_zip(Path("torch_qualification_results.zip").read_bytes(),True)
                archive.close()
            finally:os.chdir(before)

    def test_post_run_directory_read_failure_holds_runtime(self):
        import os
        before=Path.cwd(); started=False
        config=dict(scientific_public_commit="synthetic", environment={}, inputs={},
            vjp_audit=dict(raw_identity=dict(sha256="a"*64)),
            source_manifest=dict(sha256="b"*64))
        original_iterdir=Path.iterdir
        def read_directory(path):
            if started and path.name=="torch_inputs":
                raise OSError("synthetic post-run directory failure")
            return original_iterdir(path)
        def write_download(spec,path):
            path.write_bytes(b"synthetic")
            return transport.identity(path)
        def write_audit(spec,container,path):
            path.write_bytes(b'{"passed":true}')
            return transport.identity(path)
        def runner(*args):
            nonlocal started
            started=True
            return dict(exit_code=0,error=None,wall_seconds=0)
        with tempfile.TemporaryDirectory() as d:
            try:
                os.chdir(d)
                with contextlib.ExitStack() as stack:
                    stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                    stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
                    stack.enter_context(patch.object(runtime,"materialize",return_value={}))
                    stack.enter_context(patch.object(runtime,"metadata_readback",return_value=dict(passed=True)))
                    stack.enter_context(patch.object(runtime,"download",side_effect=write_download))
                    stack.enter_context(patch.object(runtime,"prerequisite",side_effect=write_audit))
                    stack.enter_context(patch.object(runtime,"run_frozen",side_effect=runner))
                    stack.enter_context(patch.object(Path,"iterdir",read_directory))
                    self.assertEqual(runtime.main(config,"synthetic"),1)
                status=json.loads(Path("execution_status.json").read_text())
                self.assertTrue(status["hold_runtime"])
                self.assertTrue(status["identity_failure_originals_need_preservation"])
                self.assertEqual(status["phase"],"source_or_input_identity_failed_hold_runtime")
                self.assertTrue(status["artifact_archive_complete"])
                self.assertIn("post-run directory failure",Path("runner_stderr.txt").read_text())
            finally:os.chdir(before)

    def test_no_scientific_dependency_imported(self):
        for name in ("torch","numpy","scipy"):self.assertNotIn(name,sys.modules)

    def test_contradictory_delivery_receipt_rejected(self):
        files,config=fixture()
        raw=archive_bytes(files)
        original=dict(archive=dict(validation.identity(raw),members=len(files)+1,crc_passed=True),
            completed=True,scientific_passed=True,artifact_cap_bytes=33554432,
            within_cap=True,original_archive_preserved=True)
        for key,value in (("completed",False),("scientific_passed",False),
                          ("within_cap",False),("artifact_cap_bytes",1),
                          ("original_archive_preserved",False)):
            changed=dict(original);changed[key]=value
            with self.assertRaises(ValueError):validation.completed_science(raw,changed,config)

    def test_after_identity_detects_mutation_and_rejects_symlink_read(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"source.py";p.write_bytes(b"before")
            before=transport.identity_snapshot(root,["source.py"])
            p.write_bytes(b"after")
            self.assertNotEqual(before,transport.identity_snapshot(root,["source.py"]))
            link=root/"linked.py";link.symlink_to(p)
            self.assertEqual(transport.identity_snapshot(root,["linked.py"])["linked.py"],
                             dict(error="not_a_regular_file_or_missing"))


if __name__=="__main__":
    unittest.main(verbosity=2)
