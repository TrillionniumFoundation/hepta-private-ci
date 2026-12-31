import pathlib,hashlib,json,subprocess,time,traceback
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229");C=R/"npu020-business-candidate-r1";O=C/"qualification-bytecode-r3";O.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ref(p):return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def save(n,v):
 with (O/n).open("x") as f:json.dump(v,f,indent=2,sort_keys=True);f.write("\n")
source=C/"VerifyNpuBusinessBytecode-r2.java";assert sha(source)=="50985fe1e9e1d44d6024b6350bd9796b4cf283cf040dd19244b96d1d3350f048"
S=O/"VerifyNpuBusinessBytecode.java";S.write_bytes(source.read_bytes());J=C/"build-r4/compiled-app.jar";P=R/"flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar"
assert sha(J)=="6c3bd9f14d3bcceeded5e7d9821b534abbe960b788bf6f4882ea3727b926b312"
assert sha(P)=="1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65"
JAVA=R/"app-candidate013/toolchain/jdk/bin/java";JAVAC=JAVA.with_name("javac")
assert sha(JAVA)=="c561f8faf179d99738edff775993c5363f9d5166778831fef7d362c7936dd70f" and sha(JAVAC)=="2822f40b3921f1e6b3ef873e62c1ed6137077e9c934b2bfd1bed165064424441"
exports=["--add-exports","java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED","--add-exports","java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
T=O/"classes";T.mkdir();commands=[]
def run(n,argv):
 argv=list(map(str,argv));save(n+".ARGV.json",argv);p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90);(O/(n+".stdout")).write_bytes(p.stdout);(O/(n+".stderr")).write_bytes(p.stderr);commands.append(dict(label=n,returncode=p.returncode,stdout=ref(O/(n+".stdout")),stderr=ref(O/(n+".stderr"))));assert p.returncode==0,p.stderr.decode();return p
result=dict(schema="hepta020.actual-adapter-control-flow-verification.v1",passed=False,actual_jar=ref(J),parent_jar=ref(P),verifier=ref(source),phone_operations=0,native_operations=0,uses_canonical_jdk_embedded_asm=True)
try:
 run("javac",[JAVAC,*exports,"-encoding","UTF-8","-d",T,S]);p=run("verify",[JAVA,*exports,"-Xverify:all","-cp",T,"VerifyNpuBusinessBytecode",P,J]);result["verification"]=json.loads(p.stdout.decode().strip().splitlines()[-1]);assert result["verification"]["passed"];result["passed"]=True
except Exception as e:result["error"]=str(e);result["traceback"]=traceback.format_exc()
result["commands"]=commands;save("RESULT.json",result);print(json.dumps(dict(passed=result["passed"],result=ref(O/"RESULT.json"),verification=result.get("verification"),error=result.get("error")),sort_keys=True))
raise SystemExit(0 if result["passed"] else 1)
