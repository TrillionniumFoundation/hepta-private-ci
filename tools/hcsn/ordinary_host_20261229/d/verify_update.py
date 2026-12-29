"""Exercise the actual updater against a local reduced fixture of the pinned files.
Only the tree constants are replaced. This does not qualify as a full build.
"""
import upgrade
import catalog
import candidate
import port
from tempfile import TemporaryDirectory
from pathlib import Path
import sys
import json
import subprocess
from hashlib import sha256
from types import ModuleType

def run(roots):
    if not __debug__:
        raise ValueError('assertions required')
    job=upgrade.build(roots)
    u=ModuleType('_trial_logic')
    exec(compile(job,'overlay','exec'),u.__dict__)
    src=candidate.load(roots)
    a=src['main']|port.patch(src)
    c=src['main']|candidate.patch(src)
    with TemporaryDirectory() as tmp:
        dst=Path(tmp)
        def put(data):
            for rel,body in data.items():
                f=dst/rel
                f.parent.mkdir(exist_ok=True,parents=True)
                f.write_bytes(body.encode())
            u.git(dst,'add','-f','--','codex-rs')
            return u.git(dst,'write-tree','--prefix=codex-rs/').decode().strip()
        u.git(dst,'init','-q')
        u.PUBLIC=put(src['main'])
        u.OLD=u.PUBLIC
        u.git(dst,'update-ref','refs/isolated/old-main',u.OLD)
        u.git(dst,'update-ref','refs/isolated/public-tree',u.PUBLIC)
        u.CANDIDATE=put(c)
        u.git(dst,'rm','-rfq','--','codex-rs')
        u.A=put(a)
        u.git(dst,'read-tree','--empty')
        u.git(dst,'read-tree','--prefix=codex-rs/',u.A)
        u.git(dst,'checkout-index','-a','-f')
        p=dst/'check.log'
        p.write_bytes(b'existing')
        target=dst/'INT02Build'
        target.mkdir()
        (target/'old').write_bytes(b'cache')
        result=u.upgrade(dst)
        assert result['prior']==u.A and result['source']==u.CANDIDATE
        assert u.upgrade(dst)['prior']==u.CANDIDATE
        assert p.read_bytes()==b'existing' and (target/'old').read_bytes()==b'cache'
        for name,text in c.items():
            assert (dst/name).read_bytes()==text.encode()
        def refuse(path):
            old=path.read_bytes()
            path.write_bytes(old+b'\n')
            try:u.upgrade(dst)
            except ValueError:pass
            else:raise AssertionError('drift')
            path.write_bytes(old)
        refuse(dst/'docs/modules/MODULES.json')
        refuse(dst/port.A/'ordinary_run.rs')
        assert u.upgrade(dst)['prior']==u.CANDIDATE
        cjob=catalog.build(roots['latest'])
        cat=ModuleType('_trial_catalog')
        exec(compile(cjob,'catalog','exec'),cat.__dict__)
        cat.CANDIDATE=u.CANDIDATE
        cat.PUBLIC=u.PUBLIC
        cat.OLD=u.OLD
        cdata=cat.add_root(dst)
        assert cdata['source']==u.CANDIDATE
        assert cat.add_root(dst)==cdata
        # Actual pinned caller lines are provided by the full latest checkout.
        for p,h,q in (
            ('codex-rs/hepta-matrixd/src/chat.rs','f17f6778230181146cf600cb1642753966a89149','apps/hepta-ui-shared/chat_transport.rs'),
            ('codex-rs/hepta-fleet/src/module_catalog.rs','0790a39596629b0d042cd1a343688f9f1cb43400','docs/modules/MODULES.json'),
        ):
            raw=(roots['latest']/p).read_bytes()
            assert port.blob(raw)==h
            (dst/p).parent.mkdir(parents=True,exist_ok=True)
            (dst/p).write_bytes(raw)
            u.git(dst,'add','-f','--',p)
            assert (p,q) in cat.scan(dst)
        print(json.dumps(dict(fixture_only=True,catalog_job_sha256=sha256(cjob).hexdigest(),root_calls=2,apply_and_repeat=True,preserved_log_and_cache=True,
              drift_rejected=2,job_sha256=sha256(job).hexdigest()),sort_keys=True))

if __name__=='__main__':
    run(dict(zip((*port.REVISIONS,'latest'),map(Path,sys.argv[1:5]))))
