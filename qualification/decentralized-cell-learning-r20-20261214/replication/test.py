"""New public files, fixed selectors and fixed test tasks. Never log text or identifiers."""
from pathlib import Path
import sys,hashlib,json
from collections import Counter
D=Path(__file__).resolve().parent
I=D.parent/'intent'
sys.path.insert(0,str(I))
from intent import T, GOALS, Suite, M, first, encode, np, fetch, predict, json, tempfile, compiler
from controls import sensors
from edge import BOOK
def sha(b):return hashlib.sha256(b).hexdigest()
def evaluate(tau,hepta):
    s=Suite(tau)
    q=s.groups['test']
    target=np.array([GOALS.index(s.goal(k)) for k in q])
    table=np.array(json.loads((I/'evidence/table.json').read_bytes()))
    full=np.asarray(json.loads((I/'evidence/weights.json').read_bytes()),dtype='<i4')
    new=np.asarray(json.loads((I/'native/sender.json').read_bytes()),dtype='<i4')
    ref=json.loads((I/'native/native.json').read_bytes())
    assert sha(full.tobytes())==json.loads((I/'evidence/results.json').read_bytes())['fit_sha256']
    assert sha(new.tobytes())==ref['sender_sha256']
    old=[set(),set()]
    prev=set()
    for p in M:
        if '/results/' not in p:continue
        for d in json.loads(fetch(tau,p))['simulations']:
            prev.add(d['id'])
            old[int(d['task_id'] in q)].add(encode(first(d['messages'])).tobytes())
    assert len(prev)==1824
    seen=set()
    inputs=[]
    hashes=json.loads((D/'manifest.json').read_bytes())
    for k,(p,h) in enumerate(hashes.items()):
        b=(tau/p).read_bytes()
        assert sha(b)==h
        files=json.loads(b)['simulations']
        assert len(files)==456
        for d in files:
            if d['task_id'] not in q:continue
            assert d['id'] not in seen
            seen.add(d['id'])
            a=first(d['messages'])
            assert bool(a)==('_no-user_' not in p)
            inputs.append((k,q.index(d['task_id']),int(bool(a)),int(d['id'] in prev),encode(a)))
    assert Counter((k,i) for k,i,*_ in inputs)==Counter({(k,i):4 for k in range(6) for i in range(40)})
    f,t,ok,dup,x=map(np.asarray,zip(*inputs))
    y=target[t]
    known=np.array([[int(row.tobytes() in subset) for subset in old] for row in x])
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        dec,h=compiler(hepta,root)(root/'decoder.so',(I/'native/decoder.hia').read_bytes())
        assert h==ref['decoder_sha256']
        cases={}
        a=predict(x,full)
        b=predict(x,new)
        for m,name in enumerate(('original','joint')):
            w=np.asarray([sum(int(v)<<i for i,v in enumerate(sensors(s,k,m)[:-1])) for k in q])
            c=np.asarray([dec(4*int(z)+BOOK[j]) for z,j in zip(w[t],b)])
            assert all(BOOK[i]==BOOK[j] for i,j in zip(b,c))
            methods=dict(given=y,base=a,purged=b,link=c)
            rows={}
            def compute(mask):
                stats=dict(rows=int(sum(mask)),overlap_uuid=int(sum(dup[mask])),accepted=int(sum(ok[mask])),
                    train_input_match=int(sum(known[mask,0])),previous_test_input_match=int(sum(known[mask,1])),
                    unique=len(set(row.tobytes() for row in x[mask])),decisions={})
                for mode,msg in methods.items():
                    u=table[t[mask],m,msg[mask]]
                    z=dict(zip(['success','clean','writes','extra','reads'],map(int,u.sum(0))))
                    z.update(intent=int(sum(y[mask]//2==msg[mask]//2)),joint=int(sum(y[mask]==msg[mask])))
                    stats['decisions'][mode]=z
                return stats
            for k,p in enumerate(hashes):rows[p]=compute(f==k)
            groups={}
            for key,mask in [('visible',ok==1),('no_input_blind_counterfactual',ok==0),
                        ('new_relative_to_train',(ok==1)&(known[:,0]==0)),
                        ('new_relative_to_both',(ok==1)&(known.sum(1)==0))]:
                groups[key]=compute(mask)
            groups['refuse_missing']=dict(refused=int(sum(ok==0)),issued=0,writes=0)
            cases[name]=dict(groups=groups,files=rows)
    return dict(cases=cases,unique_uuids=len(seen),original_inputs=len(prev),shared_test_tasks=len(q),
      pinned={p:sha((I/p).read_bytes())for p in ('native/decoder.hia','native/sender.json',
          'evidence/weights.json','evidence/table.json')})
if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=1))
