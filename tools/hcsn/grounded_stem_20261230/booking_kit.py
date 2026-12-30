"""Low-memory Calc backend. Preserve the original booking_desk policy, JSONL CLI and stdout."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/'booking_desk.sha256').is_file() else HERE.parent/'booking_desk_lab'
PIN='c7cf599940fc49a034257394c695ede72822876586e5a0eb6170fa0289f964ee'
PROGRAM=Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/native/libreoffice-headless/libreoffice/program')


def baseline():
    data=(BASE/'booking_desk.sha256').read_bytes()
    if sha256(data).hexdigest()!=PIN:
        raise ValueError('booking_desk manifest')
    for line in data.decode('ascii').splitlines():
        pin,name=line.split('  ')
        if Path(name).name!=name or sha256((BASE/name).read_bytes()).hexdigest()!=pin:
            raise ValueError('booking_desk file')


baseline()
sys.path.insert(0,str(BASE))
import booking_desk
from booking_desk_gate import require,canonical
from booking_desk_office import read_ods,matrix


class Kit(booking_desk.Calc):
    metrics=[]

    def __init__(self,folder):
        self.root=folder
        self.path=folder/'drafts.ods'
        self.calls=0

    def call(self,source,kind,target):
        original=source.read_bytes()
        out=target/'converted.ods'
        require(not out.exists() and source.name in ('new.fods','drafts.ods'),'private export')
        with TemporaryDirectory(prefix='kit-',dir=self.root) as d:
            env=dict(HOME=d,TMPDIR=d,LD_LIBRARY_PATH=str(PROGRAM),PATH='/usr/bin:/bin',
                     SAL_USE_VCLPLUGIN='svp',SAL_DISABLE_OPENCL='1',SAL_DISABLE_CUPS='1',
                     LANG='C.UTF-8',MAX_CONCURRENCY='1',MALLOC_ARENA_MAX='1',OMP_NUM_THREADS='1')
            self.calls+=1
            child=subprocess.run([sys.executable,'-B',str(HERE/'booking_kit_native.py'),str(source),str(out)],
                                 cwd=d,env=env,capture_output=True,timeout=100)
            success=child.returncode==0 and out.is_file() and not out.is_symlink()
            require(success,'Kit conversion failed, exit '+str(child.returncode)+' '+repr(child.stderr[-180:]))
            require(source.read_bytes()==original,'source changed during conversion')
            self.metrics.append(dict(operation=kind,self_peak_kib=int(child.stdout.strip())))
        return out

    def reopen(self,active):
        cells=read_ods(self.path)
        with TemporaryDirectory(prefix='open-',dir=self.root) as d:
            second=read_ods(self.call(self.path,'reopen-ods',Path(d)))
        require(second==cells==matrix(active),'cold Kit readback')
        return cells


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for role in ('permit','proposal'):
        p.add_argument(role+'_file',type=Path)
        p.add_argument(role+'_pin')
    inputs=vars(p.parse_args())
    Kit.metrics.clear()
    booking_desk.Calc=Kit
    result=booking_desk.run(**inputs)
    require(len(Kit.metrics)==result['calc_launches'],'native process count')
    usage=dict(scope='Linux peak RSS in KiB, separately per process',children=Kit.metrics,
               largest_finished_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
               controller_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               child_address_space_mib=1536,baseline=PIN)
    print(canonical(usage),file=sys.stderr)
    print(canonical(result))


if __name__=='__main__':
    main()
