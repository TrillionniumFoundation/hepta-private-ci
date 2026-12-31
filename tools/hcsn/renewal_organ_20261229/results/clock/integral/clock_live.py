"""Unannounced-duration integer terminal circuit. Only ±1 events, then terminal.

No floating operations, no labels, no retained transcript and no external I/O.
The packed snapshot is an audit format for trusted memory, not an authorization.
"""

def _matrix(p,h):
    return tuple(((32-h)*a,h*a,h*(20-a),(32-h)*(20-a)) for a in (20-p,p))


BANK=tuple(_matrix(p,h) for p in (13,16,19)for h in (0,1,4))+(
    _matrix(16,32),_matrix(16,8),_matrix(12,1))
LIMIT=112  # unsigned bytes per mass
SIZE=1+24*LIMIT


class Live:
    def __init__(self):
        self.t=0
        self.p=[1]*9+[0]*3
        self.m=self.p.copy()
        self.closed=False

    def feed(self,s):
        if self.closed or self.t>=96 or type(s)is not int or s not in (-1,1):
            raise ValueError('sign or cursor')
        t=self.t
        a,b=self.p,self.m
        if t==32:
            # A 33rd sign proves the horizon is not 32. The permanent nine
            # hypotheses still describe the prefix of all three long variants.
            a[9:]=[0]*3
            b[9:]=[0]*3
        if t in (16,48):
            a[10],b[10]=a[3],b[3]
            a[11],b[11]=a[7],b[7]
        if t in (24,72):
            a[9],b[9]=a[3],b[3]
        bit=int(s>0)
        for k in range(12):
            x,y=a[k],b[k]
            if x==0 and y==0:
                continue
            code=3 if k==9 and t not in (24,72) else k
            u,v,w,z=BANK[code][bit]
            a[k],b[k]=u*x+v*y,w*x+z*y
        self.t+=1

    def terminal(self):
        if self.closed or self.t not in (32,96):
            raise ValueError('end marker or cursor')
        self.closed=True
        pos=sum(self.p)
        return pos,pos+sum(self.m)

    def pack(self):
        if self.closed:
            raise ValueError('terminal seen')
        return bytes([self.t])+b''.join(v.to_bytes(LIMIT,'little') for v in self.p+self.m)

    @staticmethod
    def restore_trusted(raw):
        if type(raw)is not bytes or len(raw)!=SIZE or raw[0]>96:
            raise ValueError('shape')
        out=Live()
        out.t=raw[0]
        words=[int.from_bytes(raw[j:j+LIMIT],'little') for j in range(1,SIZE,LIMIT)]
        out.p=words[:12]
        out.m=words[12:]
        # Check shape and range; the transport must maintain integrity/ownership.
        t=out.t
        phase=0 if t<=16 or 32<t<=48 else (1 if 16<t<=24 or 48<t<=72 else 2)
        cap=640**t
        for k,(p,m)in enumerate(zip(out.p,out.m)):
            used=k<9 or (phase and k>9) or phase==2
            if (used and not(1<=p<=cap and 1<=m<=cap)) or (not used and (p or m)):
                raise ValueError('inactive or out of range')
        return out
