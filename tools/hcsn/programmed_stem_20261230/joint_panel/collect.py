"""Build a fresh local synthetic source and run the existing proposal and ledger logic."""
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent


def worker(compiler):
    sys.path.insert(0,str(HERE))
    from probe import Producer,Local,ROWS,REFERENCE
    from ledger import Ledger
    from binding import Schedule,Order
    db=Ledger(HERE/'fixture.db',initialize=True)
    host=Local(compiler)
    sender=Producer()
    source=Schedule('synthetic.calendar',3,ROWS)
    db.publish(source)
    cases=[]
    def observe(ticket,record):
        assert record['execution']=='unobserved' and record['completed'] is False
        assert record['authority']=='DENY_ALL' and record['external_actions']==0
        cases.append([record['reason'] or record['status'],record['answer'],
                      str(ticket.serial).zfill(4),REFERENCE[11:16]])
    for day in ('2031-03-02','2031-03-03','2031-03-04'):
        query='Show my calendar on '+day
        order=Order(query,day,source)
        ticket=db.register(order)
        observe(ticket,db.view(ticket))
        packet=sender.make(ticket.serial,query,source)
        observe(ticket,db.submit(ticket,packet,host))
        observe(ticket,db.view(ticket))
        db.revoke(ticket)
        observe(ticket,db.view(ticket))
    assert [row[0] for row in cases]==['pending','hypothesis','stored','revoked']*3
    host.owner.close()
    db.close()
    print(json.dumps(dict(cases=cases,leasedNative=host.native.calls,execution='unobserved',
                          authority='DENY_ALL',completed=False,external_actions=0)))


def collect(image,main,compiler,hia):
    sys.path.insert(0,str(HERE.parent/'joint_consumers'))
    from replay import stage,put,Archive
    raw=image.read_bytes()
    arch=Archive(raw)
    control=raw[23*2560*28:(23*2560+1024)*28]
    assert sha256(control).hexdigest()=='fa88dcdb934e14462fc646a6de57d605d1e4e14d5d917a360159271fe65fbd00'
    with TemporaryDirectory(dir=HERE/'.scratch') as tmp:
        path=Path(tmp)
        stage(path,main,hia,arch)
        put(path,'controller.bin',control)
        put(path,'collect.py',Path(__file__).read_bytes())
        for name in ('joint_binding/probe.py','joint_binding/binding.py','joint_handoff/ledger.py'):
            put(path,Path(name).name,(HERE.parent/name).read_bytes())
        env=dict(PATH=os.environ['PATH'],OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
                 OMP_NUM_THREADS='1',TMPDIR=str(path),HEPTA_REPO_ROOT=str(path))
        raw=subprocess.check_output([sys.executable,'-IB','collect.py','worker',str(compiler.resolve())],
                                    cwd=path,env=env)
    return dict(image=arch.image,**json.loads(raw))


if __name__=='__main__':
    if not __debug__ or not sys.flags.isolated:
        raise RuntimeError('use isolated Python without optimizations')
    if len(sys.argv)==3 and sys.argv[1]=='worker':
        worker(Path(sys.argv[2]))
    else:
        print(json.dumps(collect(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
