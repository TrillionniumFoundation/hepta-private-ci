"""Replay each separator with no LP/QP. Intersect exact native masks on all supports."""
from all_fours import *
from replay import run,exact
from quad import rank
PIN='a4482a009198f9acfc65158e9847e854a7c4078830f9d043c90fa0cfaf8230d9'
def reopen(f,w,root,out):
    rec=json.loads(bind(out/'supports.json',PIN))
    assert not rec['unresolved'] and not rec['active']
    raw=bind(out/'events.jsonl',rec['records'])
    assert rec['source']==sha(Path('all_fours.py').read_bytes())
    e,rows=initialize(f,w,root)
    b,A,r,t,loc,mask,new=costs(f)
    cert=ExactBatch(f)
    witnesses={}
    events=set()
    for line in raw.splitlines():
        name,seq,y,n=json.loads(line)
        key=tuple(seq)
        assert len(set(seq))==4 and seq==sorted(seq) and 0<=seq[0]<=seq[-1]<101
        assert key not in events
        events.add(key)
        if name=='cut':
            mult={int(i):a for i,a in y.items()}
            assert len(mult)==len(y) and all(0<=i<len(loc) and type(a)==int and a>=0 for i,a in mult.items())
            h,q=exact_upper(f,mult,mask.tolist(),loc,F(1,2**36))
            row=[q[j] for j in new]
            assert sum(row[j] for j in key)<h
            rows.append((row,h))
        else:
            assert name=='witness' and len(y)==147 and all(math.isfinite(v) for v in y)
            m=propose(f,y,f.b)
            s=cert.certify(m,np.r_[mask,new[seq]])
            assert s and s[0]>M>>36
            if not witnesses:assert exact(f,m)['new_q']==4
            witnesses[key]=m
    assert len(events)==rec['scans'] and len(witnesses)==rec['confirmed']
    assert len(rows)==rec['primary_rows']+rec['extra_rows']
    return e,rows,witnesses
def main(base,root,out):
    f=Frozen(base)
    w=WorldBank(f)
    t=time.process_time()
    engine,rows,witnesses=reopen(f,w,root,out)
    supplied=time.process_time()-t
    expected=bytearray((math.comb(101,4)+7)//8)
    for support in witnesses:
        j=rank(*support)
        expected[j//8]|=1<<(j%8)
    runs=[]
    for mode in ('blocks','striped'):
        t=time.process_time()
        if mode=='blocks':batches=[rows[i:i+900] for i in range(0,len(rows),900)]
        else:batches=[rows[j::3] for j in range(3)]
        intersection=None
        data=[]
        for batch in batches:
            r,v=engine.prepare(batch,order='natural' if mode=='blocks' else 'guided').enumerate()
            r.pop('example')
            data.append(r)
            x=int.from_bytes(v,'little')
            intersection=x if intersection is None else intersection&x
        assert intersection.to_bytes(len(expected),'little')==expected
        runs.append(dict(mode=mode,receipts=data,cpu_s=time.process_time()-t))
        print(mode,len(rows),intersection.bit_count(),flush=True)
    # Independently verify integer rank, and that every support survived all rows.
    t=time.process_time()
    available={}
    for j,key in enumerate(itertools.combinations(range(101),4)):
        if expected[j>>3]&(1<<(j%8)):
            assert all(sum(q[i] for i in key)>=h for q,h in rows)
            available[key]=witnesses[key]
    assert available.keys()==witnesses.keys()
    verify=time.process_time()-t
    parent=pack(f.parent)
    models={'E6':f.parent}
    for j,m in enumerate(available.values()):models['member%d'%j]=m
    summary=run(w,models)
    assert parent==pack(f.parent)
    values=[v for k,v in summary.items() if k!='E6']
    assert len({r['canonical'] for r in values})==len(values)
    assert len({r['pmf'] for r in values})==1
    assert all(r['in_budget'] and r['restored'] and not r['policy_mismatch'] and not r['differs_goal']
           and r['removed']==1 and r['new']==0 and r['changed_reached']==8 for r in values)
    calls=Counter(r['calls'] for r in values)
    assert set(calls)=={1385}
    def rangeof(k):return [min(v[k] for v in values),max(v[k] for v in values)]
    support_counts=Counter(i for key in available for i in key)
    meta=dict(reference=PIN,source=sha(Path(__file__).read_bytes()),runs=runs,mask=sha(expected),
       prep_s=supplied,check_s=verify,unique=len(values),cost_ms=sum(v['cpu_ms'] for v in values),
       transcript=sha(pack([(v['canonical'],v['pmf']) for v in values])),calls=calls,
       changed=Counter(v['changed'] for v in values),l2=rangeof('l2'),gap=rangeof('min_old_margin'),
       columns_used=len(support_counts),multiplicity=Counter(support_counts.values()),
       pmf=values[0]['pmf'],train=values[0]['vs_E6'],restored=True,adopted=False)
    print(dump(out/'replay.json',meta),meta['unique'],meta['l2'],flush=True)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
