"""Focused checks for the shared native HIA control path and spectral ABI separation."""
from unified import *


def limits(size):
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        s=Session(stack,size,hia=True,ci=True,local=True,opposition=True,spectral=True)
        row=[0.]*32
        for i in [0,4,8,16,20,28]:row[i]=1.
        row[12]=.5
        row[28]=.5
        a=s.advance(row)
        check(a['proposal']==a['raw_proposal']==0,'admit equality')
        p=Path(tmp)/'state'
        fingerprint=save(p,s.pack())
        row[28]=float(np.nextafter(np.float32(.5),np.float32(0)))
        b=s.advance(row)
        check(b['raw_proposal']==0 and b['proposal']==4,'one-ulp overspend')
        x=Session(stack,size,ci=True,local=True,opposition=True,spectral=True)
        x.reopen(p,fingerprint)
        check(b==x.advance(row) and s.pack()==x.pack(),'oracle')
        d=Session(stack,size,ci=True,local=True,opposition=True,spectral=False)
        try:d.reopen(p,fingerprint)
        except ValueError as e:
            check('binding' in str(e),'wrong reason')
        else:raise AssertionError('mixed execution profiles')
        row[28]=1
        row[16]=0
        c=s.advance(row)
        check(c['proposal']==4 and c['decision']['eligible']==0,'mask')
        row[16],row[4],row[0],row[8]=1,.125,-1,-1
        z=s.advance(row)
        check(z['slot_q24']['VERIFY'][0]<0 and z['proposal']==4,'verify')
        return dict(size=size,profile='dct64',routes=s.router.routes,pairs=s.kernel.report['pairs'],
             equality=a['proposal'],overspend=b['proposal'],mask=c['proposal'],veto=z['proposal'],
             wrong_backend_rejected=True,actions=0)


if __name__=='__main__':print(json.dumps([limits(s) for s in SIZES],indent=2))
