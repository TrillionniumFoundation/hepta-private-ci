"""Full reference rollout, then native finite sensitivity re-evaluation."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import subprocess,tempfile,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
def sha(d):return sha256(d).hexdigest()
def need(x,msg):
    if not x:raise ValueError(msg)
def read(p,h):
    x=p.read_bytes();need(sha(x)==h,p.name)
    return x
PINS={'sheet_pair.cjs':'01e08ea8b1a753335fa9deb6ff2766da146bda19ddb556b75f36716d3f026b5d',
'sheet_cross.cjs':'2e5f7296504f057aa672b76e024e71ca9c49fe39f4193fa1320bd0619b6d1d18',
'sheet_guard.cjs':'752b8b547ecaba1c9ecaf3a2f840ce2afbdccde348bb70f9552f5f37c817a72f',
'sheet_types.cjs':'2b00c6f80455c36d83adb56c330909d4af21c2583197c1635764f0961d2d5bb7',

'row_clock.cjs':'1e983a73d09cb3b277fb8ff9a118052e165923d686018ccf2dec378141616aa1',
'row_clock_test.cjs':'9d62d54ba8d56ee03ec748f0f42fa7a8603191ffb4a8e7f3a4af4c85346a8c09',
'sheet_drive.cjs':'180c02238816584860c74dd5bb10689cb7ccc8db1448fc85614a83d6a0e4e662',
'sheet_parse.cjs':'40aaa8fcae19df3a9de9024fdc591450d5fce420b216b27e02577a76e291737b',
'sheet_terms.cjs':'e26c7fe40159a9e765a1fa4c6a4295e6479ecce8b3c7ebb53ca2dcb8a04c8093',
'sheet_model.cjs':'1d9f5dddfeff7beba8b5d788b18ce478b7ce97cc8a247d98b125b190bf5f447a',
}
INPUT='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
G6='cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf'
OBSERVE='bf2059919d0e321fb3a0e026d9488c1a055f3e7bf52011944c73321e99df3672'
def prepare(td,src,guards):
    for k,h in PINS.items():
        x=read(src/k,h)
        if k in ('sheet_pair.cjs','sheet_cross.cjs','sheet_guard.cjs'):continue
        if k in ('sheet_types.cjs','sheet_drive.cjs'):
            line=b"const {materialize}=require('../openpi/child_openpi.cjs')"
            need(x.count(line)==1,'import')
            x=x.replace(line,b"const materialize=()=>{throw Error('unused')}")
        (td/k).write_bytes(x)
    (td/'row_clock.json').write_bytes(subprocess.check_output(['node','-e','console.log(JSON.stringify(require(process.argv[1]).test()))',td/'row_clock_test.cjs']))
    s=read(guards/'guard_features.cjs',OBSERVE).decode()
    left=s[:s.index('const send=')]
    mid=s[s.index('function decide('):s.index(' const data=')]
    mid=mid.replace('function decide(t,p,parent,r,c,ans){','function observe(t,p,parent,r,c){\n let bank,ev')
    mid=mid.replace(" check(J(y)===J(ans),'instrumentation')",'')
    end=""" return {addr,q:ev,ans:y,events,effective:carrier,gates:[gating.slice(0,1),gating.slice(1,2),gating.slice(2)]}
}
module.exports={observe}
"""
    (td/'observe.cjs').write_text(left+mid+end)
    (td/'pair_actor.cjs').write_bytes((HERE/'pair_actor.cjs').read_bytes())
def actor(src,guards,inp,g6,gen,short=False):
    read(inp,INPUT);read(g6,G6)
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        td=Path(d);prepare(td,src,guards)
        if short:
            p=td/'pair_actor.cjs';p.write_text(p.read_text().replace('of examples){','of examples.slice(0,16)){'))
        proc=subprocess.Popen(['node',td/'pair_actor.cjs',inp,g6,str(gen)],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,text=True)
        try:
            for line in proc.stdout:yield json.loads(line)
            need(proc.wait()==0,'actor')
        finally:
            if proc.poll()is None:proc.kill();proc.wait()
if __name__=='__main__':
    for z in actor(*map(lambda s:Path(s).resolve(),sys.argv[1:5]),int(sys.argv[5]),len(sys.argv)>6):
        if z[0]=='done':print(z[1])
