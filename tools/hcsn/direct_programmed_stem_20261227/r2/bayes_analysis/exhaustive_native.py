"""Exhaust every valid input of one pinned HIA Q24 artifact on CPU."""
import argparse
import ctypes as ct
import fcntl
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from ..dynamics.hia_bayes import native_bayes

S=1<<24


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition,detail):
    # Proof checks must remain active even when Python is invoked with -O.
    if not condition:raise ValueError(detail)


def sealed_identity(native):
    required=fcntl.F_SEAL_SEAL|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_GROW|fcntl.F_SEAL_WRITE
    actual=fcntl.fcntl(native._fd,fcntl.F_GET_SEALS)
    require(actual&required==required,'required native memfd seals missing')
    size=os.fstat(native._fd).st_size;blob=os.pread(native._fd,size,0)
    require(len(blob)==size,'short native memfd identity read')
    digest=hashlib.sha256(blob).hexdigest()
    require(digest==native.identity['native_sha256'],'sealed native bytes differ')
    return dict(required_seals=required,actual_seals=actual,bytes=size,sha256=digest)


def rational(weights,r,a,o):
    w=weights[4*(2*a+o):4*(2*a+o)+4];j=[]
    for k in range(2):
        value=Fraction((S-r)*w[k]+r*w[k+2],S)+Fraction(1,2)
        j.append(value.numerator//value.denominator)
    value=Fraction(j[1]*S,sum(j))+Fraction(1,2)
    return value.numerator//value.denominator


def qualify(bundle,pin,out):
    out.mkdir(parents=True,exist_ok=False)
    native=native_bayes.NativeBayes(bundle,pin)
    binding_bytes=(bundle/'binding.json').read_bytes()
    require(hashlib.sha256(binding_bytes).hexdigest()==pin,'oracle binding bytes changed')
    binding=json.loads(binding_bytes)
    profile_bytes=(bundle/'profile.json').read_bytes()
    profile_sha=hashlib.sha256(profile_bytes).hexdigest()
    require(profile_sha==binding['files']['profile.json'],'oracle profile is not bound to native bytes')
    profile=json.loads(profile_bytes)
    weights=[v for a in profile['event_weights_q24'] for o in a for row in o for v in row]
    require(profile['scale']==S and len(weights)==16,'unexpected oracle profile shape')
    require(all(type(w) is int and 0<=w<=S for w in weights),'invalid oracle weight')
    sealed_before=sealed_identity(native)
    source=Path(__file__).with_name('exhaustive_oracle.c');library=out/'oracle.so'
    command=['cc','-std=c11','-O2','-fPIC','-shared','-Wall','-Wextra','-Werror',str(source),'-o',str(library)]
    build=subprocess.run(command,capture_output=True,text=True,timeout=30)
    (out/'build.json').write_text(json.dumps(dict(command=command,exit_code=build.returncode,
        stdout=build.stdout,stderr=build.stderr,compiler=subprocess.check_output(['cc','--version'],text=True)),indent=2)+'\n')
    if build.returncode:raise RuntimeError(build.stderr)
    oracle=ct.CDLL(str(library));verify=oracle.verify_batch
    verify.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint64),ct.c_uint64,ct.c_uint64,
                     ct.c_uint64,ct.c_uint64,ct.POINTER(ct.c_uint64)];verify.restype=ct.c_int
    w=(ct.c_uint64*16)(*weights);result=(ct.c_uint64*6)()
    native_address=ct.cast(native._function,ct.c_void_p)
    cross_checks=[]
    for a in range(2):
        for o in range(2):
            for r in (0,1,S//3,S//2,S-1,S):
                require(verify(native_address,w,r,r+1,a,o,result)==0,'cross-check status')
                expected=rational(weights,r,a,o)
                require(result[0]==1 and result[1]==0 and result[5]==expected,'C/native/Fraction cross-check differs')
                cross_checks.append(dict(ready=r,action=a,observation=o,expected=expected))
    require(verify(ct.cast(oracle.zero_output,ct.c_void_p),w,0,16,0,0,result)==0,'negative-control status')
    require(result[0]==16 and result[1]==16,'negative control did not detect all wrong outputs')
    report=dict(schema='hepta.hcsn.q24-exhaustive-native.v1',passed=False,
        native_identity=dict(native.identity),source_sha256=sha(source),runner_sha256=sha(__file__),
        loader_sha256=sha(native_bayes.__file__),oracle_binary_sha256=sha(library),profile_sha256=profile_sha,
        platform=platform.platform(),negative_control_mismatches=16,
        python=dict(executable=sys.executable,version=sys.version,optimization=sys.flags.optimize),
        native_snapshot_before=sealed_before,python_fraction_cross_checks=len(cross_checks),fraction_cases=cross_checks,
        domain=dict(ready=[0,S],action=[0,1],observation=[0,1]),batches=[])
    started=time.perf_counter()
    try:
        for a in range(2):
            for o in range(2):
                for lo in range(0,S+1,1<<20):
                    hi=min(lo+(1<<20),S+1);before=time.perf_counter()
                    status=verify(native_address,w,lo,hi,a,o,result)
                    row=dict(action=a,observation=o,begin=lo,end_exclusive=hi,status=status,
                        checked=int(result[0]),mismatches=int(result[1]),first_mismatch=list(result)[2:5],
                        output_sum=int(result[5]),seconds=time.perf_counter()-before)
                    report['batches'].append(row)
                    require(status==0 and result[0]==hi-lo and result[1]==0,row)
                print(json.dumps(dict(action=a,observation=o,checked=S+1,mismatches=0)),flush=True)
        report['checked']=sum(r['checked'] for r in report['batches'])
        require(report['checked']==4*(S+1),'valid domain coverage differs')
        report['native_snapshot_after']=sealed_identity(native)
        require(report['native_snapshot_after']==sealed_before,'sealed native identity changed')
        report.update(passed=True,mismatches=0)
    finally:
        report['seconds']=time.perf_counter()-started
        report['scope']='Exhaustive actual execution on the declared valid finite domain; not an installed Safe Core lowering proof, invalid-u64-domain proof or hardware fault guarantee.'
        (out/'QUALIFICATION.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('bundle','binding-sha256','output'):parser.add_argument('--'+name,required=True)
    args=parser.parse_args();r=qualify(Path(args.bundle),args.binding_sha256,Path(args.output))
    print(json.dumps({k:r[k] for k in ('passed','checked','seconds')}))
