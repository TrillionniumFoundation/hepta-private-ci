"""Reconstruct each persisted block using both independent decoders."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from .checkpoint import thaw,freeze,compact
from .stream import ALL,WIDTH,STOPS,step,decode,unpack,prefix,check

HERE=Path(__file__).resolve().parent
PUBLIC_SHA="1e8103f3e9b53a46bcc3a36cfa150423c3cd0ff845d424a78394eef375c09909"


def cross_check(packed,state,ref):
    i,t,seed,hist,pending=state
    records=list(hist)
    if pending is not None:
        records.append([[seed,t-1,i,unpack(decode(pending),t-1,True)]])
    prev={}
    blocks=[]
    masks=[]
    for r,group in enumerate(records):
        members=[a[2] for a in group]
        if t==5:
            check(members==[k for k in ALL if k!=(i+1)%5])
        else:
            check(members==([i] if r==t-1 else list(ALL)))
        mask=sum(1<<j for j,row in enumerate(group[0][3]) if row is not None)
        masks.append(mask)
        n=STOPS[r]-(STOPS[r-1] if r else 0)
        for tag,epoch,peer,rows in group:
            check(epoch==r and seed==tag)
            for j,x in enumerate(rows):
                check(bool(mask>>j&1)==(x is not None))
                if x is None:
                    continue
                y=prev.get((peer,j),[0]*5)
                diff=tuple(a-b for a,b in zip(x,y,strict=True))
                prev[peer,j]=x
                blocks.append((n,i==peer,diff if peer==i else diff[:3]))
    head=prefix(t,i)+bytes.fromhex(seed)+bytes(masks)
    check(packed[:len(head)]==head)
    raw=packed[len(head):]
    if ref is not None:
        check(raw==ref.pack(blocks))
        check(ref.unpack([(n,f) for n,f,_ in blocks],raw)==[x for _,_,x in blocks])
    return len(blocks)


def replay(ref=None):
    if ref is not None:
        check(sha256(Path(ref.__file__).read_bytes()).hexdigest()==PUBLIC_SHA)
    reports=json.loads((HERE/"sizes.json").read_bytes())
    waves=json.loads((HERE/"exchange.json").read_bytes())
    saved=json.loads((HERE/"report.json").read_bytes())
    check(len(waves)==len(reports)==6)
    count=records=extra=rd=wr=peak=wire=0
    lengths=[]
    with TemporaryDirectory() as folder:
        for i in ALL:
            root=Path(folder)/str(i)
            root.mkdir(mode=0o700)
            (root/"owner").write_text("paired-v1-"+str(i))
            state=None
            sizes=[]
            for t,wave in enumerate(waves):
                msg=wave["in"][i]
                response,a,b=compact(root,i,t,msg)
                payload=json.dumps([response,a,b],separators=(",",":"))
                overhead=len(payload)-len(response)
                check(reports[t]["observed"][i]==[a,b,overhead])
                check(response==wave["out"][i])
                response2,state=step(msg,i,t,state)
                check(response2==response)
                if state is not None:
                    packed=(root/str(t+1)).read_bytes()
                    check(packed==freeze(state) and len(packed)==b)
                    check(thaw(i,t+1,packed)==state)
                    records+=cross_check(packed,state,ref)
                    count+=1
                    sizes.append(b)
                else:
                    check(t==5 and not root.exists())
                rd+=a
                wr+=b
                peak=max(peak,b)
                wire+=len(msg)+len(response)+1
                extra+=overhead
            lengths.append(sizes)
    check(rd==wr and wire==saved["current_bytes"])
    return dict(wire=wire,extra=extra,io=rd+wr,peak=peak,slots=records,checkpoints=count,
                sizes=lengths,prior_io=saved["checkpoint_io"],
                controller_ms=sum(z["ms"] for z in reports))


if __name__=="__main__":
    import paired_alphabet
    print(json.dumps(replay(paired_alphabet),sort_keys=True,indent=2))
