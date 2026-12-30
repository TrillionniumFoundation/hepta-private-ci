"""Independent integer and event-by-event reference from direct sparse rows."""
from bridge import *
from struct import pack as binary,unpack

def numerical(t,q,widths):
    s,y,path=reference(t,q)
    reads=path[:-1] if s==0 else path
    work=37*sum(widths[(a-1)//128] for a in reads)
    return binary('<BH5HBI',s,y,*path,*([0]*(5-len(path))),len(reads),work)

def expected(t,qs,widths):
    records=[numerical(t,NULL,widths)]
    prev=16
    votes=[[16,0]]
    rows=[]
    for q in qs:
        state,y,_=reference(t,q)
        parts=[((y-1)>>(part*4))&15 if y else 16 for part in range(3)]
        rows.append([state,y,*parts])
        records.extend([numerical(t,q,widths)]*6)
        for part in parts:
            votes.append([part if prev==part else 16,0 if prev==part else 2<<24])
            votes.append([part,0])
            prev=part
    records.append(records[-1])
    votes.append([16,0])
    need(len(votes)==146)
    return rows,votes,sha(b''.join(records))

def verify(t,ordered,physical,arm):
    data,receipt,meta=arm
    need(meta['sha']==sha(C.snapshot(t)))
    raw=b''.join(numerical(t,q,meta['widths']) for q in ordered)
    need(sha(raw)==receipt['numeric'])
    need(all(unpack('<BH5HBI',raw[18*i:18*i+18])==tuple(r) for i,r in enumerate(data)))
    exact=dict(zip(ordered,data,strict=True))
    summaries=[]
    for j,v in enumerate(receipt['formal']):
        qs=physical[24*j:24*j+24]
        rows,votes,digest=expected(t,qs,meta['widths'])
        need((rows,votes,digest)==(v['formal'],v['votes_error'],v['drives']))
        need(all(r[:2]==exact[q][:2] for q,r in zip(qs,rows,strict=True)))
        need(v['authority']=='DENY_ALL' and v['weights']==receipt['bank'] and v['generation']==receipt['age'])
        need(v['steps']==v['generic_denials']==v['role_replays']==146)
        need(v['resource_overruns']==0 and v['gate_negative']==6 and v['neuron_reopens']==2)
        need(v['guard_cases']==8*sum(r[1]>0 for r in rows))
        need(v['nonabstained']==sum(ix<16 for ix,_ in votes))
        need(v['first_pass_ignored']==v['nonabstained']-3*sum(r[1]>0 for r in rows))
        need(v['calibration']['matched']==16 and v['calibration']['other']==273)
        cost=lambda when:sum(m['bytes'] for m in v[when].values())
        summaries.append(dict(start=cost('initial_files'),end=cost('final_files'),
                answered=sum(r[1]>0 for r in rows),guard_cases=v['guard_cases'],ignored=v['first_pass_ignored']))
    return dict(epoch=receipt['age'],parameters=receipt['bytes'],coo=meta['sha'],bank=receipt['bank'],
                numeric=receipt['numeric'],packet=receipt['input'],shard_widths=meta['widths'],
                queries=len(ordered),lookups=sum(r[-2] for r in data),macs=sum(r[-1] for r in data),
                ticks=146*len(summaries),role_replay=146*len(summaries),generic_denials=146*len(summaries),
                binding_denials=6*len(summaries),reopens=2*len(summaries),batches=summaries,
                evidence_growth=sum(x['end']-x['start'] for x in summaries),authority='DENY_ALL',actions=0)
