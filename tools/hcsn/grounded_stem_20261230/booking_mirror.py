"""Recovery with two separately restorable local directories. Synthetic closed-world fixture."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from booking_mirror_worker import REC_PIN,offline
from booking_recovery import Trial,require,files
import booking_recovery
# Instrument the synthetic origin subprocess only. The stored recovery source remains untouched.
booking_recovery.WORKER=Path(__file__).resolve().with_name('booking_mirror_office.py')

WORKER=Path(__file__).resolve().with_name('booking_mirror_worker.py')


def folders(base,tag):
    return base/('case-'+tag),base/('witness-'+tag)


def duplicate(a,b,root,tag):
    first,second=folders(root,tag)
    shutil.copytree(a,first)
    shutil.copytree(b,second)
    first.chmod(0o700)
    second.chmod(0o700)
    return first,second


def run(root):
    a,b=folders(root,'origin')
    a.mkdir(mode=0o700)
    b.mkdir(mode=0o700)
    trial=Trial()
    steps=[]
    def pair(one,two,op,expected,halt=None):
        prior=[files(one),files(two)]
        with tempfile.TemporaryDirectory(prefix='home-',dir=root) as tmp:
            p=subprocess.Popen([sys.executable,'-B',str(WORKER),op],cwd=one,
                               stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                               env=dict(HOME=tmp,TMPDIR=tmp,LANG='C.UTF-8',PATH='/usr/bin:/bin'))
            try:
                raw,err=p.communicate(timeout=60)
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()
            require(p.returncode==(73 if halt else 0),'worker failure '+repr(err[-400:]))
            result=json.loads(raw)
            require(result.pop('pid')==p.pid and p.pid not in trial.pids,'process reuse')
            trial.pids.add(p.pid)
            require(result['result']==expected,'unexpected state')
            after=[files(one),files(two)]
            same=[old==new for old,new in zip(prior,after)]
            if halt:
                require(result['reason']==halt and all(same),'fault write')
            else:
                require(not result['publishes'] and not result['office'],'repeat Office action')
            e=dict(trial=one.name[5:],op=op,unchanged=same,**result)
            steps.append(e)
            return e

    audit=root/'office.jsonl'
    try:
        trial.launch(a,'published','published',kill=True)
        trial.launch(a,'recover','adopted_existing')
    finally:
        if audit.is_file():
            print(audit.read_text('utf8'),file=sys.stderr,flush=True)
    pair(a,b,'initialize','initialized')
    normal=pair(a,b,'recover','active')
    a0,b0=duplicate(a,b,root,'old')
    # Begin a trusted synthetic withdrawal. B is durably fenced before removing the draft.
    pair(a,b,'fence','withdrawal_requested')
    trial.launch(a,'withdraw','removed',kill=True)
    a1,b1=duplicate(a,b,root,'partial')
    pair(a,b,'recover','withdrawn')
    a2,b2=duplicate(a,b,root,'finished')
    require('drafts.ods' not in files(a2),'live final primary')
    end=[files(a),files(b)]
    # Nine possible joint images from three historic phases of the same transaction.
    for i,original in enumerate((a0,a1,a2)):
        for j,second in enumerate((b0,b1,b2)):
            x,y=duplicate(original,second,root,'grid'+str(i)+str(j))
            expected='withdrawn' if i+j else 'active'
            first=pair(x,y,'recover',expected)
            require(first['before']==[i,j],'wrong initial phase')
            again=pair(x,y,'recover',expected)
            require(again['unchanged']==[True,True] and again['after']==first['after'],'not idempotent')
            if i+j:
                require(files(x)==files(a2) and files(y)==files(b2),'different final bytes')
            else:
                # Byte-for-byte recreation of both old stores, including the old workbook.
                require(files(x)==files(a0) and files(y)==files(b0),'not old image')
                require({k:v for k,v in first.items() if k!='trial'}==
                        {k:v for k,v in normal.items() if k!='trial'},'unexpected distinction')
    # Missing or inconsistent claims must never be repaired from one side alone.
    x,y=duplicate(a0,b2,root,'missing-record')
    (y/'w1.json').unlink()
    pair(x,y,'recover','halt','witness gap')
    x,y=duplicate(a0,b2,root,'missing-witness')
    for p in y.iterdir():
        p.unlink()
    pair(x,y,'recover','halt','witness gap')
    x,y=duplicate(a0,b0,root,'different-image')
    path=y/'w0.json'
    obj=json.loads(path.read_bytes())
    obj['image']='0'*64
    path.write_text(json.dumps(obj,separators=(',',':'),sort_keys=True)+'\n')
    pair(x,y,'recover','halt','foreign witness')
    x,y=duplicate(a0,b0,root,'different-batch')
    path=y/'w0.json'
    obj=json.loads(path.read_bytes())
    obj['claim']['indices'].pop()
    path.write_text(json.dumps(obj,separators=(',',':'),sort_keys=True)+'\n')
    pair(x,y,'recover','halt','foreign witness')
    x,y=duplicate(a0,b2,root,'missing-active-file')
    (x/'drafts.ods').unlink()
    pair(x,y,'recover','halt','missing active workbook')
    x,y=duplicate(a2,b0,root,'revived-file')
    (x/'drafts.ods').write_bytes((a0/'drafts.ods').read_bytes())
    pair(x,y,'recover','halt','orphan file')
    x,y=duplicate(a2,b2,root,'changed-last-link')
    (y/'w2.json').write_bytes(b'{}')
    pair(x,y,'recover','halt','foreign witness')
    require(end==[files(a),files(b)],'main fixture changed')
    observations=[json.loads(line) for line in audit.read_bytes().splitlines()]
    return dict(schema='booking.mirror.fixture.v1',baseline=REC_PIN,synthetic=True,delivery=False,
                office=[{k:x[k] for k in ('kind','returncode','regular')} for x in observations],
                origins=trial.trace,steps=steps,workers=len(trial.pids))


if __name__=='__main__':
    os.umask(0o077)
    offline()
    with tempfile.TemporaryDirectory(prefix='booking-recover-') as d:
        result=run(Path(d))
    print(json.dumps(result,separators=(',',':'),sort_keys=True))
