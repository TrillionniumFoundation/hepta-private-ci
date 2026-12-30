"""Two local records of a synthetic withdrawal. See the report for the fault model."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
REC=HERE if (HERE/'booking_recovery.sha256').is_file() else HERE.parent/'booking_recovery_lab'
REC_PIN='650906b175f1e3d5c3803bac0a2c1f8111957dc9e4dc53dcc3decd81f6432de3'


def inventory():
    data=(REC/'booking_recovery.sha256').read_bytes()
    if sha256(data).hexdigest()!=REC_PIN:
        raise ValueError('recovery manifest')
    for line in data.decode('ascii').splitlines():
        pin,name=line.split('  ')
        if Path(name).name!=name or sha256((REC/name).read_bytes()).hexdigest()!=pin:
            raise ValueError('recovery file')


inventory()
sys.path.insert(0,str(REC))
from booking_recovery_worker import ACTIVE,Batch,CLOSED,REMOVE,Reject,durable,must,offline,sha,wire

PHASE=(ACTIVE,REMOVE,CLOSED)
MIRROR=('w0.json','w1.json','w2.json')


class Joint:
    def __init__(self,bootstrap=False):
        self.primary=Batch()
        a=self.primary.root
        b=a.parent/('witness-'+a.name[5:])
        must(not b.is_symlink() and b.is_dir() and b.stat().st_mode&0o777==0o700 and
             b.stat().st_uid==os.getuid(),'missing witness')
        self.b=b
        must(self.primary.last in PHASE,'incomplete primary')
        names={p.name for p in b.iterdir()}
        must(names==set(MIRROR[:len(names)]) and (bool(names)!=bootstrap),'witness gap')
        self.chain=[]
        for i in range(len(names)):
            site=b/MIRROR[i]
            must(not site.is_symlink() and site.is_file() and site.stat().st_nlink==1 and
                 site.stat().st_size<4096,'not a witness record')
            raw=site.read_bytes()
            must(raw==self.record(i),'foreign witness')
            self.chain.append(raw)
        self.before=self.state()

    def state(self):
        return [PHASE.index(self.primary.last),len(self.chain)-1]

    def record(self,i):
        return wire(dict(schema='isolated.witness.v1',phase=i,claim=self.primary.binding,
                         image=self.primary.source,previous=sha(self.chain[-1]) if self.chain else None))

    def append(self,i):
        must(len(self.chain)==i,'witness order')
        raw=self.record(i)
        durable(self.b/MIRROR[i],raw)
        self.chain.append(raw)

    def initialize(self):
        must(self.before==[0,-1],'initial phase')
        self.append(0)
        return 'initialized'

    def fence(self):
        must(self.before==[0,0],'not jointly active')
        self.append(1)    # Trusted request to withdraw, before the primary is touched.
        return 'withdrawal_requested'

    def recover(self):
        a,b=self.before
        if max(a,b)==0:
            return 'active'
        if b==0:
            self.append(1)
        if a==0:
            self.primary.mark(REMOVE)
        if a<2:
            must(self.primary.recover()=='finished_withdrawal','primary recovery')
        if b<2:
            self.append(2)
        must(self.state()==[2,2] and not self.primary.office.path.exists(),'outstanding draft')
        return 'withdrawn'

    def report(self,result):
        print(json.dumps(dict(pid=os.getpid(),before=self.before,after=self.state(),result=result,
              workbook=self.primary.office.path.exists(),deleted=self.primary.deletions,
              publishes=self.primary.publications,office=self.primary.office.calls)),flush=True)


def main(op):
    os.umask(0o077)
    offline()
    must(op in ('initialize','fence','recover'),'unknown command')
    x=Joint(op=='initialize')
    x.report(getattr(x,op)())


if __name__=='__main__':
    try:
        main(sys.argv[1])
    except Reject as exc:
        print(json.dumps(dict(pid=os.getpid(),result='halt',reason=str(exc))),flush=True)
        raise SystemExit(73)
