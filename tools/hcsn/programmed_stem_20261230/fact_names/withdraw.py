"""Retrospective leave-out tests. Reference transaction IDs are used only in this file."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,tempfile
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from assign import direct,sha,pack,Basis,Native,Segment,Weights,Blind,temporal
from acquire import validation,F,detached
import subprocess
from graph import words,key
from score import gold,normalize
from scope import Demand
class Mask:
    def __init__(self,cell,owners):
        self.cell=cell
        self.op=cell.op
        self.owners=owners
        self.g=None
        self.row=None
    def extract(self):return {}
    def trace(self,a):
        full=self.cell.full
        if self.g is not None:full^=1<<self.g
        out={}
        for path,m in self.cell.trace(a).items():
            m&=full
            for x,r,y in path:
                if self.row==(x,r):m&=self.owners.get((x,r,y),0)
            if m:out[path]=m
        return out
def run(raw,src,deps):
    rows=validation((raw/F).read_bytes())
    groups,q=detached(rows)
    base,manual,_,_=direct(q)
    prior=base+manual
    b=Basis(groups,prior=prior)
    lex=b.lex
    ext=lex.encode(manual)[0]
    sets=[]
    owners=defaultdict(int)
    for i,g in enumerate(groups):
        data,skip=lex.encode(g)
        assert skip==0 and len(data)==1
        s=frozenset((*k,v[0]) for k,v in data.items())
        sets.append(s)
        for t in s:owners[t]|=1<<i
    assert len(set(sets))==len(groups)==len(b.all)
    m=json.loads((D/'PROPOSALS.json').read_bytes())
    h=json.loads((D/'DECISIONS.json').read_bytes())
    assert lex.digest==m['lex']
    def read(file,digest):
        data=(src/file).read_bytes()
        assert sha(data)==digest
        return json.loads(data)
    ans=read('direct_answers.json',m['parts']['direct']['answers'])
    acts=read('direct_action.json',h['stream']['direct']['outputs'])['confirmed']
    # The two pinned HIA stacks import different native modules. Keep their paths disjoint.
    bridge="""import sys,json
sys.path.insert(0,sys.argv[1])
from respond import heads,Bank,infer,sha
wb=heads()['confirmed']
print(json.dumps([sha(wb),infer(Bank(0,0,wb)).tolist()]))"""
    digest,bits=json.loads(subprocess.check_output([sys.executable,'-I','-B','-c',bridge,str(D.parent/'fact_time')]))
    assert digest==h['heads']['confirmed']
    policy={(i,j):value for i,part in enumerate(bits) for j,value in enumerate(part)}
    report=defaultdict(Counter)
    blocks=defaultdict(Counter)
    support=Counter()
    roll=[]
    audit=Counter()
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(deps,Path(tmp))
        seg=Segment(deps,Path(tmp))
        cell=Weights(lex,groups,op,seg,prior=prior)
        assert cell.info()['identity']==m['parts']['direct']['world']['identity']
        view=Mask(cell,owners)
        model=Blind(lex,view,temporal())
        def probe(s,g=None,row=None,test=False):
            view.g=g
            view.row=row
            if g is not None:b.all.remove(sets[g])
            if row is not None:v=b.parent.pop(row)
            b.witness.cache_clear()
            p,d=model.respond(s)
            event=b.encode(s,p,d)
            chosen=p['agree'] if event and policy[tuple(event)] else None
            if test:
                # Preserve the vocabulary. Fully rebuild a fresh graph and remap shifted columns.
                left=[i for i in range(len(groups)) if i!=g]
                fresh=Weights(lex,[groups[i] for i in left],op,seg,prior=
                    [t for t in prior if (lex.ids.get(key(t[0])),int(t[1][1:]))!=row])
                for _,_,a in lex.locate(words(s)):
                    reconstructed={p:sum(((z>>j)&1)<<i for j,i in enumerate(left)) for p,z in fresh.trace(a).items()}
                    assert view.trace(a)==reconstructed
                audit['recompiled']+=1
            if g is not None:b.all.add(sets[g])
            if row is not None:b.parent[row]=v
            view.g=view.row=None
            return chosen,[p['agree'],d['winner'],p['flat'],p['field']]
        for j,s in enumerate(q):
            row=rows[j//3]
            right=gold(row)
            g=groups.index(detached([row])[0][0])
            def grade(x):return 'silent' if x is None else 'right' if normalize(x) in right else 'wrong'
            original,log=probe(s)
            assert pack(log)==pack(ans[j]) and original==(ans[j][0] if acts[j] else None)
            status=grade(original)
            blocks[g][status]+=1
            if not original:continue
            path=log[1]
            anchors={a for _,_,a in lex.locate(words(s))}
            allpaths={p:h for a in anchors for p,h in cell.trace(a).items()}
            winner=allpaths[path]
            used=0
            for z in allpaths.values():used|=z
            unrelated=next(i for i in range(len(groups)) if not used&(1<<i))
            off,offlog=probe(s,unrelated)
            assert off==original and log==offlog
            report['unrelated'][status]+=1
            outcomes=[j]
            if winner.bit_count()==1:
                t=winner.bit_length()-1
                support[t]+=int(status=='right')
            def intervention(tag,g=None,edge=None):
                result,_=probe(s,g,edge,sum(report[tag].values()) in (0,7,31,89,200,351,600,903))
                name=grade(result)
                report[tag][status+'_'+name]+=1
                outcomes.append([tag,result])
            intervention('assigned',g)
            if winner.bit_count()==1:intervention('chosen',t)
            addresses=[(a,r) for a,r,z in path if (a,r) in ext and not owners[(a,r,z)]&winner]
            if addresses:intervention('first_written',edge=addresses[0])
            if status=='wrong':
                eligible=[p for p in allpaths if not model.active&~model.demand.support(p)]
                audit['wrong_reachable']+=int(any(normalize(lex.labels[p[-1][2]]) in right for p in eligible))
            roll.append(outcomes)
        assert b.parent==lex.encode(prior)[0] and b.all==set(sets)
        audit.update(checked=len(q),transactions=len(blocks),answered=len(roll),mask_calls=seg.count,
            useful_groups=sum(s['right']>4*s['wrong'] for s in blocks.values()),
            groups_right=sum(s['right']>0 for s in blocks.values()),
            chosen_groups_right=sum(x>0 for x in support.values()),
            top1=sum(x for _,x in support.most_common(1)),top5=sum(x for _,x in support.most_common(5)))
        result=dict(probes=report,total=audit,log=sha(pack(roll)),
            by_transaction=sorted([c['right'],c['wrong'],c['silent']] for c in blocks.values()))
        print(json.dumps(result,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(Path,sys.argv[1:]))
