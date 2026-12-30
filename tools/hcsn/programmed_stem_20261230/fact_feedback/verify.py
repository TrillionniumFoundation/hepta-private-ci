"""Independent readout and temporal verification from immutable answer/abstain entries."""
import sys,json,hashlib,zlib,base64,random,struct
from pathlib import Path
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
def signs(model):
    raw=zlib.decompress(base64.b64decode(model['zlib_f32'],validate=True))
    assert len(raw)==8192 and hashlib.sha256(raw).hexdigest()==model['sha256']
    return {i for i,x in enumerate(struct.unpack('<2048f',raw)) if x>0}
def ingest(p):
    b=p.read_bytes()
    return [[(i*128+j,r) for i,j,r in group] for group in json.loads(b)],hashlib.sha256(b).hexdigest()
def decision(parent,records,m):
    # Sort outcomes per address into a run. One group contributes at most one unit of support.
    active=parent.copy()
    for a,evidence in records.items():
        n=len({step for step,_ in evidence})
        yes=sum(y for _,y in evidence)
        no=len(evidence)-yes
        if m=='value':
            if yes==4*no:continue
            take=yes>4*no
        elif m=='preserve':take=bool(yes)
        else:
            if n<(1 if m=='single' else 3) or (yes and no):continue
            if m=='live' and yes:continue
            take=not no
        if take:active.add(a)
        else:active.discard(a)
    return active
def measure(log,active,parent):
    rows=[(int(a in active),int(a in parent),y) for group in log for a,y in group]
    c=Counter(rows)
    g=c[1,0,1]+c[1,1,1]
    b=c[1,0,0]+c[1,1,0]
    return dict(correct=g,wrong=b,quiet=len(rows)-g-b,utility=g-4*b,gained=c[1,0,1],
        lost=c[0,1,1],new_wrong=c[1,0,0],avoided=c[0,1,0])
def test(history,later,parent,method,saved):
    active=parent
    records=defaultdict(list)
    timeline=[]
    v=0
    pre=Counter()
    revoked=[]
    backwards=0
    for j in range(0,len(history),128):
        incoming=history[j:j+128]
        pre.update(measure(incoming,active,parent))
        for step,row in enumerate(incoming,j):
            for a,y in row:
                if method!='live' or a in active:records[a].append((step,y))
        new=decision(parent,records,method)
        v+=int(new!=active)
        allrows=history[:j+128]
        old=measure(allrows,active,parent)['utility']
        fresh=measure(allrows,new,parent)['utility']
        timeline.append([len(allrows),v,len(active^new),old,fresh])
        prior=measure(history[:j],new,active)
        backwards+=int(fresh<old)
        revoked.append((prior['lost'],prior['new_wrong']))
        active=new
    assert timeline==saved['timeline'] and dict(pre)==saved['prequential']
    assert saved['recalled']==measure(history,active,parent)
    assert saved['transfer']==measure(later,active,parent)
    assert saved['observed']==sum(map(len,records.values()))
    assert saved['edits']==v and saved['flips']==sum(t[2] for t in timeline)
    return active,dict(down=backwards,prior_correct_removed=sum(v[0] for v in revoked),
           prior_wrong_restored=sum(v[1] for v in revoked),changed=len(active^parent))
def check(src,art,report):
    rows=json.loads(report.read_bytes())
    logs={}
    for tag in ['dev','new']:
        logs[tag],h=ingest(src/(tag+'_ledger.json'))
        assert rows['streams'][tag]==h
    original=json.loads((D.parent/'fact_decision'/'WEIGHTS.json').read_bytes())['heads']['either']
    assert original['sha256']==rows['parent']
    origin=signs(original)
    out={}
    def verify(tag,m,history,later,record,file=None):
        active,summary=test(history,later,origin,m,record)
        assert record['restored']==rows['parent'] and summary['changed']==record['changed']
        if file:
            head=json.loads((art/(file+'.json')).read_bytes())
            assert active==signs(head) and record['head']==head['sha256']
        out[tag]=summary
    a,b=logs['dev'],logs['new']
    for side,first,last in [('forward',a,b),('reverse',b,a)]:
        rows0=rows[side]
        for m in ['confirmed','live','single','preserve','value']:
            verify(side+'_'+m,m,first,last,rows0[m],m if side=='forward' else None)
    c=a+b
    for m,variants in rows['both'].items():
        for k,q in [('forward',c),('backward',c[::-1]),('shuffle',random.Random(40909).sample(c,len(c)))]:
            verify('both_'+m+'_'+k,m,q,[],variants[k],'all_'+m if k=='forward' else None)
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    check(*map(Path,sys.argv[1:]))
