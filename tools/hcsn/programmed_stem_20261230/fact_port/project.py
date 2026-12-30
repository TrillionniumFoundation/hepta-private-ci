"""Write the evidence condition into a fresh F32 snapshot with HIA v9, then undo and reapply."""
import sys,base64,json,tempfile
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'policy_head_v9'))
from runtime import Native,Store,EMPTY
from proof import physical,reference
from hashlib import sha256
def h(b):return sha256(b).hexdigest()
def encode(x):return json.dumps(x,separators=(',',':'),sort_keys=True,ensure_ascii=False,allow_nan=False).encode()+b'\n'
def make(deps,parent,output):
    buf=parent.read_bytes()
    x=json.loads(buf)
    assert encode(x)==buf
    prev=base64.b64decode(x['head'],validate=True)
    assert h(prev)=='cd693e446d78061787761cfe8467e4a26f972a34342a68abec94c9161fa2bfbc'
    with tempfile.TemporaryDirectory() as t:
        op=Native(deps.resolve(),Path(t))
        s=Store(op,prev,prev)
        before,other=s.snapshot(0),s.snapshot(1)
        prior=op.read(before)
        # Low bit of first event is complete update support. Bit 2 of event two is span evidence.
        scope=tuple(0x5555 if j&4 else 0xffff for j in range(128))
        mask=tuple(a&b for a,b in zip(prior,scope,strict=True))
        target=tuple(a^b for a,b in zip(prior,mask,strict=True))
        total=sum(x.bit_count() for x in mask)
        assert total>0
        s=Store(op,prev,prev,(scope,EMPTY))
        assert s.snapshot(0)==before
        def check(b,z):
            assert op.read(b)==z and b.raw==reference(z)
            assert physical(b,z,True)>.94
        check(before,prior)
        ticket=s.edit(0,before,mask,total)
        edited=ticket.current
        check(edited,target)
        assert all(bool((target[j]>>i)&1)==bool(((prior[j]>>i)&1) and i&1 and j&4)
                   for i in range(16) for j in range(128))
        back=s.undo(0,edited,ticket).current
        check(back,prior)
        assert back.serial==2 and back.raw==prev
        try:s.edit(0,before,mask,total)
        except ValueError:pass
        else:raise AssertionError('stale generation accepted')
        second=s.edit(0,back,mask,total).current
        check(second,target)
        assert second.serial==3 and second.raw==edited.raw and s.snapshot(1)==other
        x['head']=base64.b64encode(second.raw).decode()
        new=encode(x)
        if output.exists():assert output.read_bytes()==new
        else:
            with output.open('xb') as f:f.write(new)
        print(json.dumps(dict(source=h(buf),deployed=h(new),before=h(prev),after=h(second.raw),
            logic=total,columns=ticket.columns,actual_byte_changes=sum(a!=b for a,b in zip(prev,edited.raw)),
            checked_per_version=2048,serials=[0,1,2,3],undo=h(back.raw),sibling=h(other.raw),
            stale_rejected=True),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    make(*map(Path,sys.argv[1:]))
