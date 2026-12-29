"""HIA gap verification and boundary checks. Every input is an exact byte payload."""
from struct import pack,iter_unpack
import random
import sys

from native_entry import WordMachine
from suffix_inputs import body,check
from suffix_compact import independent


class NativeGap(WordMachine):
    image = "b919161b532402f6c5a9545c192296e7be03cf317927d5939ae1d1ec728d2312"

    def decide(self,rows,version):
        check(1<=len(rows)<=256 and all(len(r)==96 for r in rows),"batch")
        data = pack("<QQ",len(rows),version)+b"".join(rows)
        code,out = self.invoke(data,8+264*len(rows),0)
        check(code==0 and out[:8]==pack("<Q",version),"status or version")
        return list(iter_unpack("<33Q",out[8:]))


def checks(machine):
    rng = random.Random(528)
    rows = []
    def part(e,p):
        return pack("<H",e)+bytes(p)
    def random_part(e):
        v = [rng.randrange(256) for _ in range(30)]
        v[rng.randrange(30)] = rng.randrange(128,256)
        return part(e,v)
    for d in (0,1,2,7,19,23,24,25,30,31,32,33,128,1024,4095):
        for i in range(15):
            exps = [0,d,rng.randrange(4096)]
            rng.shuffle(exps)
            rows.append(b"".join(random_part(e) for e in exps))
    tie = part(0,[255]*30)*3
    stop = part(0,[0]*29+[255])*3
    rows.extend([tie,stop])
    while len(rows)<256:
        rows.append(part(4095,[128,127]+[0]*28)*3)
    z = machine.decide(rows,(1<<64)-1)
    check(z==list(map(independent,rows)),"shifts")
    check(z[225][30]==30 and z[226][30]==29 and z[227][30]==30,"tie, end, overlap")
    n = 0
    for count in (1,2,3,17,63,177,255,256):
        p = rows[:count]
        v = rng.getrandbits(64)
        packet = pack("<QQ",count,v)+b"".join(p)
        size = 8+264*count
        check(machine.decide(p,v)==z[:count],"shape or version")
        code,out = machine.invoke(packet,size+31,0,expected=size)
        check(code==0 and out[:8]==pack("<Q",v),"output slack")
        for blob,space in ((packet[:-1],size),(packet+b"x",size),(packet,size-1),
                           (packet,0),(packet[:15],size)):
            check(machine.invoke(blob,space,0)==(1,None),"shape reject")
            n += 1
        for offset in (16,len(packet)-32):
            for invalid in [random_part(4096),part(123,[127]*30),bytes(32)]:
                buf = packet[:offset]+invalid+packet[offset+32:]
                check(machine.invoke(buf,size,0)==(2,None),"row reject")
                n += 1
    for count in (0,257,(1<<64)-1):
        check(machine.invoke(pack("<QQ",count,0),8,0)==(2,None),"count reject")
        n += 1
    return dict(rows=256,additional_shapes=8,rejected=n,largest=max(max(r[:30]) for r in z),
                largest_bound=max(r[-1] for r in z),image=machine.image)


if __name__=="__main__":
    sys.stdout.buffer.write(body(checks(NativeGap(sys.argv[1]))))
