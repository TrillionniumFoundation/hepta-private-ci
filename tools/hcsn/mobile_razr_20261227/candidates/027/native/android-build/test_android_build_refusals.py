#!/usr/bin/env python3
"""HOST preflight/refusal tests. Synthetic ELF bytes are never executed or deployed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import types
import unittest
from unittest import mock

BUILDER_GIT="ff2a79b36f66ad92369c70371e16485157147569"
M=None
INPUTS=None

def fixture_elf(needed="libc.so",soname=None,alignment=16384,extra_tags=()):
    soname=M.SONAME if soname is None else soname
    raw=bytearray(0x4400)
    ident=b"\x7fELF"+bytes([2,1,1,0])+bytes(8)
    struct.pack_into("<16sHHIQQQIHHHHHH",raw,0,ident,3,183,1,0,64,0,0,64,56,5,0,0,0)
    strings=b"\0"+needed.encode()+b"\0"+soname.encode()+b"\0"
    soname_offset=len(needed.encode())+2
    tags=[(5,0x4200),(10,len(strings)),(1,1),(14,soname_offset),(30,8),*extra_tags,(0,0)]
    dynamic_size=len(tags)*16
    headers=[
        (1,5,0,0,0,0x200,0x200,alignment),
        (1,6,0x4000,0x4000,0x4000,0x400,0x400,alignment),
        (2,6,0x4000,0x4000,0x4000,dynamic_size,dynamic_size,8),
        (0x6474e552,4,0x4000,0x4000,0x4000,0x400,0x400,1),
        (0x6474e551,6,0,0,0,0,0,16)]
    for i,row in enumerate(headers):struct.pack_into("<IIQQQQQQ",raw,64+56*i,*row)
    for i,row in enumerate(tags):struct.pack_into("<qQ",raw,0x4000+16*i,*row)
    raw[0x4200:0x4200+len(strings)]=strings
    return raw

class RefusalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="daf91a-razr-native-build-tests-",dir="/tmp")
        self.root=Path(self.temp.name)
        self.patch=mock.patch.object(M.subprocess,"Popen",
            side_effect=AssertionError("preflight tests must not start any compiler"))
        self.patch.start()
    def tearDown(self):
        self.patch.stop();self.temp.cleanup()
    def refused(self,call):
        with self.assertRaises((M.Refused,ValueError,FileNotFoundError)):call()
    def test_actual_twenty_frozen_sources(self):
        self.assertEqual(len(M.source_preflight(INPUTS)),20)
    def test_changed_java_declaration_refused(self):
        path=self.root/"Native.java"
        path.write_bytes(INPUTS.native_java.read_bytes()+b"\n")
        args=argparse.Namespace(**vars(INPUTS));args.native_java=path
        self.refused(lambda:M.source_preflight(args))
    def test_changed_baseline_head_header_refused(self):
        folder=self.root/"r4";folder.mkdir()
        for name in M.FROZEN_PINS:shutil.copyfile(INPUTS.r4_source/name,folder/name)
        header=folder/"lsq_model.h"
        old=header.read_bytes();self.assertEqual(old.count(M.HEAD.encode()),1)
        header.write_bytes(old.replace(M.HEAD.encode(),b"0"*64))
        args=argparse.Namespace(**vars(INPUTS));args.r4_source=folder
        self.refused(lambda:M.source_preflight(args))
    def test_changed_parameter_source_refused(self):
        path=self.root/"params.c";raw=INPUTS.parameters.read_bytes()
        path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        args=argparse.Namespace(**vars(INPUTS));args.parameters=path
        self.refused(lambda:M.source_preflight(args))
    def test_original_custom_package_header_exact(self):
        self.assertEqual(hashlib.sha256(M.custom_pins()).hexdigest(),
            "c70774b022948190ef65fa0132541f64daee5afc0e8eb1b32ae61b49da4cabe1")
    def test_added_header_changes_complete_inventory(self):
        (self.root/"a.h").write_bytes(b"header")
        old=M.tree_snapshot(self.root)
        (self.root/"shadow.h").write_bytes(b"header")
        new=M.tree_snapshot(self.root)
        self.assertNotEqual(old["inventory_sha256"],new["inventory_sha256"])
        self.assertEqual(len(new["entries"]),2)
    def test_changed_header_same_size_changes_inventory(self):
        path=self.root/"a.h";path.write_bytes(b"aaaa")
        old=M.tree_snapshot(self.root);path.write_bytes(b"baaa")
        self.assertNotEqual(old,M.tree_snapshot(self.root))
    def test_internal_sdk_symlink_is_recorded(self):
        (self.root/"a.h").write_bytes(b"header");(self.root/"b.h").symlink_to("a.h")
        tree=M.tree_snapshot(self.root)
        self.assertEqual(tree["entries"][1]["kind"],"symlink")
        self.assertEqual(tree["entries"][1]["resolved_relative"],"a.h")
    def test_sdk_symlink_escape_refused(self):
        folder=self.root/"sdk";folder.mkdir()
        (self.root/"outside.h").write_bytes(b"header")
        (folder/"escape.h").symlink_to("../outside.h")
        self.refused(lambda:M.tree_snapshot(folder))
    def test_special_input_file_refused(self):
        os.mkfifo(self.root/"pipe")
        self.refused(lambda:M.tree_snapshot(self.root))
    def test_duplicate_descriptor_key_refused(self):
        self.refused(lambda:M.parse_json(b'{"schema":"first","schema":"second"}'))
    def test_nonfinite_descriptor_refused(self):
        self.refused(lambda:M.parse_json(b'{"value":NaN}'))
    def test_inventory_traversal_refused(self):
        for value in ("../headers/a.h","/headers/a.h","a/../b.h","a//b.h"):
            with self.subTest(value=value):self.refused(lambda:M.valid_relative(value))
    def test_missing_sdk_input_refused_before_tools(self):
        self.refused(lambda:M.known_input_checks({}, {}, self.root/"missing-manifest.json"))
    def test_wrong_historical_manifest_refused_before_tools(self):
        path=self.root/"inputs.json";path.write_bytes(b"{}")
        self.refused(lambda:M.known_input_checks({}, {}, path))
    def test_existing_output_never_overwritten(self):
        sentinel=self.root/"user-file";sentinel.write_bytes(b"retain")
        self.refused(lambda:M.BuildRun(self.root))
        self.assertEqual(sentinel.read_bytes(),b"retain")
    def test_output_inside_input_refused(self):
        original=self.root/"sdk";original.mkdir()
        self.refused(lambda:M.separate_output(original/"new-build",[original]))
    def test_output_ancestor_of_input_refused(self):
        original=self.root/"sdk";original.mkdir()
        self.refused(lambda:M.separate_output(self.root,[original]))
    def test_output_equal_to_input_refused(self):
        self.refused(lambda:M.separate_output(self.root,[self.root]))
    def test_output_sibling_of_input_allowed(self):
        original=self.root/"sdk";original.mkdir()
        expected=self.root/"separate-build"
        self.assertEqual(M.separate_output(expected,[original]),expected.resolve())
    def test_output_symlink_into_input_refused(self):
        original=self.root/"sdk";original.mkdir()
        alias=self.root/"alias";alias.symlink_to(original,target_is_directory=True)
        self.refused(lambda:M.separate_output(alias/"build",[original]))
    def test_no_executable_load_refused(self):
        raw=fixture_elf();struct.pack_into("<I",raw,64+4,4)
        self.refused(lambda:M.shared_elf(raw))
    def synthetic_build_descriptor(self):
        runtime=[]
        for index,(_,name,_,_) in enumerate(M.RUNTIME_PINS):
            parent=self.root/("runtime-"+str(index));parent.mkdir()
            runtime.append({"name":name,"resolved_path":str(parent/name)})
        historical=self.root/"historical";historical.mkdir()
        return {"trees":{},"files":{},"known_pins":{"runtime":runtime,
            "historical_manifest":{"resolved_path":str(historical/"INPUTS.json")}}}
    def synthetic_build_args(self,data,out):
        descriptor=self.root/"synthetic-descriptor.json"
        if not descriptor.exists():descriptor.write_bytes(M.encoded(data))
        return argparse.Namespace(**vars(INPUTS),descriptor=descriptor,
            descriptor_sha256=hashlib.sha256(descriptor.read_bytes()).hexdigest(),out=out)
    def test_build_all_runtime_parents_protected_before_any_tool(self):
        data=self.synthetic_build_descriptor()
        with mock.patch.object(M,"verify_descriptor",return_value={}):
            for item in data["known_pins"]["runtime"]:
                out=Path(item["resolved_path"]).parent/"new-build"
                args=self.synthetic_build_args(data,out)
                self.refused(lambda:M.build(args))
                self.assertFalse(out.exists())
    def test_build_historical_parent_protected_before_any_tool(self):
        data=self.synthetic_build_descriptor()
        out=Path(data["known_pins"]["historical_manifest"]["resolved_path"]).parent/"new-build"
        args=self.synthetic_build_args(data,out)
        with mock.patch.object(M,"verify_descriptor",return_value={}):
            self.refused(lambda:M.build(args))
        self.assertFalse(out.exists())
    def test_recipe_changed_during_descriptor_scan_refused_before_any_tool(self):
        data=self.synthetic_build_descriptor()
        script=self.root/"recipe-entry.py";script.write_bytes(Path(M.__file__).read_bytes())
        original=script.read_bytes();out=self.root/"isolated-output"
        args=self.synthetic_build_args(data,out)
        def changed_scan(_):
            script.write_bytes(original+b"# changed during descriptor scan\n")
            return {}
        with mock.patch.object(M,"__file__",str(script)),mock.patch.object(M,
                "verify_descriptor",side_effect=changed_scan):
            actual=M.build(args)
        report=json.loads((out/"BUILD-RESULT.json").read_text())
        self.assertFalse(actual["passed"])
        self.assertIn("changed after entry snapshot",report["error"])
        self.assertEqual(report["commands"],[])
        self.assertFalse((out/"recipe/build_android_jni.py").exists())
    def test_retained_entry_snapshot_uses_exact_original_bytes(self):
        identity,raw=M.recipe_entry_snapshot()
        run=M.BuildRun(self.root/"retained-snapshot")
        path,saved=run.retained_snapshot(identity,raw,"recipe/build_android_jni.py")
        self.assertEqual(saved,raw)
        self.assertEqual(path.read_bytes(),raw)
        self.assertEqual(run.inputs,[identity])
    def test_synthetic_structural_elf_baseline(self):
        value=M.shared_elf(fixture_elf())
        self.assertTrue(value["all_loads_16k_compatible"])
        self.assertEqual(value["needed"],["libc.so"])
    def test_four_kib_load_refused(self):
        self.refused(lambda:M.shared_elf(fixture_elf(alignment=4096)))
    def test_wrong_architecture_refused(self):
        raw=fixture_elf();struct.pack_into("<H",raw,18,62)
        self.refused(lambda:M.shared_elf(raw))
    def test_executable_entry_refused(self):
        raw=fixture_elf();struct.pack_into("<Q",raw,24,0x100)
        self.refused(lambda:M.shared_elf(raw))
    def test_misaligned_load_refused(self):
        raw=fixture_elf();struct.pack_into("<Q",raw,64+56+16,0x4001)
        self.refused(lambda:M.shared_elf(raw))
    def test_writable_executable_load_refused(self):
        raw=fixture_elf();struct.pack_into("<I",raw,64+4,7)
        self.refused(lambda:M.shared_elf(raw))
    def test_executable_stack_refused(self):
        raw=fixture_elf();struct.pack_into("<I",raw,64+56*4+4,7)
        self.refused(lambda:M.shared_elf(raw))
    def test_program_table_extent_refused(self):
        raw=fixture_elf();struct.pack_into("<Q",raw,32,len(raw))
        self.refused(lambda:M.shared_elf(raw))
    def test_wrong_soname_refused(self):
        self.refused(lambda:M.shared_elf(fixture_elf(soname="libold.so")))
    def test_direct_qnn_dependency_refused(self):
        self.refused(lambda:M.shared_elf(fixture_elf(needed="libQnnHtp.so")))
    def test_host_libc_dependency_refused(self):
        self.refused(lambda:M.shared_elf(fixture_elf(needed="libc.so.6")))
    def test_runpath_refused(self):
        self.refused(lambda:M.shared_elf(fixture_elf(extra_tags=((29,1),))))
    def test_text_relocation_refused(self):
        self.refused(lambda:M.shared_elf(fixture_elf(extra_tags=((22,0),))))
    def test_duplicate_soname_tag_refused(self):
        self.refused(lambda:M.shared_elf(fixture_elf(extra_tags=((14,9),))))
    def test_unterminated_dynamic_table_refused(self):
        raw=fixture_elf();struct.pack_into("<qQ",raw,0x4000+5*16,30,8)
        self.refused(lambda:M.shared_elf(raw))
    def test_jni_descriptor_mutation_refused(self):
        text="\n".join("static native Object "+name+"();\n descriptor: "+value
                       for name,value in M.DESCRIPTORS.items())
        M.verify_java_abi(text,"descriptor: ([DLjava/lang/String;)V")
        bad=text.replace("(JJJ)Ljava/lang/String;","(JJ)Ljava/lang/String;",1)
        self.refused(lambda:M.verify_java_abi(bad,"descriptor: ([DLjava/lang/String;)V"))
    def test_native_dense_constructor_mutation_refused(self):
        text="\n".join("static native Object "+name+"();\n descriptor: "+value
                       for name,value in M.DESCRIPTORS.items())
        self.refused(lambda:M.verify_java_abi(text,"descriptor: ([FLjava/lang/String;)V"))

def main():
    global M,INPUTS
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("builder","native-root","r4-source","parameters","native-java","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    runner_raw=Path(__file__).read_bytes()
    raw=args.builder.read_bytes()
    actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if actual!=BUILDER_GIT:raise RuntimeError("exact reviewed builder Git identity required")
    M=types.ModuleType("reviewed_android_jni_builder")
    M.__file__=str(args.builder.resolve())
    exec(compile(raw,M.__file__,"exec"),M.__dict__)
    INPUTS=argparse.Namespace(native_root=args.native_root,r4_source=args.r4_source,
        parameters=args.parameters,native_java=args.native_java)
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()
            for p,relative,pin,expected in M.source_preflight(INPUTS)}
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(RefusalTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    unchanged=all(hashlib.sha256(Path(path).read_bytes()).hexdigest()==value
                  for path,value in inputs.items())
    unchanged=unchanged and args.builder.read_bytes()==raw and Path(__file__).read_bytes()==runner_raw
    report={"schema":"hepta.htp316.android-build-host-refusal-tests.v1",
        "passed":result.wasSuccessful() and unchanged,"tests_run":result.testsRun,
        "failures":len(result.failures),"errors":len(result.errors),
        "actual_frozen_source_inputs":len(inputs),"original_inputs_unchanged":unchanged,
        "synthetic_elf_metadata_only":True,"synthetic_descriptor_checks_only":True,"compiler_processes_started":0,
        "actual_android_build":False,"actual_sdk_loaded":False,"device_operations":0,
        "app_integration_qualified":False,"builder_git_blob":actual,
        "builder_sha256":hashlib.sha256(raw).hexdigest(),
        "runner_git_blob":hashlib.sha1(b"blob "+str(len(runner_raw)).encode()+b"\0"+runner_raw).hexdigest(),
        "runner_sha256":hashlib.sha256(runner_raw).hexdigest(),"source_inputs_sha256":inputs}
    with args.out.open("x") as stream:json.dump(report,stream,indent=2,sort_keys=True);stream.write("\n")
    print(json.dumps(report,sort_keys=True))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
