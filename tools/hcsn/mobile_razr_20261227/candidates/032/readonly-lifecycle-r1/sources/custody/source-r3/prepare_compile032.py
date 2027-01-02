from pathlib import Path
import hashlib,json,subprocess,traceback
root=Path('/home/qq/hepta-razr-d1b5e200-readonly032-custody-r1')
tool=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013')
actual=Path('/home/qq/hepta-razr-daf91a-20261231/release022/product031-current-history-r1/build-r2/hepta-031-classes.jar')
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,s):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_text()==s
 else:p.write_text(s)
def one(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
first=json.loads((root/'SOURCE-INPUTS.json').read_text())
for row in first['sources']:
 p=row['candidate'];assert pin(Path(p['path']))==p
assert pin(Path(first['new_policy']['path']))==first['new_policy']
rows=[]
for p in sorted((root/'candidate').rglob('*.java')):
 s=p.read_text()
 if p.name=='ExplicitReadOnlyUnlaunchedDisplayCleanup.java':
  s=one(s,'return exact==custody&&proof!=null&&proof==completed&&proof.owner==this;','return exact==custody&&ownsProof(proof);')
  s=one(s,'    boolean releaseAttempted(){return releaseAttempted;}','    boolean ownsProof(Proof proof){return proof!=null&&proof==completed&&proof.owner==this;}\n    boolean releaseAttempted(){return releaseAttempted;}')
 elif p.name=='RetainedProfileCleanupAttempt.java':
  s=one(s,'if(result==null)throw new BrokerProtocol.Refusal("EXPLICIT_UNLAUNCHED_CLEANUP_PROOF_MISSING");','if(result==null||!owner.ownsProof(result))throw new BrokerProtocol.Refusal("EXPLICIT_UNLAUNCHED_CLEANUP_PROOF_MISSING");')
 out=root/'candidate-r2'/p.relative_to(root/'candidate');put(out,s);rows.append({'source':pin(p),'candidate':pin(out)})
put(root/'SOURCE-INPUTS-r2.json',json.dumps({'schema':'hepta.032.explicit-unlaunched-source.v2','parent_source':pin(root/'SOURCE-INPUTS.json'),'actual031':pin(actual),'sources':rows,'change':'bind attempt proof to the exact live owner before publishing success','phone_operations':0},ensure_ascii=False,indent=2)+'\n')
out=root/'compile-r2';out.mkdir(exist_ok=True)
result={'schema':'hepta.032.explicit-unlaunched-compile.v2','passed':False,'commands':[],'phone_operations':0}
try:
 args=[str(tool/'toolchain/jdk/bin/javac'),'-source','8','-target','8','-encoding','UTF-8','-Xlint:-options','-sourcepath','','-classpath',str(actual)+':'+str(tool/'deps/compiler/android.jar'),'-d',str(out/'candidate-classes')]+[str(p) for p in sorted((root/'candidate-r2').rglob('*.java'))]
 p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
 put(out/'compile.stdout',p.stdout.decode());put(out/'compile.stderr',p.stderr.decode())
 result['commands'].append({'argv':args,'exit_code':p.returncode,'stdout':p.stdout.decode(),'stderr':p.stderr.decode()})
 assert p.returncode==0,'compile failed'
 result['passed']=True
except Exception as e:result['error']=str(e);result['traceback']=traceback.format_exc()
put(out/'RESULT.json',json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':result['passed'],'result':pin(out/'RESULT.json'),'source':pin(root/'SOURCE-INPUTS-r2.json'),'error':result.get('error'),'stderr':[x['stderr'] for x in result['commands']]}))
raise SystemExit(0 if result['passed'] else 1)
