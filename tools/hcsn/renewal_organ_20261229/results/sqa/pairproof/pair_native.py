"""Absolute HIA reproduction of the parent, accepted cross-head edit and runner-up."""
from pathlib import Path
import json,sys,tempfile,subprocess
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pair_launch import read,need,sha,G6,INPUT
FILES={'typed_replay.py':'7f67e4072030f210b4f290ad2a092e902304e30b1ee721f9752e5114d173de36',
       'typed_host.cjs':'69024a3e42ab25e3830bb54d9ea47b277e8602722ef28b94da91285101b588c2',
       'typed_kernel.py':'e3cd1e9ee0362dbaa6a9b56daac4ac6302d4183bb317978b9a660046c715ab03'}
BASE='26c52c80148bfa7d1bc32c127be07b034943dcae60b02d8c40f0157e69153341'
FIRST='b7e78220f14b4290a188bcec4bbfd7988922eca4f4d47bfa1f02c370bd6178d9'
OLD='650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'
def rerun(deps,src,regen,prefix,weights,path,trial,edits,expected):
    import typed_replay as tr
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        td=Path(tmp);tr.prepare(td,src,regen,prefix)
        sys.path.insert(0,str(td))
        from prefix9 import Prefix9
        lane=Prefix9(deps,td,td)
        w=json.loads(read(weights,G6))['weights']
        extra=json.loads(subprocess.check_output(['node','-e','console.log(JSON.stringify(require(process.argv[1]).W))',td/'sheet_types.cjs']))
        expectedW={k:v[:] for k,v in extra.items()}
        for k,i,d in edits:extra[k][i]+=d
        w.update(extra)
        api={};models={}
        for k in tr.FUNCS:api[k],models[k]=tr.build(deps,td,k,w)
        models['prefix9']=lane.build
        bank={k:[] for k in w}
        for m in range(4096):
            for k,x in zip(tr.NAMES,tr.value(api['typedbank'],m),strict=True):
                need(x==sum(v for i,v in enumerate(w[k])if m>>i&1),'bank')
                bank[k].append(x)
        (td/'bank.json').write_text(json.dumps(dict(w=w,bank=bank)))
        s=(td/'typed_host.cjs').read_text()
        anchor=" check(Object.keys(frozen.W).every(k=>J(frozen.W[k])===J(w[k])),'typed weights')"
        need(s.count(anchor)==1,'weights')
        s=s.replace(anchor," for(const [k,i,d]of "+json.dumps(edits)+")frozen.W[k][i]+=d\n"+anchor)
        (td/'typed_host.cjs').write_text(s)
        call=Counter(typedbank=4096)
        child=subprocess.Popen(['node',td/'typed_host.cjs',path,'hcsn'],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        output=None
        try:
            for line in child.stdout:
                kind,*x=json.loads(line)
                if kind=='done':
                    output=x[0];break
                if kind=='start':
                    n,m=x;step=0;memory=[256]*(n+m)
                    reply=bytes(n+m).hex()
                elif kind=='write':
                    s,=x;step+=1;result=[]
                    for i,b in enumerate(map(int,s)):
                        role=int(i<n)
                        z=(17*step+23*i+call['typedrow'])%81
                        noise=tuple((z//(3**j))%3-1 for j in range(4))
                        target=int(not(1+i%3<=step<=3+i%3))
                        memory[i],v,_,_=lane.update(role,memory[i],b,noise,target)
                        result.append(v<<(7-role));call['prefix9']+=1
                    reply=bytes(result).hex()
                else:
                    k='typed'+kind;call[k]+=1
                    reply=tr.value(api[k],*x)
                    if k=='typedrow':
                        call['typedfilter']+=1
                        reply=(*reply,*tr.value(api['typedfilter'],*x,reply[0],reply[5]))
                child.stdin.write(json.dumps(reply,separators=(',',':'))+'\n');child.stdin.flush()
            need(child.wait()==0 and output,'child')
        finally:
            if child.poll()is None:child.kill();child.wait()
        need(output['g6']==OLD and output['stats']['turns']==12276 and call['prefix9']==240441,'trajectory')
        if expected:need(output['train']==expected,'actor SHA')
        for k,i,d in reversed(edits):extra[k][i]-=d
        need(extra==expectedW,'inverse')
        return dict(tag=trial,steps=edits,sha256=output['train'],previous_commit=expected is not None,
          checks=output['stats'],counts=call,source={k:v['source']for k,v in models.items()},
          elf={k:v['elf']for k,v in models.items()})
def run(deps,typed,src,regen,prefix,weights,path):
    for k,h in FILES.items():read(typed/k,h)
    sys.path.insert(0,str(typed))
    read(path,INPUT)
    reports=[]
    for tag,edits,expected in [('base',[],BASE),('6492',[('owner',9,4),('use',6,-4)],FIRST),
                                ('6517',[('owner',9,4),('anchor',6,4)],None)]:
        reports.append(rerun(deps,src,regen,prefix,weights,path,tag,[('what',4,-4),*edits],expected))
    return dict(arms=reports,files=FILES)
if __name__=='__main__':
    need(len(sys.argv)==8,'DEPS TYPED SRC REGEN PREFIX G6 INPUT')
    print(json.dumps(run(*map(lambda q:Path(q).resolve(),sys.argv[1:])),separators=(',',':'),sort_keys=True))
