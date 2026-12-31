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
PINS={'sheet_guard.cjs':'752b8b547ecaba1c9ecaf3a2f840ce2afbdccde348bb70f9552f5f37c817a72f',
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
SAFE='b6469901b6969024268110cd8f388b096d06987ed3ee2a8efce2ae96f06fd7bc'
GUARD='bd882c0fc4f02e6fa2be3a7d461efe3f6dd83404b1178e40ef0fef5eb877cd0b'
def prepare(td,root):
    for k,h in PINS.items():
        data=read(root/k,h)
        if k=='sheet_guard.cjs':
            # Extract just the frozen signal/push functions with their constants.
            text=data.decode()
            heads=text[text.index('const heads='):text.index('const control=')]
            funcs=text[text.index('function signal'):text.index('function index')]
            (td/'trim.cjs').write_text("const {W,select}=require('./sheet_types.cjs')\n"+heads+funcs+'module.exports={signal,push}\n')
            continue
        if k in ('sheet_types.cjs','sheet_drive.cjs'):
            line=b"const {materialize}=require('../openpi/child_openpi.cjs')"
            need(data.count(line)==1,'import')
            data=data.replace(line,b"const materialize=()=>{throw Error('unused')}")
        (td/k).write_bytes(data)
    (td/'row_clock.json').write_bytes(subprocess.check_output(['node','-e','console.log(JSON.stringify(require(process.argv[1]).test()))',td/'row_clock_test.cjs']))
    (td/'guard_walk.cjs').write_bytes((HERE/'guard_walk.cjs').read_bytes())
def validate(result,safe,guard):
    for path,h in [(safe,SAFE),(guard,GUARD)]:
        controls=json.loads(read(path,h))['options']
        need(len(controls)==len(result['details'])==192,'size')
        for row,(op,stats,digest)in zip(controls,result['details'],strict=True):
            need(op==[row['k'],row['i'],row['d']],'op')
            need(all(stats[k]==row['work'][k]for k in ('calls','history','skip')),'published costs')
    return result
def full(src,inp,g6,safe,guard):
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        td=Path(tmp);prepare(td,src)
        read(inp,INPUT);read(g6,G6)
        data=subprocess.check_output(['node',td/'guard_walk.cjs',inp,g6,'full'])
        return validate(json.loads(data),safe,guard)
if __name__=='__main__':
    need(len(sys.argv)==6,'SRC INPUT G6 SAFE_TRIALS1 GUARD_TRIALS1')
    result=full(*map(lambda x:Path(x).resolve(),sys.argv[1:]))
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
