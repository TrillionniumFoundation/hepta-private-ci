"""Negative cases, bit permissions and two-lane serialization. No external service."""
from concurrent.futures import ThreadPoolExecutor
import struct
from runtime import *
from encode import FLIP,ALLOW
def refuse(fn,*args):
    try:fn(*args)
    except ValueError:return
    raise AssertionError('invalid edit accepted')
def tests(k,initial):
    b=Bank(0,0,initial)
    m=(1,)+EMPTY[1:]
    z=message(b,b,WORDS16,m,1,1)
    total={}
    def invalid(x,s=1,length=8*OUTPUT,key='fields'):
        state,v=k.call(x,length)
        assert state==s and v is None
        total[key]=total.get(key,0)+1
    def alter(x,i,val):
        buf=bytearray(x)
        struct.pack_into('<Q',buf,i*8,val)
        return bytes(buf)
    for i,n in ((0,2),(1,1<<32),(2,1),(3,1),(4,2049),(5,2),
                (ALLOW,65536),(ALLOW,0),(ALLOW+127,65536),(FLIP,65536),(FLIP+127,1<<63)):
        invalid(alter(z,i,n))
    invalid(z[:-1])
    invalid(z+b'\0')
    invalid(z,length=8*OUTPUT-1)
    invalid(z,length=8*OUTPUT+1)
    invalid(alter(z,4,0),2)
    invalid(alter(z,5,0),2)
    invalid(message(b,b,WORDS16,EMPTY,2048,1),2)
    frontier=Bank(0,2**32-1,initial)
    assert k.read(frontier)==k.read(b)
    invalid(message(frontier,frontier,WORDS16,m,2048,1))
    # Corrupt BOTH current and expected buffers, so equality of snapshots cannot detect the damage.
    for i in range(2048):
        raw=bytearray(initial)
        raw[4*i]^=1
        bad=Bank(0,0,bytes(raw))
        invalid(message(bad,bad,WORDS16,m,2048,1),key='one_ulp_damage')
    for v in (0,1,0x80000000,0x7f800000,0xff800000,0x7fc12345,0xffffffff,0x7f7fffff):
        bad=Bank(0,0,struct.pack('<I',v)+initial[4:])
        invalid(message(bad,bad,WORDS16,m,2048,1),key='invalid_floats')
    for value in (False,-1,65536,1.25):
        refuse(k.apply,b,b,WORDS16,(value,)+EMPTY[1:],2048)
    for delta in (EMPTY[1:],EMPTY+(1,)):
        refuse(k.apply,b,b,WORDS16,delta,2048)
    allflip=k.apply(b,b,WORDS16,WORDS16,2048)
    assert allflip.price==2048 and allflip.columns==128
    assert k.apply(allflip.current,allflip.current,WORDS16,WORDS16,2048).current.raw==initial
    store=Store(k,initial,initial,(m,EMPTY))
    refuse(store.edit,0,b,(2,)+EMPTY[1:],1)
    refuse(store.edit,1,store.snapshot(1),m,1)
    refuse(store.edit,1,b,m,1)
    refuse(store.snapshot,True)
    refuse(store.snapshot,2)
    assert store.snapshot(0)==b and store.snapshot(1)==Bank(1,0,initial)
    # All callers race on the same old version. No real device, database or network.
    def contender(_):
        try:return store.edit(0,b,m,1)
        except ValueError:return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        winners=[q for q in pool.map(contender,range(12)) if q!=None]
    assert len(winners)==1
    child=winners[0]
    refuse(store.edit,0,b,m,1)
    refuse(store.undo,1,store.snapshot(1),child)
    other=store.edit(0,child.current,m,1)
    assert other.current.raw==b.raw and other.current.serial!=b.serial
    refuse(store.edit,0,b,m,1)
    refuse(store.undo,0,other.current,child)
    refuse(store.undo,0,other.current,Edit(other.current,other.previous,other.price,other.columns,other.words))
    now=store.undo(0,other.current,other).current
    refuse(store.undo,0,child.current,child)
    last=store.undo(0,now,child).current
    refuse(store.undo,0,last,child)
    assert last==Bank(0,4,initial) and store.snapshot(1)==Bank(1,0,initial)
    # Limit: if trusted live state itself was rolled back, the pure operator cannot distinguish the copy.
    twin=k.apply(b,b,m,m,1)
    assert twin==child
    return dict(rejected=total,max_fee=allflip.price,contenders=12,written=len(winners),rollback_generation=last.serial,
                stale_same_bytes_rejected=True,live_and_expected_rollback_indistinguishable=(twin==child))
