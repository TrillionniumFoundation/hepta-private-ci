"""Matched temporal codec after precision choice. Never approximate the chosen bytes."""
from summarize import *

def prediction(old,head,name):
    if name=='bp':return old
    offset=4*WIDTH[name]
    n=2*WIDTH[name]
    prev=np.frombuffer(old,'<u2',n).reshape(2,-1)
    curr=np.frombuffer(head,'<u2',n).reshape(2,-1)
    unit=(len(old)-offset-1)//(27*n)
    a=np.frombuffer(old,'u1',offset=offset+1).reshape(2,-1,27*unit)
    out=np.zeros_like(a)
    for j in range(2):
        rev=np.full(d.P,-1,dtype=int)
        rev[prev[j]]=np.arange(len(prev[j]))
        pos=rev[curr[j]]
        out[j,pos>=0]=a[j,pos[pos>=0]]
    return head+out.tobytes()
def tx(body,prev,name,bits):
    # Keep dictionary IDs and new exponent, then add a modular difference to aligned old codes.
    w=bits//8
    k=1 if name=='bp' else 4*WIDTH[name]+1
    tag=body[:k]
    ref=prediction(prev,tag,name)
    x=np.frombuffer(body,'<u'+str(w),offset=k)
    y0=np.frombuffer(ref,'<u'+str(w),offset=k)
    diff=(x-y0).view('u1').reshape(-1,w).T
    return hashlib.sha256(prev).digest()+tag+diff.tobytes()
def rx(p,prev,name,bits):
    w=bits//8
    if hashlib.sha256(prev).digest()!=p[:32]:raise ValueError('predecessor')
    k=1 if name=='bp' else 4*WIDTH[name]+1
    tag=p[32:32+k]
    ref=prediction(prev,tag,name)
    y0=np.frombuffer(ref,'<u'+str(w),offset=k)
    delta=np.frombuffer(p,'u1',offset=32+k).reshape(w,-1).T.copy().view('<u'+str(w)).ravel()
    return tag+(y0+delta).tobytes()
def run():
    rows,rank,preds=read()
    import run as runner
    runner.begin()
    h=runner.h
    logs=[]
    for fid,blocks,te in d.splits(True):
        ed=d.Editor(h);bp=Registry('bp',fid);anchor=Anchor()
        prev={}
        for j,step in enumerate(FRAMES):
            row=rows[12*fid+j]
            i=blocks[abs(step)] if j<11 else blocks[0][owner[blocks[0]]==np.random.default_rng(7573+fid).choice(np.unique(owner[blocks[0]]))]
            ed.change(i,1 if step>=0 else -1)
            for o in np.unique(owner[i]):
                r=i[owner[i]==o] if step>=0 else []
                bp.update(frame(UPLINK.index('bp'),fid,j,int(o),len(r),encode('bp',r) if len(r) else b''),j)
            costs=[]
            for name,model in [('pair4',ed.fit()),('pair16',zero16(ed.z)),('bp',anchor.fit(bp))]:
                assert digest(model,name)==row['methods'][name][0]
                for b,bits in enumerate(BITS):
                    if bits==64:continue
                    key=(name,bits)
                    payload=pack_model(model,name,bits)
                    original=frame(32+METHODS.index(name)*3+b,fid,j,65535,len(te),payload)
                    assert len(original)+ACK==row['methods'][name][-1][b][0]
                    chosen=original
                    if j:
                        before=prev[key]
                        pkt=frame(79,fid,j,65535,len(te),tx(payload,before,name,bits))
                        typ,_,_,_,_,bytes_received=parse(pkt)
                        assert typ==79 and rx(bytes_received,before,name,bits)==payload
                        if len(pkt)<len(chosen):chosen=pkt
                    prev[key]=payload
                    costs.append(len(chosen)+ACK)
            logs.append(costs)
    out={'order':'pair4 16,8 / pair16 16,8 / bp 16,8','records':logs,'totals':{}}
    for name,idx in [('moments',0),('pair4',0),('pair16',2),('hist16',2),('bp',4)]:
        out['totals'][name]={}
        for b,bits in enumerate([16,8]):
            q=stats(rows,name,b+1,range(11))
            amount=sum(c[idx+b] for j,c in enumerate(logs) if j%12<11)
            # Both endpoints keep a compressed copy of the current FULL precision-selected packet.
            mid=stats(rows,name,b+1,[5])
            out['totals'][name][bits]={
                'down':amount,'online':q['uplink']+amount,
                'plus_midstream':q['uplink']+amount+mid['migration_each']+mid['publish'],
                'plus_all_migrations':q['uplink']+amount+q['migration_each']+q['publish'],
                'prior_extra_storage_sum':q['serving_sum']}
    (HERE/'temporal.json').write_text(json.dumps(out,indent=1)+'\n')
    print(out['totals'])
if __name__=='__main__':run()
