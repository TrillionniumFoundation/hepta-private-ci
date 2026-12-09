"""Eliminate hidden coordinates with exactly zero outgoing coefficients in the native HMCELL3 model."""
import hashlib,json,os,pathlib,random,struct,sys,time
from pathlib import Path
def digest(b):return hashlib.sha256(b).hexdigest()
def unpack(b):
    fmt,d,w,k,q,n=struct.unpack('<HHHHII',b[8:24])
    assert b[:8]==b'HMCELL3\0' and fmt==1 and q==4096 and n==(d+1)*w+(w+1)*k and len(b)==24+2*n
    v=struct.unpack('<'+'h'*n,b[24:]);a=[v[i*w:(i+1)*w] for i in range(d+1)];z=v[(d+1)*w:];o=[z[i*k:(i+1)*k] for i in range(w+1)]
    return d,w,k,a,o
def prune(b):
    d,w,k,a,o=unpack(b);live=[j for j in range(w) if any(o[j])]
    if not live:live=[0]
    pars=[row[j] for row in a for j in live]+[x for j in live for x in o[j]]+list(o[-1])
    h=b'HMCELL3\0'+struct.pack('<HHHHII',1,d,len(live),k,4096,len(pars))+struct.pack('<'+'h'*len(pars),*pars)
    return h,live
def evalq(b,x):
    d,w,k,a,o=unpack(b);h=[max(-4096,min(4096,(sum(x[i]*a[i][j] for i in range(d))+4096*a[d][j]+2048)//4096)) for j in range(w)]+[4096]
    return [sum(h[i]*o[i][j] for i in range(w+1)) for j in range(k)]
def main():
    p=Path.cwd();b=(p/'trained/joint.hmcell').read_bytes();exp=json.loads((p/'trained/JOINT-MODEL.json').read_bytes());assert digest(b)==exp['packet']
    out=p/'structural';out.mkdir(mode=0o700);t=time.monotonic_ns();cpu=time.process_time_ns();h,live=prune(b);elapsed=time.monotonic_ns()-t;cost=time.process_time_ns()-cpu
    (out/'child.hmcell').write_bytes(h);(out/'parent.hmcell').write_bytes(b);assert len(live)==6
    c=json.loads((p/'trained/JOINT-TR-VAL.json').read_bytes());rng=random.Random(281931)
    vectors=[[-4096]*64,[4096]*64,[0]*64]+[[rng.randint(-4096,4096) for i in range(64)] for _ in range(128)]
    checks=list(vectors)
    for name,v in sorted(c.items()):
        value=int(v['feature64'],16);checks.append([4096 if value & (1<<(63-i)) else -4096 for i in range(64)])
    for x in checks:assert evalq(b,x)==evalq(h,x)
    cal=json.loads((p/'inputs/validation-labels.json').read_bytes());values={k:c[k]['feature64'] for k in sorted(cal)}
    (out/'CALIBRATION-WORDS.json').write_text(json.dumps(values,sort_keys=True,indent=2)+'\n')
    info=dict(parent_sha256=digest(b),child_sha256=digest(h),parent_hidden=unpack(b)[1],child_hidden=len(live),surviving_indices=live,
        parent_bytes=len(b),child_bytes=len(h),parent_parameters=(len(b)-24)//2,child_parameters=(len(h)-24)//2,independent_parity_cases=len(checks),
        unseen_fractional_Q12=len(vectors)-3,calibration_words=len(values),proposal_cpu_ns=cost,proposal_wall_ns=elapsed,source='training packet only',adopted=False)
    (out/'PROPOSAL.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,sort_keys=True))
main()
