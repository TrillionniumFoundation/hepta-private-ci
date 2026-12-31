"""No reference labels. Exhaustive tagged state tests and optional TRAIN lane replacement."""
from collections import Counter
import sys,subprocess,json,tempfile,itertools
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from slot_clock import need,sha,Progressive
from slotstep import Slot
PINS={
'row_clock.cjs':'1e983a73d09cb3b277fb8ff9a118052e165923d686018ccf2dec378141616aa1',
'row_clock_test.cjs':'9d62d54ba8d56ee03ec748f0f42fa7a8603191ffb4a8e7f3a4af4c85346a8c09',
'sheet_drive.cjs':'180c02238816584860c74dd5bb10689cb7ccc8db1448fc85614a83d6a0e4e662',
'sheet_parse.cjs':'40aaa8fcae19df3a9de9024fdc591450d5fce420b216b27e02577a76e291737b',
'sheet_terms.cjs':'e26c7fe40159a9e765a1fa4c6a4295e6479ecce8b3c7ebb53ca2dcb8a04c8093',
'sheet_model.cjs':'1d9f5dddfeff7beba8b5d788b18ce478b7ce97cc8a247d98b125b190bf5f447a',
'row_regen.py':'52852a6b4d99ec89791c82c6199de47f86eeb522e9e8e2d5cd412f90ebe2b29a',
'row_regen_native.py':'0a98e1a2a7087d1ddc565be56578f868aea65ebaa5e985df8f3e07e1abbc8918'}
INPUT='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
EXPECT={'initial':'b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc',
        'g6':'650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'}
def prepare(td,src,regen):
    for k,h in PINS.items():
        data=((regen if k.endswith('.py')else src)/k).read_bytes()
        need(sha(data)==h,k)
        if k=='sheet_drive.cjs':
            line=b"const {materialize}=require('../openpi/child_openpi.cjs')"
            need(data.count(line)==1,'import')
            data=data.replace(line,b"const materialize=()=>{throw Error('unused')}")
        (td/k).write_bytes(data)
    for k in ('history_witness.cjs','slot_session.cjs'):(td/k).write_bytes((HERE/k).read_bytes())
    raw=subprocess.check_output(['node','-e','console.log(JSON.stringify(require(process.argv[1]).test()))',td/'row_clock_test.cjs'])
    (td/'row_clock.json').write_bytes(raw)
def check(native,split):
    from row_regen import encode
    # Reference is a prefix of the original observable history, with unknown bits excluded.
    def pack(role,k,h,mode):
        r=role+1;v=h>>(8-r)
        if mode==0:return ((0,v,0),v,r,-1)
        if k==8:return ((1,*encode(h)),v,8,h)
        x=(1<<k)+(h>>(8-k))
        return ((1,1+(x>>7),x&127),v,k,-1)
    errors=list(itertools.product((-1,0,1),repeat=4))
    counts=Counter();sizes={}
    for role in (0,1):
        r=1+role
        states={}
        for k in range(r,9):
            for hi in range(1<<k):
                h=hi<<(8-k)
                for mode in ([0,1]if k==r else[1]):
                    st=pack(role,k,h,mode)[0];need(st not in states,'alias')
                    states[st]=k,h
        sizes[['col','row'][role]]={'compact':1<<r,'tagged':len(states)-(1<<r)}
        for mode,x,y in itertools.product(range(2),range(128),range(128)):
            st=(mode,x,y)
            for dest in (0,1):
                raw=native.raw(role,*st,0,0,0,0,0,dest,0)
                if st in states:
                    k,h=states[st];expected=pack(role,k,h,dest)
                    need(native.migrate(role,st,dest)==split.migrate(role,st,dest)==expected,'pack')
                    counts['migrations']+=1
                else:
                    need(raw==(0,0,0,0,0,1),'invalid accepted')
                    counts['invalid_states']+=1
        for st,(k,h) in states.items():
            for b in (0,1):
                nk=min(8,k+1);nh=(h>>1)+(b<<7)
                for target in (0,1):
                    expected=pack(role,nk,nh,target)
                    for err in errors:
                        z=native.update(role,st,b,err,target)
                        need(z==split.update(role,st,b,err,target)==expected,'step')
                        counts['transitions']+=1
        for k in range(1,9):
            for h in range(256):
                v=split.clock(2,role,*encode(h),k,1)
                valid=(k>=r and h%(1<<max(0,7-k))==0)
                need((v[-1]==0)==valid,'internal carry')
                counts['internal_carry_checked']+=1
    for i,(a,b)in enumerate([(0,1),(0,1),(0,127),(0,127),(0,1)]+[(-1,1)]*4+[(0,1),(0,1)]):
        for x in (a-1,b+1,-(1<<63),(1<<63)-1):
            q=[1,1,63,69,0,0,0,0,0,1,1];q[i]=x
            need(native.raw(*q)==(0,0,0,0,0,1),'bad wire')
            counts['invalid_inputs']+=1
    for i in range(4,9):
        q=[1,1,63,69,0,0,0,0,0,1,0];q[i]=1
        need(native.raw(*q)==(0,0,0,0,0,1),'nonempty noop')
        counts['invalid_inputs']+=1
    stale=split.clock(2,0,63,69,8,1)
    honest=native.update(0,(0,0,0),0)
    need(stale[4]==0 and honest[3]==-1,'forged carry witness')
    # Exact boundary for early words and full words after promotion, all complete histories.
    ambiguity={}
    for role in (0,1):
        r=role+1
        visible=[set()for _ in range(9-r)]
        for h in range(1<<(8-r)):
            st=native.migrate(role,(1,*encode(h)),0)[0]
            st,_,_,exact=native.migrate(role,st,1)
            for d in range(9-r):
                visible[d].add(h>>d)
                need(exact==(-1 if d<8-r else 0),'early release')
                if d<8-r:st,_,_,exact=native.update(role,st,0)
        ambiguity[['col','row'][role]]=[len(z)for z in visible]
    return dict(counts=counts,sizes=sizes,ambiguity=ambiguity,
                split_internal_stale_word=stale[4],single_call_honest_word=honest[3])
def actual(td,native,path,dense=False):
    need(sha(path.read_bytes())==INPUT,'train identity')
    stats={}
    p=subprocess.Popen(['node',td/'slot_session.cjs',path],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def reply(msg):p.stdin.write(json.dumps(msg)+'\n');p.stdin.flush()
    try:
        for line in p.stdout:
            rule,*msg=json.loads(line)
            if rule=='arm':
                tag,=msg;counts=Counter();known=Counter();peak=0
            elif rule=='start':
                n,m=msg;t=0
                size=n+m;states=[256 if dense else(1,63,69)]*size
                truth=[0]*size;keep=[8]*size
                reply(bytes(size).hex())
            elif rule=='step':
                bits,=msg;t+=1;out=[];changed=0
                need(len(bits)==size,'shape')
                for i,s in enumerate(map(int,bits)):
                    role=int(i<n);r=role+1
                    # Three cohorts. Each stays compact for exactly three completed turns
                    # if the session continues that far, regaining one bit per future write.
                    target=int(not(1+i%3<=t<=3+i%3))
                    z=(i+17*t+counts['turns']+3)%81
                    error=tuple((z//(3**j))%3-1 for j in range(4))
                    src=int(states[i]>=(1<<r))if dense else states[i][0]
                    states[i],v,k,h=native.update(role,states[i],s,error,target)
                    if src!=target:
                        changed+=1;counts['up'if target else'down']+=1
                    # Shadow used only to assert invariants, never supplied to native.
                    keep[i]=min(8,keep[i]+1)if target else r
                    truth[i]=(truth[i]>>1)+(s<<7)
                    need(v==(truth[i]>>(8-r)) and k==keep[i],'visible')
                    need(h==(truth[i]if k==8 else -1),'maturity')
                    counts['would_be_wrong_if_zero_filled']+=int(truth[i]%(1<<(8-k))!=0)
                    counts['writes']+=1;counts['row'if role else'column']+=1
                    counts['tagged'if target else'compact']+=1
                    counts['storage_bits']+=9 if dense else(14 if target else r)
                    known[k]+=1
                    out.append(v<<(8-r))
                need(changed<=(size+2)//3,'cohort bound')
                peak=max(peak,changed);counts['turns']+=1
                reply(bytes(out).hex())
            elif rule=='finish':
                key,digest,sessions,turns=msg
                need(tag==key and EXPECT[tag]==digest and (sessions,turns)==(4257,12276),'actor')
                need(counts['turns']==turns and counts['writes']==240441,'counts')
                stats[tag]=dict(sha=digest,sessions=sessions,counts=counts,known=known,peak_changes=peak)
            else:
                need(rule=='done' and len(stats)==2,'exit')
                break
        need(p.wait()==0 and len(stats)==2,'child')
    finally:
        if p.poll() is None:p.kill();p.wait()
    return stats
def bench(deps,src,regen,path=None):
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        td=Path(tmp)
        prepare(td,src,regen)
        split=Progressive(deps,td,td);native=Slot(deps,td,td)
        report={'build':native.build,'independent':split.build,'exhaustive':check(native,split),'dependencies':PINS}
        art=subprocess.check_output(['node',td/'history_witness.cjs'])
        need(art==(HERE/'history_witness.json').read_bytes(),'synthetic witness')
        report['synthetic_sha256']=sha(art)
        if path is not None:report.update(train=actual(td,native,path),input_sha256=INPUT)
        return report
if __name__=='__main__':
    need(len(sys.argv)in(4,5),'DEPS SOURCE REGEN [TRAIN_INPUT]')
    print(json.dumps(bench(*[Path(v).resolve()for v in sys.argv[1:]]),sort_keys=True,separators=(',',':')))
