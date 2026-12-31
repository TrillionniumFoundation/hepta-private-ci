"""Host-only independent validation and inversion. Private inputs must stay private."""
from pathlib import Path
import json,sys,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from six_pack import PHASES,PROBES,valid,packed,expand,sha,SIZES

def need(cond):
    if not cond:raise ValueError('invalid receipt or inconsistent input')

def expect(folder):
    folder=Path(folder)
    m=json.loads((folder/'private.json').read_bytes())
    p=(folder/'packet.bin').read_bytes();q=(folder/'order.bin').read_bytes()
    n=m['n'];count=n+len(PROBES);order=m['order']
    need(0<n<=4096-len(PROBES) and sorted(order)==list(range(count)))
    need(sha(p)==m['packet'] and sha(q)==m['order_hash'])
    need(p[:12]==struct.pack('>8si',b'SIXPK01\n',count) and len(p)==12+6*count)
    need(q[:12]==struct.pack('>8si',b'SIXOR01\n',count) and len(q)==12+4*count)
    expected={};invalid=mismatch=0
    for i,pos in enumerate(order):
        y=struct.unpack_from('>6b',p,12+6*i)
        truth=y
        if pos>=n:
            truth,actual=PROBES[pos-n];need(actual==y)
        elif not valid(y):need(y==(-1,)*6)
        if valid(truth):
            a,b,c,d,e,f=truth
            check=64000*(i+1)+16000*a+4000*b+1000*c+40*d+4*e+f
        else:check=0
        need(struct.unpack_from('>i',q,12+4*i)[0]==check)
        if not valid(y):invalid+=1
        elif truth!=y:mismatch+=1
        else:expected[i]=''.join('%02d'%x for x in packed(y))
    need(mismatch==3 and invalid>=2 and len(expected)+mismatch+invalid==count)
    return m,expected,invalid,mismatch

def dbhash(expected,v):
    return sha(''.join(f'{i}|{v}|{value if v<3 else ""}\n' for i,value in expected.items()).encode('ascii'))

def _verify(folder,logs,android):
    m,wants,bad,mismatch=expect(folder)
    n=m['n'];order=m['order'];N=len(order);k=len(wants)
    checks={}
    restored=[[-1]*6 for _ in range(n)]
    need(set(logs)==set(PHASES))
    for j,stage in enumerate(PHASES):
        r=logs[stage]
        need(r['status']==('VERIFIED' if android else 'DESKTOP_AWT') and r['phase']==stage)
        need(r['packet']==m['packet'] and r['order']==m['order_hash'])
        reads=r['private_read']
        need(len(reads)==8*N)
        for i,pos in enumerate(order):
            s=reads[8*i:8*i+8]
            if j in (1,2) and i in wants:
                need(s==wants[i])
                y=expand([int(s[2*x:2*x+2]) for x in range(4)])
                if pos<n:
                    if j==1:restored[pos]=y
                    else:need(y==restored[pos])
            else:need(s=='--------')
        version=(1,2,2,3,3)[j]
        need(r['state']==dbhash(wants,version))
        taps=(5*k+7,k+1,k,k+1,1)[j]
        frames=taps+N+int(j in (0,1))
        reference=[frames,taps]+[k*int(j==p) for p in range(4)]+[
                    bad,mismatch,int(j==0),int(j==0),int(j==0),int(j in (1,4)),int(j==3)]
        need(tuple(map(int,r['counts'].split('_')))==tuple(reference))
        checks[stage]=dict(pixel_observations=frames,taps=taps,visible=(k if j in (1,2) else 0),db_version=version,
                            pixel_read_hash=sha(reads.encode('ascii')),state=r['state'])
    need(sum(map(valid,restored))==k-1)
    need(m['source']==sha(b''.join(struct.pack('>6b',*y) for y in restored)))
    return restored,dict(platform='android_private' if android else 'desktop_awt_headless',rows=n,accepted=k-1,
                 rejected=n-k+1,positive_controls=1,negative_controls=5,bad_controls=2,changed_binding_controls=3,
                 staged_hidden=k,confirmed=k,visible_after_tx_rollback=k,revoked=k,reopens_cleared=k,
                 interrupted_rollback_is_not_device_crash=True,
                 probes=['masked_button','replaced_draft','discarded_touch','different_pending_claim',
                         'duplicate_undo','stale_confirmation'],
                 stages=checks,packet=m['packet'],order=m['order_hash'])

def recover(folder,phases,android=True):
    """Private host inspection only. Returns N rows in original input order, never prints them."""
    return _verify(folder,phases,android)[0]
def verify(folder,phases,android=True):
    return _verify(folder,phases,android)[1]
def metrics(restored,truth):
    """Optional host-only scoring after verification. No reference is used by either app."""
    need(len(restored)==len(truth) and len(restored)>0)
    out=dict(rows=len(truth),valid_truth=0,answered=0,four_exact=0,six_exact=0,slot_exact=[0]*6)
    for y,t in zip(restored,truth):
        need(len(y)==6 and len(t)==6)
        if valid(t):out['valid_truth']+=1
        if not valid(y):continue
        out['answered']+=1
        if not valid(t):continue
        matches=[bool(i==j) for i,j in zip(y,t)]
        for j,a in enumerate(matches):out['slot_exact'][j]+=int(a)
        out['four_exact']+=int(all(matches[j] for j in (0,1,3,4)))
        out['six_exact']+=int(all(matches))
    return out

def load(paths):
    if len(paths)==1:return json.loads(Path(paths[0]).read_bytes())
    need(len(paths)==5)
    result={}
    for phase,path in zip(PHASES,paths):
        fields={}
        for line in Path(path).read_text().splitlines():
            if not line.startswith('INSTRUMENTATION_RESULT: '):continue
            key,sep,val=line.split(': ',1)[1].partition('=')
            need(sep and key not in fields)
            fields[key]=val
        result[phase]=fields
    return result
if __name__=='__main__':print(json.dumps(verify(sys.argv[1],load(sys.argv[2:])),indent=2,sort_keys=True))
