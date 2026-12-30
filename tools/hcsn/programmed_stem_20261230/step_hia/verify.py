"""Independent closed-interval certificate for these four straight-line HIA listings."""
from pathlib import Path
from hashlib import sha256
import json

ROOT=Path(__file__).resolve().parent
TOP=(1<<32)-1
PANELS={'REPLAY':'86159c9803e8c766ae7f159cad425d30ce70b2395e11f3b44cc9ecd8cfc0d149',
        'FRESH':'f99213cc86c3e00328e69f63b8ee35bd2a2f5757676171db00e0c4b9de2532aa'}

def need(v):
    if not v:raise ValueError('proof failed')

def read(f,digest):
    b=f.read_bytes()
    need(sha256(b).hexdigest()==digest)
    return json.loads(b)

def result(program,m):
    f,=program['functions']
    block,=f['blocks']
    env={'m':m}
    types={'m':'u32'}
    need(f['params']==block['params']==[{'name':'m','type':'u32'}])
    need(f['entry']==block['id'] and f['returns']==['u32'] and f['name']=='consensus')
    need(f['effects']==['trap'] and program['schema']=='hepta.hia.program.v8')
    for row in block['ops']:
        op=row['op']
        out,=row['out']
        label=out['name']
        need(label not in env)
        t='bool' if op=='compare.eq' else 'u32'
        need(out['type']==t)
        args=[env[v] for v in row['args']]
        kinds=[types[v] for v in row['args']]
        if op=='const':
            n=row['attrs']['value']
            need(not args and type(n)==int)
            v=(n,n)
        else:
            need(row['attrs']=={})
            if op=='select':
                need(kinds==['bool','u32','u32'])
                b,x,y=args
                v=x if b[0] else y if not b[1] else (min(x[0],y[0]),max(x[1],y[1]))
            else:
                need(kinds==['u32','u32'])
                (lo,hi),(a,b)=args
                if op=='bit.and':
                    v=(lo&a,lo&a) if lo==hi and a==b else (0,min(hi,b))
                elif op=='compare.eq':
                    v=(1,1) if lo==hi==a==b else (0,0) if hi<a or b<lo else (0,1)
                elif op=='int.sub.checked':
                    need(lo>=b)  # eager evaluation, including values unused by a later select
                    v=(lo-b,hi-a)
                else:raise ValueError(op)
        need(0<=v[0]<=v[1]<=(1 if t=='bool' else TOP))
        env[label]=v
        types[label]=t
    term=block['term']
    k,=term['values']
    need(term['op']=='ret' and types[k]=='u32')
    return env[k]

def run():
    native=json.loads((ROOT/'NATIVE.json').read_bytes())
    inputs={k:read(ROOT/(k+'.json'),h) for k,h in native['inputs'].items()}
    src=json.dumps(inputs['base'])
    need(src.count('"carry8"')==2 and '"result"' not in src)
    need(json.loads(src.replace('"carry8"','"result"'))==inputs['boundref'])
    programs=[inputs[k] for k in ('base','fast','suffix','boundref')]
    cases=inputs['workload']['cases']
    need(len(cases)==512)
    lookup=[]
    for m,c in enumerate(cases):
        gold=m if m.bit_count()==1 else 0
        need(c==dict(function='consensus',arguments=[m],expected=dict(status='returned',values=[gold])))
        for p in programs:need(result(p,(m,m))==(gold,gold))
        lookup.append(gold)
    for p in programs:need(result(p,(512,TOP))==(0,0))
    need([v for v in lookup if v]==[1<<n for n in range(9)])
    need(set(native['runs'])=={'baseline','candidate'})
    claims=native['receipts']
    need(claims['binding-core-1']['checks']['behavior_equivalence']=='proved')
    need(claims['binding-core-1']['candidate']==claims['core-1']['candidate'])
    for name,run in native['runs'].items():
        need(run['completed_cases']==len(cases)==run['observations'])
        need(run['measured_calls']==len(cases)*inputs['workload']['repetitions'])
        need(run['mismatched']==0 and run['outputs']==sha256(json.dumps(lookup,separators=(',',':')).encode()).hexdigest())
    panels={}
    for name,digest in PANELS.items():
        d=read(ROOT.parent/'step_repair'/(name+'.json'),digest)
        all_masks=unique=correct=wrong=budget=0
        for part in d['results']:
            counts={int(k):v for k,v in part['masks'].items()}
            need(all(0<=m<512 and type(v)==int and v>0 for m,v in counts.items()))
            n=sum(v for m,v in counts.items() if lookup[m])
            arm=part['arms']['unanimous']
            need(n==arm['new_correct']+arm['new_wrong']==part['activity'].get('local_writes',0))
            need(part['activity'].get('budget',0)==counts.get(0,0))
            all_masks+=sum(counts.values())
            unique+=n
            budget+=counts.get(0,0)
            correct+=arm['new_correct']
            wrong+=arm['new_wrong']
        panels[name]=dict(masks=all_masks,single=unique,added_correct=correct,added_wrong=wrong,budget=budget)
    need(sum(v['masks'] for v in panels.values())==int(inputs['cost']['expected_invocations']))
    return dict(programs=len(programs),partitions=513,covered_u32=TOP+1,panels=panels,
                proof='intervals over pinned scalar source, not a machine-code verifier',
                digest_sha256=sha256((ROOT/'NATIVE.json').read_bytes()).hexdigest())

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
