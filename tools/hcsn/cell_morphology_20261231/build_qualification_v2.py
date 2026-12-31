"""Build one self-contained stdlib-only qualification runner."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

root=Path(__file__).resolve().parent
base=root.parent/"cell_graph_20261229"/"gain_bounds.py"
raw=base.read_bytes()
blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
if blob!="b17f52334451db7aef60be5869477a8d891fe6c5":
    raise RuntimeError("fixed 8e58696 gain_bounds.py identity changed")
files={p.name:p.read_text() for p in (base,root/"morphology_bounds.py",root/"test_morphology_bounds.py")}
files["run_tests.py"]='''import json, platform, sys, time, unittest
from pathlib import Path
from test_morphology_bounds import MorphologyTests, finite_example, scalar_chain
from morphology_bounds import check_piecewise
start=time.monotonic()
result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MorphologyTests))
report={"schema":"hepta.cell.morphology-qualification.v1","success":result.wasSuccessful(),
 "tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
 "elapsed_seconds":time.monotonic()-start,"python":sys.version,"platform":platform.platform(),
 "fixed_base_commit":"8e58696","scope":"declared comparison systems and finite supplied records","agentd_qualified":False}
if result.wasSuccessful():
 report["asynchronous_split_merge"]=finite_example()
 report["frequent_migration_counterexample"]=check_piecewise(*scalar_chain(1))
 report["dwell_repair"]=check_piecewise(*scalar_chain(2))
Path("result.json").write_text(json.dumps(report,indent=2)+"\\n")
print(json.dumps(report,sort_keys=True))
sys.exit(0 if result.wasSuccessful() else 1)
'''
manifest={name:hashlib.sha256(content.encode()).hexdigest() for name,content in files.items()}
payload=base64.b85encode(zlib.compress(json.dumps(files).encode(),9)).decode()
runner='''#!/usr/bin/env python3
"""Standalone conditional-comparison qualification; bounded to 540 seconds."""
import argparse, base64, hashlib, json, pathlib, subprocess, sys, tempfile, time, zlib
PAYLOAD=__PAYLOAD__
MANIFEST=__MANIFEST__
parser=argparse.ArgumentParser()
parser.add_argument("--out",default="morphology_qualification.json")
cli_args=sys.argv[1:]
if cli_args and not cli_args[0].startswith("-") and pathlib.Path(cli_args[0]).resolve()==pathlib.Path(__file__).resolve():
    cli_args=cli_args[1:]
args=parser.parse_args(cli_args)
start=time.monotonic()
files=json.loads(zlib.decompress(base64.b85decode(PAYLOAD)))
with tempfile.TemporaryDirectory(prefix="hepta_morphology_") as directory:
    root=pathlib.Path(directory)
    for name,content in files.items():
        if pathlib.Path(name).name!=name or hashlib.sha256(content.encode()).hexdigest()!=MANIFEST[name]:
            raise RuntimeError("embedded source identity mismatch")
        (root/name).write_text(content)
    try:
        done=subprocess.run([sys.executable,"run_tests.py"],cwd=root,capture_output=True,text=True,timeout=540)
        print(done.stderr,end="",file=sys.stderr)
        path=root/"result.json"
        report=json.loads(path.read_text()) if path.exists() else {"success":False,"error":"no report","stdout":done.stdout}
        report["exit_code"]=done.returncode
    except subprocess.TimeoutExpired:
        report={"success":False,"error":"qualification timeout","exit_code":124}
    report.update(embedded_source_sha256=MANIFEST,total_elapsed_seconds=time.monotonic()-start,agentd_qualified=False)
    pathlib.Path(args.out).write_text(json.dumps(report,indent=2)+"\\n")
    print(json.dumps(report,sort_keys=True))
    sys.exit(0 if report.get("success") and report["exit_code"]==0 else 1)
'''
runner=runner.replace("__PAYLOAD__",repr(payload)).replace("__MANIFEST__",repr(manifest))
(root/"qualify_colab_v2.py").write_text(runner)
print(json.dumps({"runner":str(root/"qualify_colab_v2.py"),"embedded_source_sha256":manifest}))
