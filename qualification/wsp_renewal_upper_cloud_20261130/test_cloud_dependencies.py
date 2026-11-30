"""Targeted dependency and changed-entry controls; original suites are not rerun."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import resource
import sys
import sysconfig
import tempfile
import time
import types
import unittest
from unittest import mock
import zipfile
import cloud_dependencies as D


HERE=Path(__file__).resolve().parent


@contextlib.contextmanager
def cwd(path):
    original=Path.cwd();os.chdir(path)
    try:yield
    finally:os.chdir(original)


@contextlib.contextmanager
def no_numpy_preload():
    saved={k:v for k,v in sys.modules.items() if k=="numpy" or k.startswith("numpy.")}
    for k in saved:sys.modules.pop(k)
    try:yield
    finally:
        for k in list(sys.modules):
            if k=="numpy" or k.startswith("numpy."):sys.modules.pop(k)
        sys.modules.update(saved)


def wheel(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for name,raw in files:z.writestr(name,raw)
    return out.getvalue()


def manifest(raw):
    p=json.loads((HERE/"WHEELS.json").read_bytes())
    row=dict(soabi=sysconfig.get_config_var("SOABI"),url="https://files.pythonhosted.org/manufactured.whl",
             filename="manufactured.whl",sha256=D.digest(raw))
    p["records"]={sys.implementation.cache_tag:row}
    return p


class Response(io.BytesIO):
    status=200
    def geturl(self):return "https://files.pythonhosted.org/manufactured.whl"


def prepare_fixture(root,raw):
    source=root/"source";source.mkdir()
    (source/"cloud_dependencies.py").write_bytes(Path(D.__file__).read_bytes())
    (source/"WHEELS.json").write_bytes(D.canonical(manifest(raw)))
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",files={n:D.pin((source/n).read_bytes())
        for n in ("cloud_dependencies.py","WHEELS.json")})
    p=D.canonical(protocol);(source/"CLOUD_PROTOCOL.json").write_bytes(p)
    return source,protocol,{"protocol_sha256":D.digest(p)}


class DependencyControls(unittest.TestCase):
    def test_exact_cachetag_soabi_platform_and_nonfree_threaded_admission(self):
        p=json.loads((HERE/"WHEELS.json").read_bytes())
        identity=dict(implementation="cpython",cache_tag="cpython-312",soabi="cpython-312-x86_64-linux-gnu",
                      platform="linux",machine="x86_64",libc=["glibc","2.28"],gil_disabled=False)
        self.assertEqual(D.select(p,identity),p["records"]["cpython-312"])
        for key,value in (("cache_tag","cpython-310"),("soabi","cpython-312t-x86_64-linux-gnu"),
                          ("machine","aarch64"),("libc",["musl","1.2"]),("gil_disabled",True)):
            with self.subTest(key=key),self.assertRaises(ValueError):D.select(p,{**identity,key:value})

    def test_whole_download_hash_cap_and_one_attempt(self):
        raw=b"manufactured public package";p=manifest(raw);row=next(iter(p["records"].values()))
        for fail in (None,"hash","size"):
            with tempfile.TemporaryDirectory() as directory:
                work={};case=copy.deepcopy(p);r=dict(row)
                if fail=="hash":r["sha256"]="0"*64
                if fail=="size":case["maximum_download_bytes"]=1
                with mock.patch.object(D.urllib.request,"urlopen",return_value=Response(raw)) as opened:
                    if fail:
                        with self.assertRaises(ValueError):D.download(r,Path(directory)/"w.whl",case,work,lambda:None)
                    else:self.assertEqual(D.download(r,Path(directory)/"w.whl",case,work,lambda:None),D.pin(raw))
                self.assertEqual(opened.call_count,1);self.assertEqual(work["downloads_attempted"],1)
                self.assertEqual(work["download_bytes_observed"],len(raw))
                self.assertEqual(work.get("whole_wheels_authenticated",0),int(fail is None))

    def test_complete_crc_member_tree_and_unsafe_or_overcap_refusal(self):
        raw=wheel([("numpy/a.py",b"one"),("numpy/core.so",b"two")])
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);p=root/"w";p.write_bytes(raw);work={}
            files,space=D.unpack(p,root/"site",manifest(raw),work,lambda:None)
            self.assertEqual(files,[dict(path=n,**D.pin(b)) for n,b in (("numpy/a.py",b"one"),("numpy/core.so",b"two"))])
            self.assertEqual(space["unpacked_bytes"],6);self.assertEqual(work["members_completed"],2)
        for files in ([("../escape",b"x")],[("same",b"x"),("same",b"y")]):
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory);raw=wheel(files);p=root/"w";p.write_bytes(raw)
                with self.assertRaises(ValueError):D.unpack(p,root/"site",manifest(raw),{},lambda:None)
                self.assertFalse((root/"escape").exists())
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);raw=wheel([("member",b"long")]);p=root/"w";p.write_bytes(raw)
            limits=manifest(raw);limits["maximum_unpacked_bytes"]=1
            with self.assertRaises(ValueError):D.unpack(p,root/"site",limits,{},lambda:None)

    def test_durable_installation_then_unlink_then_receipt_and_real_origin_binding(self):
        extension="numpy/_core/_multiarray_umath."+sysconfig.get_config_var("SOABI")+".so"
        raw=wheel([("numpy/__init__.py",b"# fixture\n"),(extension,b"ELF-fixture")])
        saved_path=list(sys.path)
        try:
            with no_numpy_preload(),tempfile.TemporaryDirectory() as directory,cwd(directory):
                source,protocol,job=prepare_fixture(Path(directory),raw)
                origin=dict(pid=os.getpid(),monotonic=time.monotonic(),cpu_before_staging=D.cpu())
                events=[];original_save=D.save;original_unlink=Path.unlink
                def save(path,data):events.append(path.name);return original_save(path,data)
                def unlink(path,*args,**kwargs):
                    self.assertTrue(Path("dependencies/INSTALLED.json").is_file())
                    events.append("wheel_unlink");return original_unlink(path,*args,**kwargs)
                with mock.patch.object(D.urllib.request,"urlopen",return_value=Response(raw)),mock.patch.object(D,"save",save),mock.patch.object(Path,"unlink",unlink):
                    result=D.prepare(source,job,origin)
                self.assertLess(events.index("INSTALLED.json"),events.index("wheel_unlink"))
                self.assertLess(events.index("wheel_unlink"),events.index("RECEIPT.json"))
                self.assertFalse(Path("dependencies/numpy.whl").exists())
                site=Path("dependencies/site").resolve()
                np=types.SimpleNamespace(__version__="2.3.5",__file__=str(site/"numpy/__init__.py"),
                    _core=types.SimpleNamespace(_multiarray_umath=types.SimpleNamespace(__file__=str(site/extension))))
                with mock.patch.dict(sys.modules,{"numpy":np}):
                    self.assertEqual(D.verify(result,protocol,origin),result["record"])
                    with self.assertRaises(ValueError):D.verify(result,protocol,{**origin,"pid":origin["pid"]+1})
                before=Path("dependencies/RECEIPT.json").read_bytes()
                with self.assertRaises(FileExistsError):D.prepare(source,job,origin)
                self.assertEqual(Path("dependencies/RECEIPT.json").read_bytes(),before)
        finally:sys.path[:]=saved_path

    def test_budget_or_unlink_failure_keeps_original_completed_prefix_without_retry(self):
        extension="numpy/_core/_multiarray_umath."+sysconfig.get_config_var("SOABI")+".so"
        raw=wheel([("numpy/__init__.py",b"x"),(extension,b"y")])
        for failure in ("unpack","unlink"):
            with tempfile.TemporaryDirectory() as directory,cwd(directory):
                source,_,job=prepare_fixture(Path(directory),raw)
                origin=dict(pid=os.getpid(),monotonic=time.monotonic(),cpu_before_staging=D.cpu())
                context=(mock.patch.object(D,"unpack",side_effect=TimeoutError("manufactured budget")) if failure=="unpack"
                         else mock.patch.object(Path,"unlink",side_effect=OSError("manufactured no unlink ACK")))
                with mock.patch.object(D.urllib.request,"urlopen",return_value=Response(raw)) as opened,context:
                    with self.assertRaises((TimeoutError,OSError)):D.prepare(source,job,origin)
                report=json.loads(Path("dependencies/FAILURE.json").read_bytes())
                self.assertEqual(opened.call_count,1);self.assertEqual(report["work"]["whole_wheels_authenticated"],1)
                self.assertTrue(Path("dependencies/numpy.whl").exists());self.assertFalse(Path("dependencies/RECEIPT.json").exists())

    def test_changed_entry_requires_dependency_and_binds_actual_numeric_extension(self):
        import test_cloud_entry as T
        for mismatch in (False,True):
            fixture=T.CloudEntryControls();fixture.setUp()
            old=sys.modules.pop("cloud_dependencies",None)
            try:
                fixture.protocol["dependencies_required"]=True
                fixture.source_codes["cloud_dependencies.py"]="def verify(p,protocol,origin):\n assert p['record']['numpy_extension']['sha256']=='f'*64\n return p['record']\n"
                fixture.source_codes["cloud_numeric.py"]=fixture.source_codes["cloud_numeric.py"].replace(
                    "{'profile':'MANUFACTURED_API_ONLY'}","{'profile':'MANUFACTURED_API_ONLY','numpy_extension_sha256':'"+("e" if mismatch else "f")*64+"'}")
                fixture.seal();origin=dict(pid=os.getpid(),monotonic=time.monotonic(),cpu_before_staging=T.E.cpu())
                limits={resource.RLIMIT_CPU:(480,485),resource.RLIMIT_AS:(2147483648,2147483648),resource.RLIMIT_FSIZE:(134217728,134217728)}
                prep={"record":{"numpy_extension":{"sha256":"f"*64}}}
                with mock.patch.object(T.E.resource,"getrlimit",lambda key:limits[key]):
                    with self.assertRaisesRegex(ValueError,"preparation is required"):T.E.main(fixture.job,fixture.inputs,origin,fixture.source,fixture.output)
                    if mismatch:
                        with self.assertRaisesRegex(ValueError,"prepared wheel"):T.E.main(fixture.job,fixture.inputs,origin,fixture.source,fixture.output,prep)
                        report=json.loads((fixture.output/"MANIFEST.json").read_bytes())
                        self.assertEqual(report["cloud_setup"]["batch_work_prefix"],{})
                    else:
                        result=T.E.main(fixture.job,fixture.inputs,origin,fixture.source,fixture.output,prep)
                        self.assertTrue(result["body_completed"])
                        self.assertEqual(result["outer_work_prefix"]["dependency_verifications_completed"],1)
            finally:
                sys.modules.pop("cloud_dependencies",None)
                if old is not None:sys.modules["cloud_dependencies"]=old
                fixture.tearDown()

    def test_changed_bootstrap_complete_four_code_sizes(self):
        import cloud_assembly as A
        import test_cloud_assembly as T
        report,codes=A.assemble(**T.fixture(),work={})
        self.assertEqual(len(codes),4)
        sizes=[j["code"]["bytes"] for j in report["jobs"]]
        self.assertTrue(all(n<=262144 for n in sizes))
        print("DEPENDENCY_COMPLETE_CODE_SIZES="+json.dumps(sizes))
