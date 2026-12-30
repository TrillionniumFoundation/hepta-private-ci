"""Independent verification after sealed predictions. Exact route and vote semantics."""
from bridge import *
import importlib.util
_spec=importlib.util.spec_from_file_location('nf_numeric_oracle',NF/'check.py')
old=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(old)
from struct import unpack
def table():
    need(sha(C.PRIOR.read_bytes())==C.SRC)
    t=defaultdict(list)
    for a,r,b in read(C.PRIOR)['COO']:
        need(1<=a<=775 and r in REL and 1<=b<=775)
        t[a,r].append(b)
    out={k:tuple(v) for k,v in t.items()}
    need(len(out)==1354 and sha(C.snapshot(out))==C.NUM)
    return out

def overlay(corpus,t):
    from graph import key,rnum
    edits=read(corpus/'requests.json')
    need(sig(edits)==read(FP/'SEAL.json')['writes'])
    need([tuple(x) for x in edits]==sorted({tuple(x) for x in edits}))
    lex=lexicon()
    rows=defaultdict(set)
    stats=Counter(all_unique=len(edits))
    for src,rel,dst in edits:
        a,b=lex.ids.get(key(src)),lex.ids.get(key(dst))
        r=rnum(rel)
        if not a:stats['source_unavailable']+=1
        elif r not in REL:stats['relation_unavailable']+=1
        else:
            rows[a,r].add(b)
            stats['candidate_triples']+=1
            if not b:stats['target_unavailable']+=1
    keep={}
    changed=set()
    for k,v in rows.items():
        if None in v:
            stats['rows_omitted_unknown_target']+=1
            stats['rows_omitted_retaining_parent']+=int(k in t)
            continue
        keep[k]=tuple(sorted(v))
        stats['rows_accepted']+=1
        stats['new_multis']+=int(len(v)>1)
        if keep[k]!=t.get(k):
            changed.add(k)
            stats['changed_existing' if k in t else 'inserted']+=1
        else:stats['unchanged']+=1
    need(changed and len(keep)+stats['rows_omitted_unknown_target']==len(rows))
    new={**t,**keep}
    stats['cells_changed']=len(changed)
    return new,changed,dict(stats)

def inspect(stream,coords,physical,t,output):
    rows,receipt,meta=output
    need(sha(C.snapshot(t))==meta['sha'])
    raw=b''.join(old.record(t,q,meta['widths']) for q in coords)
    need(sha(raw)==receipt['numeric'])
    need(all(list(unpack('<BH5HBI',raw[i*18:(i+1)*18]))==r for i,r in enumerate(rows)))
    batches=[]
    for i,v in enumerate(receipt['formal']):
        trials=physical[24*i:24*(i+1)]
        expected,votes,route_digest=old.expected_votes(t,trials,meta['widths'])
        need((v['formal'],v['votes_error'],v['drives'])==(expected,votes,route_digest))
        need(v['weights']==receipt['bank'] and v['authority']=='DENY_ALL')
        need(v['steps']==v['role_replays']==v['generic_denials']==98)
        need(v['gate_negative']==6 and v['resource_overruns']==0 and v['neuron_reopens']==2)
        need(v['guard_cases']==8*sum(int(y!=0) for _,y,*_ in expected))
        cost=lambda when:sum(m['bytes'] for m in v[when].values())
        batches.append(dict(steps=98,guards=v['guard_cases'],open=v['nonabstained'],
                            ignored=v['first_pass_ignored'],returned=sum(int(y!=0) for _,y,*_ in expected),
                            start=cost('initial_files'),end=cost('final_files')))
    return dict(bank=receipt['bank'],generation=receipt['age'],parameters=receipt['bytes'],
                coo=meta['sha'],row_widths=meta['widths'],source=meta['shim'],packet=receipt['input'],
                numeric=receipt['numeric'],batches=batches,
                active_projection_bytes=receipt['bytes'],macs=sum(r[-1] for r in rows),
                visits=sum(r[-2] for r in rows),physical_ticks=98*len(batches),
                final_bytes=sum(x['end'] for x in batches),positive_delta=sum(x['end']-x['start'] for x in batches),
                generic_denials=98*len(batches),replay_steps=98*len(batches),reopens=2*len(batches),
                authority='DENY_ALL',actions=0)
