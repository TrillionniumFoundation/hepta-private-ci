"""Numerical contracts only. Never reads labels or other splits."""
from pathlib import Path
from collections import Counter
import subprocess,json,tempfile,sys,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from typed_kernel import COMPILER,NAMES,FUNCS,sha,need,build
PINS={
'sheet_types.cjs':'2b00c6f80455c36d83adb56c330909d4af21c2583197c1635764f0961d2d5bb7',
'prefix9.py':'ac70d69679881938226b12dba968dc09dbbb9d978d845224f8bd9cfbb39e5efd',
'slot_clock.py':'3e9df54667ed5f1ab35c30f23b79a172d5cf09d25253e361bd023a91e604f7b9',
'slotstep.py':'7acd2ec8acd1254a58f39a54bebee25dc033ccceb359d6e4c3df1f591973b826',

'row_clock.cjs':'1e983a73d09cb3b277fb8ff9a118052e165923d686018ccf2dec378141616aa1',
'row_clock_test.cjs':'9d62d54ba8d56ee03ec748f0f42fa7a8603191ffb4a8e7f3a4af4c85346a8c09',
'sheet_drive.cjs':'180c02238816584860c74dd5bb10689cb7ccc8db1448fc85614a83d6a0e4e662',
'sheet_parse.cjs':'40aaa8fcae19df3a9de9024fdc591450d5fce420b216b27e02577a76e291737b',
'sheet_terms.cjs':'e26c7fe40159a9e765a1fa4c6a4295e6479ecce8b3c7ebb53ca2dcb8a04c8093',
'sheet_model.cjs':'1d9f5dddfeff7beba8b5d788b18ce478b7ce97cc8a247d98b125b190bf5f447a',
'row_regen.py':'52852a6b4d99ec89791c82c6199de47f86eeb522e9e8e2d5cd412f90ebe2b29a',
'row_regen_native.py':'0a98e1a2a7087d1ddc565be56578f868aea65ebaa5e985df8f3e07e1abbc8918'}
INPUT='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
G6='cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf'
TYPED='256eb57915b3d3c85ba51d61adf32b5c372ed8c9e5991aa6969053b775995d5d'
OLD='650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'
NEW='dc5ebf22e3fc60f5931369fc0d946fc71c7f1a8804c2773cf42d92ed910ac144'
GRADES='de1d67aac5dded18291a996d9fd48b27091e71c5f409765b82b673a8861a65be'
def read(p,h):
    raw=p.read_bytes()
    need(sha(raw)==h,p.name)
    return raw
def prepare(td,src,regen,prefix):
    for k,h in PINS.items():
        data=read((src if k.endswith('.cjs')else regen if k.startswith('row_regen')else prefix)/k,h)
        if k in ('sheet_drive.cjs','sheet_types.cjs'):
            line=b"const {materialize}=require('../openpi/child_openpi.cjs')"
            need(data.count(line)==1,'native adapter')
            data=data.replace(line,b"const materialize=()=>{throw Error('unused')}")
        (td/k).write_bytes(data)
    (td/'typed_host.cjs').write_bytes((HERE/'typed_host.cjs').read_bytes())
    (td/'row_clock.json').write_bytes(subprocess.check_output(['node','-e','console.log(JSON.stringify(require(process.argv[1]).test()))',td/'row_clock_test.cjs']))
def value(f,*args):
    v=f(*args);need(v[-1]==0,'invalid contract')
    return v[:-1]
def bench(deps,src,regen,prefix,path,prior,variant):
    with tempfile.TemporaryDirectory(dir=HERE)as root:
        td=Path(root)
        prepare(td,src,regen,prefix)
        sys.path.insert(0,str(td))
        from prefix9 import Prefix9
        lane=Prefix9(deps,td,td)
        w={**json.loads(read(prior,G6))['weights'],**json.loads(read(variant/'typed_weights.json',TYPED))['weights']}
        api={};builds={}
        for k in FUNCS:api[k],builds[k]=build(deps,td,k,w)
        builds['prefix9']=lane.build
        bank={k:[]for k in w}
        for i in range(4096):
            got=value(api['typedbank'],i)
            for k,v in zip(NAMES,got,strict=True):
                need(sum(x for j,x in enumerate(w[k])if i>>j&1)==v,'dot')
                bank[k].append(v)
        (td/'bank.json').write_text(json.dumps(dict(w=w,bank=bank)))
        need(sha(path.read_bytes())==INPUT,'TRAIN')
        def run(mode,expected):
            child=subprocess.Popen(['node',td/'typed_host.cjs',path,mode],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            def reply(y):child.stdin.write(json.dumps(y,separators=(',',':'))+'\n');child.stdin.flush()
            counts=Counter();extra=Counter();obs={}
            changed={k:Counter()for k in ('omit_peers','omit_recovery','omit_prior')}
            try:
                for line in child.stdout:
                    tag,*x=json.loads(line)
                    if tag=='done':obs=x[0];break
                    if tag=='start':
                        n,m=x;step=0
                        need(1<=n<=30 and 1<=m<=10,'shape')
                        memory=[256]*(n+m)
                        reply(bytes(n+m).hex());continue
                    if tag=='write':
                        s,=x;step+=1;z=[]
                        need(len(s)==len(memory),'selections')
                        for i,b in enumerate(map(int,s)):
                            r=int(i<n)
                            err=(i+step*7+counts['typedrow'])%81
                            noise=tuple((err//(3**j))%3-1 for j in range(4))
                            target=int(not(1+i%3<=step<=3+i%3))
                            state,v,k,h=lane.update(r,memory[i],b,noise,target)
                            memory[i]=state;z.append(v<<(7-r))
                            counts['prefix9']+=1
                        reply(bytes(z).hex());continue
                    f='typed'+tag
                    need(f in FUNCS and f!='typedbank','command')
                    counts[f]+=1
                    v=value(api[f],*x)
                    if tag=='row':
                        q=value(api['typedfilter'],*x,v[0],v[5])
                        counts['typedfilter']+=1
                        for label,condition in [('omit_peers',v[7]),('omit_recovery',v[8]),('omit_prior',x[2])]:
                            if not condition:continue
                            delta=changed[label];delta['eligible']+=1
                            if label=='omit_prior':
                                data=x.copy();data[2]=0
                                alt=value(api[f],*data)
                                extra['typedrow']+=1
                                mask=alt[5]
                            else:
                                mask=v[4]
                            altq=value(api['typedfilter'],*x,v[0],mask)
                            extra['typedfilter']+=1
                            delta['before_filter']+=int(mask!=v[5])
                            delta['after_filter']+=int(altq[0]!=q[0])
                            delta['final']+=int(altq[1]!=q[1])
                            delta['rows_added_by_native']+=(q[1]&~altq[1]).bit_count()
                            delta['rows_removed_by_native']+=(altq[1]&~q[1]).bit_count()
                        v=(*v,*q)
                    reply(v)
                need(child.wait()==0 and obs,'child')
            finally:
                if child.poll()is None:child.kill();child.wait()
            if mode=='recovery':
                need(changed['omit_recovery']['final']==1,'synthetic recover')
                need(obs['stats']['turns']==2 and counts['prefix9']==16,'synthetic size')
            else:
                need(obs['train']==expected and obs['g6']==OLD,'frozen predictions')
                need(obs['sessions']==4257 and obs['stats']['turns']==12276 and counts['prefix9']==240441,'counts')
                need(all(counts[k]==12276 for k in FUNCS[1:]),'invocation totals')
            return dict(counts=obs,calls=counts,extra_calls=extra,interventions=changed)
        arms={'typed':run('hcsn',NEW),
              'typed_prev':run('previous','7466be3bf7604689c2471e4014095e6e972e8243bd4679463692bc59ce97b5d7'),
              'typed_static':run('static','336be5ea456db38affabfb9d397cfb5659ec4be9e7155a5c3e7148861b9dccea')}
        witness=run('recovery',None)
        # Only after the independent run read prediction bytes and published aggregate hash.
        read(variant/'typed.jsonl',NEW)
        grade=json.loads(read(variant/'scores.json',GRADES))
        need(grade['typed']['hash']==NEW and grade['g6']['hash']==OLD,'published hashes')
        need(all(grade[k]['hash']==v['counts']['train'] for k,v in arms.items()),'controls')
        return dict(bank_calls=4096,source=PINS,weights=[G6,TYPED],input=INPUT,compiler=COMPILER,builds=builds,arms=arms,synthetic_recovery=witness,
                    grade_sha=GRADES,linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
if __name__=='__main__':
    need(len(sys.argv)==8,'DEPS SRC REGEN PREFIX INPUT G6 VARIANT')
    print(json.dumps(bench(*map(lambda k:Path(k).resolve(),sys.argv[1:])),sort_keys=True,separators=(',',':')))
