import argparse,pathlib,hashlib,json,zipfile,subprocess,time,traceback
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229");C=R/"npu020-business-candidate-r1"
ap=argparse.ArgumentParser();ap.add_argument("--jar",type=pathlib.Path,required=True);ap.add_argument("--jar-sha",required=True);ap.add_argument("--out",type=pathlib.Path,required=True);a=ap.parse_args();J=a.jar;O=a.out
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ref(p):return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def save(n,v):
 with (O/n).open("x") as f:json.dump(v,f,indent=2,sort_keys=True);f.write("\n")
assert J.is_file() and not J.is_symlink() and sha(J)==a.jar_sha
assert O.parent==C and not O.exists();O.mkdir()
Z=R/"npu020-business-candidate-r1-tests-engine-r1.zip";assert sha(Z)=="7952b71811596e0c633d749d1122e5763eda23e262367f1b870ff1e50c553b49"
W=R/"app-candidate018/source-r1/assets/hcsn/hcsn-razr-edit1.weights.bin";assert sha(W)=="cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced"
shared=json.loads((C/"build-r3/RESULT.json").read_text())["shared_inputs"]
for f in shared:assert sha(pathlib.Path(f["path"]))==f["sha256"]
with zipfile.ZipFile(Z) as z:
 m=json.loads(z.read("TEST-SNAPSHOT.json"));assert set(z.namelist())==set(m["files"])|{"TEST-SNAPSHOT.json"}
 for n,h in m["files"].items():
  assert not n.startswith("/") and ".." not in pathlib.PurePosixPath(n).parts
  b=z.read(n);assert hashlib.sha256(b).hexdigest()==h;p=O/"source"/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
D=R/"app-candidate013/deps/compiler";A=D/"android.jar";Q=R/"app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar"
JAVA=R/"app-candidate013/toolchain/jdk/bin/java";JAVAC=JAVA.with_name("javac");T=O/"classes";T.mkdir()
deps=[pathlib.Path(f["path"]) for f in shared if f["path"].startswith(str(D)+"/") and pathlib.Path(f["path"]).name!="android.jar"]
commands=[]
def run(label,argv):
 argv=list(map(str,argv));save(label+".ARGV.json",argv);began=time.monotonic();v=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
 (O/(label+".stdout")).write_bytes(v.stdout);(O/(label+".stderr")).write_bytes(v.stderr);commands.append(dict(label=label,returncode=v.returncode,seconds=time.monotonic()-began,stdout=ref(O/(label+".stdout")),stderr=ref(O/(label+".stderr"))))
 assert v.returncode==0,v.stderr.decode();return v
result=dict(schema="hepta020.actual-engine-host-lifecycle-qualification.v1",passed=False,actual_jar=ref(J),test_archive=ref(Z),checkpoint=ref(W),phone_operations=0,native_operations=0,fixture_scope="synthetic JNI receipts and post-allocation state; actual production engine and decoder")
try:
 run("javac",[JAVAC,"--release","8","-encoding","UTF-8","-implicit:none","-sourcepath","","-cp",":".join(map(str,[A,J]+deps)),"-d",T]+sorted((O/"source").rglob("*.java")))
 v=run("lifecycle",[JAVA,"-Xverify:all","-Xlog:class+load=info:file="+str(O/"class-load.log"),"-cp",":".join(map(str,[T,Q,J]+deps+[A])),"org.trillionnium.hepta.local.NpuBusinessEngineLifecycleRegression",J,W])
 result["regression"]=json.loads(v.stdout.decode().strip().splitlines()[-1]);assert result["regression"]["passed"]
 result["passed"]=True
except Exception as e:result["error"]=str(e);result["traceback"]=traceback.format_exc()
result["commands"]=commands;save("RESULT.json",result);print(json.dumps(dict(passed=result["passed"],result=ref(O/"RESULT.json"),regression=result.get("regression"),error=result.get("error")),sort_keys=True))
raise SystemExit(0 if result["passed"] else 1)
