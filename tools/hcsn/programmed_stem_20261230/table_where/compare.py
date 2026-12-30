"""Development and held-out condition extraction. Only two explicitly named splits."""
from collections import Counter
from hashlib import sha256
import io,json,sys,tarfile
import numpy as np
from where import HERE,ENGINE,MODES,Visible,Reader,terms
from finite import Values,synthetic
import evaluate as old

FAMILIES=('headers','visible')
MAIN=('headers_hia48','visible_hia48')


def require(ok):
    if not ok:
        raise ValueError('where comparison mismatch')


def load(split):
    require(split in ('test','dev'))
    raw=old.SOURCE.read_bytes()
    require(len(raw)==26164664 and sha256(raw).hexdigest()==old.PIN)
    names={'data/'+split+'.jsonl','data/'+split+'.tables.jsonl'}
    pieces={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:bz2') as archive:
        for member in archive:
            name=member.name
            if name not in names: continue
            require(name not in pieces and member.isfile() and 0<member.size<=20000000)
            piece=archive.extractfile(member).read()
            require(len(piece)==member.size)
            pieces[name]=piece
    require(set(pieces)==names)
    identities={k:sha256(v).hexdigest() for k,v in pieces.items()}
    return (pieces['data/'+split+'.jsonl'].splitlines(),
            pieces['data/'+split+'.tables.jsonl'].splitlines(),identities)


class Displaced(Visible):
    """Negative control. Preserve every candidate span, rotate its column evidence by one."""
    def __init__(self,index):
        self.index=index
        self.schema=index.schema

    def spans(self,q):
        n=len(self.schema[0])
        for a,b,support in self.index.spans(q):
            yield a,b,{(j+1)%n:v for j,v in support.items()}


def forward(samples,table_lines):
    schemas={}
    for line in table_lines:
        x=json.loads(line)
        require(x['id'] not in schemas)
        schemas[x['id']]=x['header'],x['types']
    del x
    def prompt(raw):
        row=json.loads(raw)
        return row['question'],row['table_id']
    questions=list(map(prompt,samples))
    reader=Reader()
    base={m:[] for m in MODES}
    for q,key in questions:
        try:
            j,d=reader.base.encode(q,*schemas[key])
        except ValueError:
            for m in MODES:base[m].append((-1,-1))
            continue
        for m in MODES:base[m].append((reader.base.read(d,m),j))
    commitments={}
    output={}
    def store(k,z):
        output[k]=z
        commitments[k]=sha256(json.dumps(z,separators=(',',':')).encode()).hexdigest()
    # Both modes are fully scored on question and schema only before any index construction.
    for family in FAMILIES:
        index={}
        if family=='visible':
            for line in table_lines:
                item=json.loads(line)
                index[item['id']]=Visible(*schemas[item['id']],item['rows'])
        for m in MODES:
            predicted=[]
            complete=[]
            for i,(q,key) in enumerate(questions):
                blind=base['hia48'][i]
                visible=index.get(key)
                row=reader.extract(q,*schemas[key],*blind,visible,m)
                predicted.append(row)
                if m in ('no_theta','static'):
                    complete.append(row if base[m][i]==blind else
                        reader.extract(q,*schemas[key],*base[m][i],visible,m))
            store(family+'_'+m,predicted)
            if complete:store(family+'_all_'+m,complete)
    displaced={k:Displaced(v) for k,v in index.items()}
    store('visible_rotated',[reader.extract(q,*schemas[t],*p,displaced[t],'hia48')
                             for (q,t),p in zip(questions,base['hia48'])])
    print('committed',commitments['headers_hia48'],commitments['visible_hia48'],file=sys.stderr,flush=True)
    return reader,schemas,[k for q,k in questions],index,base,output,commitments


def finite(table_lines,ids,y,output,types):
    maps={}
    for line in table_lines:
        t=json.loads(line)
        maps[t['id']]=Values(t['types'],t['rows'])
    gold=Counter()
    totals={k:Counter() for k in MAIN}
    per_op={k:[[0,0,0,0] for _ in range(6)] for k in MAIN}
    for i,(key,g) in enumerate(zip(ids,y)):
        source=maps[key]
        expected,why=source.attempt(g)
        if why is not None:
            gold[why]+=1
            continue
        gold['eligible']+=1
        for k in MAIN:
            counter=totals[k]
            buckets=per_op[k][g[0]]
            buckets[0]+=1
            p=output[k][i]
            target,warn=source.attempt(p)
            if warn is not None:
                counter[warn]+=1
                continue
            counter['both']+=1
            buckets[1]+=1
            equal=target==expected
            exact=old.normalized(p,types[i])==old.normalized(g,types[i])
            counter['value_match']+=equal
            counter['value_match_different_structure']+=equal and not exact
            counter['structure_match_value_mismatch']+=exact and not equal
            buckets[2]+=equal
            buckets[3]+=exact
    return dict(synthetic_checks=synthetic(),gold=gold,arms=totals,by_aggregate=per_op)


def replay(split):
    lock=(HERE/'FROZEN.json').read_bytes()
    for file,expected in json.loads(lock).items():
        require(sha256((HERE/file).read_bytes()).hexdigest()==expected)
    samples,table_lines,identities=load(split)
    reader,schemas,ids,aligned,base,output,commits=forward(samples,table_lines)
    digest=sha256(np.array(base['hia48'],dtype='<i4').tobytes()).hexdigest()
    if split=='test':
        old_report=json.loads((HERE/'TEST.json').read_bytes())
        require(old_report['table_cell_digest']==digest)
        require(all(commits[k]==old_report['commitments'][k] for k in MAIN))
    def target(row):
        s=json.loads(row)['sql']
        return s['agg'],s['sel'],s['conds']
    y=list(map(target,samples))
    types=[schemas[t][1] for t in ids]
    duplicates=[any(len(aligned[t].keys.get(terms(v),{}))>1 for c,o,v in g[2]) for t,g in zip(ids,y)]
    metrics={}
    masks={}
    for label,p in output.items():
        score,mask=old.grade(p,y,types,[s for a,s in base['hia48']],duplicates)
        if split=='test' and label in MAIN:
            require(score==old_report['metrics'][label])
        masks[label]=mask
        metrics[label]=score if label in MAIN else {k:score[k] for k in
                ('condition_exact','full','pair','selected','strict_lower_full','triples')}
    changes={}
    for a in masks:
        b='visible_hia48' if a.startswith('visible') or a=='headers_hia48' else 'headers_hia48'
        if a!=b:
            changes[a+'_to_'+b]=dict(gain=(masks[b]&~masks[a]).sum(axis=1).tolist(),
                                      loss=(masks[a]&~masks[b]).sum(axis=1).tolist())
    original=np.asarray(base['hia48'])
    target_fields=np.asarray([(a,s) for a,s,c in y])
    return dict(schema='hepta.table_where.compare.v1',split=split,development=split=='test',
        n=len(samples),tables_used=len(set(ids)),authority='DENY_ALL',external_actions=0,sql_execution=False,
        source=old.PIN,members=identities,lock_sha256=sha256(lock).hexdigest(),commitments=commits,
        base_digest=digest,base_pair=int((original==target_fields).all(axis=1).sum()),
        base_calls=reader.base.calls,alignment_calls=reader.calls,curves=reader.kernels,metrics=metrics,
        changes=changes,upstream_hia48_matches_f64=bool(np.allclose(np.array(base['hia48']),np.array(base['f64']))),
        arithmetic=finite(table_lines,ids,y,output,types))


if __name__=='__main__':
    require(len(sys.argv)==2 and sys.argv[1] in ('test','dev'))
    print(json.dumps(replay(sys.argv[1]),sort_keys=True,indent=1,allow_nan=False))
