"""Exact finite partitions of sanitized in-memory assistant prefixes. No raw rows leave memory."""
from collections import Counter, namedtuple
from pathlib import Path
from hashlib import sha256
import json
import sys

from bridge_q30 import SOURCE_PINS,EXTRA,need

D=Path(__file__).resolve().parent
T=D.parent/'teacher'
SCHEME=json.loads((D/'ALIAS_PLAN.json').read_bytes())
NAMES=SCHEME['chain']+SCHEME['additional']+['unordered_bags','runtime_168']
Row=namedtuple('Row','domain episode target scope keys')


def encoder():
    for filename,pin in {**SOURCE_PINS,**EXTRA}.items():
        need(sha256((T/filename).read_bytes()).hexdigest()==pin,filename)
    sys.path.insert(0,str(T))
    import smallio
    return smallio


class Intern:
    """A short integer represents an equality-checked dictionary key, never a hash alone."""
    def __init__(self):
        self.table={}
    def __call__(self,key):
        return self.table.setdefault(key,len(self.table)+1)


def nonthought_history(t,dm,tables,audit):
    # No inspection of a thought's content, output, or arguments.
    # Assistant text on tool-call messages is excluded for every model.
    visible=rich=0
    for z in t['traj']:
        role=z['role']
        full=None
        if role=='assistant':
            calls=z.get('tool_calls') or []
            if calls:
                need(len(calls)==1,'stored multi-tool step')
                call=calls[0]['function']
                name=call['name']
                if name=='think':
                    audit['excluded_think']+=1
                    continue
                yield rich,visible,name
                event=('call',name)
                args=call.get('arguments')
                if isinstance(args,str):
                    try:args=json.loads(args)
                    except ValueError:audit['undecoded_non_thought_argument']+=1
                argbytes=json.dumps(args,sort_keys=True,ensure_ascii=False,
                                    separators=(',',':'),allow_nan=False).encode()
                full=(*event,argbytes)
            else:
                body=z.get('content')
                if body:yield rich,visible,'reply'
                else:audit['missing_unlabeled_reply']+=1
                event=('reply',body)
        elif role=='tool':
            if z['name']=='think':
                audit['excluded_think_return']+=1
                continue
            event=('tool',z['name'],z.get('content'))
        else:
            need(role in ('user','system'),'unrecognized role')
            event=(role,z.get('content'))
        # Chains interned with exact tuple/string equality, role and sequence preserved.
        visible=tables['visible']((dm,visible,event))
        rich=tables['rich']((dm,rich,full or event))


def project(le):
    groups=json.loads((T/'manifest.json').read_text())['ids']
    partition={p:s for g in groups.values() for s,users in g.items() for p in users}
    intern={name:Intern() for name in NAMES}
    audit=Counter()
    owner={}
    episodes=set()
    storage=[]
    runtime=(D.parent/'runtime_tau'/'PANEL.json').read_bytes()
    need(sha256(runtime).hexdigest()=='6847722e678e4347848decae71fe636f8e5d13973c4b5a13f8166feacba4346b','runtime panel pin')
    panel={tuple(r['projection']):r['id'] for r in json.loads(runtime)}
    need(len(panel)==168 and set(panel.values())==set(range(168)),'runtime panel')
    coll=Counter()
    for dm,te,p,t in le.raw():
        e=(p,te,t['task_id'],t['trial'])
        need(owner.setdefault((dm,e[2]),p)==p and e not in episodes,'nonunique task or record')
        episodes.add(e)
        scope=partition[p]
        if scope=='train':scope='train_first4' if e[3]<4 else 'train_later'
        full=nonthought_history(t,dm,intern,audit)
        for (px,label),(rich,vis,truth) in zip(le.parse(t,dm,coll),full,strict=True):
            need(label==truth,'position alignment')
            back,prev,last,seen,u,n=px
            # Preserve all structural history and raw lengths used before clipping.
            structure=(back,prev,last,seen,len(u),n,len(le.tok(u[-1])) if u else 0)
            h,l=le.structural(px),le.words(px)
            feat=tuple(h.items()),tuple(l.items())
            bag=tuple(sorted(h.items())),tuple(sorted(l.items()))
            runtime_id=panel[(dm,back,prev,last,min(n,2),min(len(seen),5))]
            keys=dict(rich=rich,visible=vis,runtime_168=runtime_id,
                      teacher_prefix=intern['teacher_prefix'](px),
                      structural_full=intern['structural_full'](structure),
                      structural_encoded=intern['structural_encoded'](tuple(h.items())),
                      prehash=intern['prehash'](feat),unordered_bags=intern['unordered_bags'](bag),
                      constant_domain=0)
            storage.append((dm,e,label,scope,keys,px))
    need(not coll['multi'] and coll['missing']==audit['missing_unlabeled_reply']
         and coll['excluded_think']==audit['excluded_think']
         ==audit['excluded_think_return'],'exclusions')
    need(len(episodes)==1980 and len(owner)==165,'source support')
    # Exact design call, retaining a canonical sparse row with explicit zeros removed.
    inputs=le.design([(None,None,None,None,r[-1]) for r in storage]).tocsr()
    inputs.sum_duplicates()
    inputs.sort_indices()
    inputs.eliminate_zeros()
    q24=(inputs*2**24).rint().astype(le.np.int64)
    q24.eliminate_zeros()
    structure=inputs[:,:192]
    need(inputs.shape==(len(storage),768),'design')
    def vector(M,i):
        a,b=M.indptr[i:i+2]
        return (M.indices[a:b].astype('<i4',copy=False).tobytes(),M.data[a:b].tobytes())
    result=[]
    for i,(dm,e,label,scope,keys,px) in enumerate(storage):
        for name,M in (('hashed_float64',inputs),('hashed_q24',q24),('structure_hash192',structure)):
            keys[name]=intern[name](vector(M,i))
        need(set(keys)==set(NAMES),'partition list')
        result.append(Row(dm,e,label,scope,keys))
    # The Q24 test inputs must be exactly the ones in the actual Rust run.
    native=json.loads((D/'RUST_Q30.json').read_text())['domains']
    from rust_replay import encode
    for dm,v in native.items():
        ids=[i for i,r in enumerate(result) if r.scope=='test' and r.domain==dm]
        need(len(ids)==v['rows'],'test coverage')
        for batch in v['batches']:
            a=batch['start']
            obs=[dict(request_id='tau-'+dm+'-'+str(j),
                      features_q24=q24[ids[j]].toarray().ravel().tolist())
                 for j in range(a,a+batch['rows'])]
            raw=encode(dict(schema='hepta.native.masked-cell-head-replay.v1',
                            expected_head_digest=v['head'],observations=obs))
            need(sha256(raw).hexdigest()==batch['observation_sha256'],'native input match')
    need(len({r.keys['runtime_168'] for r in result})==168,'runtime coverage')
    audit.update(dict(episodes=len(episodes),tasks=len(owner),rows=len(result)))
    return result,dict(audit)


def nesting(rows):
    paths=[SCHEME['chain'],['teacher_prefix','structural_full','structural_encoded',
                          'structure_hash192','constant_domain'],
           ['structural_encoded','runtime_168','constant_domain'],['prehash','structural_encoded'],['prehash','unordered_bags'],
           ['hashed_float64','structure_hash192']]
    checks={}
    for path in paths:
        for fine,coarse in zip(path,path[1:]):
            seen={}
            for r in rows:
                key=(r.domain,r.keys[fine])
                need(seen.setdefault(key,r.keys[coarse])==r.keys[coarse],'non-nested '+fine+'->'+coarse)
            checks[fine+'->'+coarse]=True
    check={}
    for r in rows:
        key=(r.domain,r.keys['unordered_bags'])
        check.setdefault(key,set()).add(r.keys['hashed_float64'])
    checks['unordered_bags_split_into_multiple_float_rows']=sum(len(v)>1 for v in check.values())
    return checks


if __name__=='__main__':
    data,info=project(encoder())
    print(info)
    print(nesting(data))
