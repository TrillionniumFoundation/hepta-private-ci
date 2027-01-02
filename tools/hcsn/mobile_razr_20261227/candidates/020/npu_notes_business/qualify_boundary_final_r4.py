import pathlib,hashlib,json,zipfile,subprocess,sys,time
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229");C=R/"npu020-business-candidate-r1";O=C/"qualification-final-r4"
J=C/"build-r4/compiled-app.jar";Z=R/"npu020-business-candidate-r1-tests-snapshot-r3.zip"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ref(p):return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def put(p,x):
 with p.open("x") as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
assert sha(J)=="6c3bd9f14d3bcceeded5e7d9821b534abbe960b788bf6f4882ea3727b926b312"
assert sha(Z)=="da942ff81e83c740a51948f93a7449c9480f4a263d4dbad1a5d5194e712c8ae3"
assert not O.exists();O.mkdir()
with zipfile.ZipFile(Z) as z:
 m=json.loads(z.read("TEST-SNAPSHOT.json"))
 assert set(z.namelist())==set(m["files"])|{"TEST-SNAPSHOT.json"}
 for n,h in m["files"].items():
  assert not n.startswith("/") and ".." not in pathlib.PurePosixPath(n).parts
  b=z.read(n);assert hashlib.sha256(b).hexdigest()==h
  p=O/"sources"/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
D=R/"app-candidate013/deps/compiler";A=D/"android.jar"
Q=R/"app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar"
JAVA=R/"app-candidate013/toolchain/jdk/bin/java";JAVAC=JAVA.with_name("javac")
shared=json.loads((C/"build-r4/RESULT.json").read_text())["shared_inputs"]
for f in shared:assert sha(pathlib.Path(f["path"]))==f["sha256"]
DEPS=[pathlib.Path(f["path"]) for f in shared if f["path"].startswith(str(D)+"/") and pathlib.Path(f["path"]).name!="android.jar"]
CP=":".join(map(str,[A,J]+DEPS))
commands=[];reports={}
def run(label,argv):
 put(O/(label+".ARGV.json"),list(map(str,argv)));start=time.monotonic()
 r=subprocess.run(list(map(str,argv)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
 (O/(label+".stdout")).write_bytes(r.stdout);(O/(label+".stderr")).write_bytes(r.stderr)
 commands.append(dict(label=label,returncode=r.returncode,seconds=time.monotonic()-start,stdout=ref(O/(label+".stdout")),stderr=ref(O/(label+".stderr"))))
 return r
normal=O/"normal-classes";hia=O/"hia-classes";normal.mkdir();hia.mkdir()
normal_sources=sorted((O/"sources/tests").rglob("*.java"))
fixture_sources=sorted((O/"sources/tests-hia-fixture").rglob("*.java"))
result=dict(schema="hepta020.actual-class-host-qualification.v1",passed=False,actual_jar=ref(J),test_archive=ref(Z),phone_operations=0,native_operations=0,host_fixtures_are_not_phone_proof=True)
try:
 r=run("normal-javac",[JAVAC,"--release","8","-encoding","UTF-8","-implicit:none","-sourcepath","","-cp",CP,"-d",normal]+normal_sources);assert r.returncode==0,r.stderr.decode()
 r=run("hia-javac",[JAVAC,"--release","8","-encoding","UTF-8","-implicit:none","-sourcepath","","-cp",CP,"-d",hia]+fixture_sources);assert r.returncode==0,r.stderr.decode()
 for label,root,cls in [("config",normal,"NpuBusinessConfigRegression"),("ledger",normal,"NpuBusinessLedgerRegression"),("hia",hia,"NpuBusinessHiaBoundaryRegression")]:
  runtime=":".join(map(str,[root,Q,J]+DEPS+[A]))
  r=run(label,[JAVA,"-Xverify:all","-Xlog:class+load=info:file="+str(O/(label+".classes.log")),"-cp",runtime,"org.trillionnium.hepta.local."+cls,J])
  if r.returncode==0:
   reports[label]=json.loads(r.stdout.decode().strip().splitlines()[-1]);assert reports[label]["passed"] is True
  else:reports[label]=dict(passed=False,returncode=r.returncode,error=r.stderr.decode())
 result["passed"]=all(x["passed"] for x in reports.values()) and len(reports)==3
except Exception as e:result["error"]=str(e)
result["commands"]=commands;result["groups"]=reports
result["passed_checks"]=sum(x.get("checks",0) for x in reports.values() if x["passed"])
put(O/"RESULT.json",result)
print(json.dumps(dict(passed=result["passed"],result=ref(O/"RESULT.json"),groups=reports,error=result.get("error")),sort_keys=True))
sys.exit(0 if result["passed"] else 1)
