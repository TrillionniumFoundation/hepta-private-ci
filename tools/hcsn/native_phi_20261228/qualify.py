"""Finite native qualification with independent real and exact rational checks."""
import argparse
from fractions import Fraction as F
import json
import math
import os
from pathlib import Path
import random
import resource
import signal
import subprocess
import sys
import time
import traceback
import mpmath as mp
from core import EXP, INPUT_Q, MAX_WORD, Q, PHI_SYMBOL, SYMBOL, WIDTHS
from runtime import NativeCalls, load, pin, save
from bridge import check as bridge_check, RENEWAL_DIR


def inputs():
    rng = random.Random(20261228)
    words = {MAX_WORD*i//1024 for i in range(1025)} | set(range(513))
    words |= {2**k+d for k in range(29) for d in (-1,0,1) if 0 <= 2**k+d <= MAX_WORD}
    words |= {rng.randrange(MAX_WORD+1) for _ in range(1024)}
    pairs = {(MAX_WORD*i//32,MAX_WORD*j//32) for i in range(33) for j in range(33)}
    for i in range(257):
        a = MAX_WORD*i//256
        pairs |= {(a,a+d) for d in (-2,-1,0,1,2) if 0 <= a+d <= MAX_WORD}
    pairs |= {(rng.randrange(MAX_WORD+1),rng.randrange(MAX_WORD+1)) for _ in range(1024)}
    pairs |= {(b,a) for a,b in pairs}
    return sorted(words),sorted(pairs)


def rational(word):
    y = F(word,Q)
    def polynomial(degree, offset):
        return sum(((-y)**k/math.factorial(k+offset) for k in range(degree+1)),F(0))
    el,eu = polynomial(21,0),polynomial(20,0)
    pl,pu = polynomial(21,1),polynomial(20,1)
    for _ in range(6):
        pl,pu = pl*(1+el)/2,pu*(1+eu)/2
        el,eu = el*el,eu*eu
    return (el,eu),(pl,pu)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--native', required=True)
    ap.add_argument('--sha256', required=True)
    ap.add_argument('--out')
    ap.add_argument('--probe', help='JSON [symbol, [u64 arguments]]')
    args = ap.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if args.probe:
        name,values = json.loads(args.probe)
        fd,library = load(args.native,args.sha256)
        print(json.dumps(dict(native_loaded=True,probe=[name,values])),flush=True)
        print(getattr(library,name)(*values),flush=True)
        os.close(fd)
        return 1
    if not args.out or sys.flags.optimize:
        raise ValueError('new output directory and unoptimized Python required')
    out = Path(args.out); out.mkdir(parents=True,exist_ok=False)
    here = Path(__file__).resolve().parent
    words,pairs = inputs()
    sources = {str(p):pin(p) for p in sorted(here.iterdir()) if p.is_file()}
    for p in (Path(EXP.__file__),RENEWAL_DIR/'native_renewal.py',RENEWAL_DIR/'profile.json',RENEWAL_DIR/'renewal.so.base64'):
        sources[str(p)] = pin(p)
    save(out/'INPUTS.json',dict(phi=words,divided_difference=pairs))
    save(out/'FREEZE.json',dict(sources=sources,native=pin(args.native),inputs=pin(out/'INPUTS.json'),
        frozen_before_native_calls=True,python=sys.version,mpmath=mp.__version__))
    mp.mp.dps = 80
    started,cpu = time.perf_counter(),time.process_time()
    native = NativeCalls(args.native,args.sha256,out)
    rows,certificates,invalid,failures = [],[],[],[]
    observations = {}
    result = dict(schema='hepta.hcsn.native-phi-qualification.v1',status='running')
    try:
        for name,arguments in ((PHI_SYMBOL,[(n,) for n in words]),(SYMBOL,pairs)):
            for values in arguments:
                lower,upper = native.call(name,values)
                if name == PHI_SYMBOL:
                    z = mp.mpf(values[0])/INPUT_Q
                    exact = -mp.expm1(-z)/z if z else mp.mpf(1)
                else:
                    a,b = (mp.mpf(n)/INPUT_Q for n in values)
                    exact = mp.exp(-a) if a == b else (mp.exp(-a)-mp.exp(-b))/(b-a)
                ok = 0 <= lower <= upper <= Q and upper-lower <= WIDTHS[name]
                ok = ok and mp.mpf(lower)/Q <= exact <= mp.mpf(upper)/Q
                midpoint = (lower+upper+1)//2
                row = dict(function=name,words=list(values),lower=lower,upper=upper,width=upper-lower,
                    real_reference=mp.nstr(exact,82),midpoint_error=mp.nstr(abs(mp.mpf(midpoint)/Q-exact),82),ok=bool(ok))
                rows.append(row);observations[(name,tuple(values))]=(lower,upper)
                if not ok:
                    failures.append(row)
        for a,b in pairs:
            if observations[(SYMBOL,(a,b))] != observations[(SYMBOL,(b,a))]:
                raise ArithmeticError('native difference is not symmetric')
            if a == b and observations[(SYMBOL,(a,b))] != native.call(EXP.SYMBOL,(a,)):
                raise ArithmeticError('diagonal differs from existing exp bounds')
        for i in range(33):
            n = MAX_WORD*i//32
            cases = [(PHI_SYMBOL,(n,),rational(n)[1])]
            a,b = n,MAX_WORD-n
            el,eu = rational(min(a,b))[0];pl,pu = rational(abs(a-b))[1]
            cases.append((SYMBOL,(a,b),(el*pl,eu*pu)))
            for name,values,(lower,upper) in cases:
                nl,nu = observations[(name,values)]
                ok = F(nl,Q) <= lower <= upper <= F(nu,Q)
                certificates.append(dict(function=name,words=values,ok=ok,
                    lower=[hex(lower.numerator),hex(lower.denominator)],
                    upper=[hex(upper.numerator),hex(upper.denominator)]))
                if not ok:
                    failures.append(dict(function=name,words=values,error='exact rational enclosure'))
        probes = [(PHI_SYMBOL,[MAX_WORD+1]),(PHI_SYMBOL,[(1<<64)-1]),
                  (SYMBOL,[MAX_WORD+1,0]),(SYMBOL,[0,MAX_WORD+1]),
                  (SYMBOL,[(1<<64)-1,(1<<64)-1]),(EXP.SYMBOL,[MAX_WORD+1])]
        for index,(name,values) in enumerate(probes):
            command = [sys.executable,'-B',str(Path(__file__).resolve()),'--native',str(Path(args.native).resolve()),
                       '--sha256',args.sha256,'--probe',json.dumps([name,values])]
            child = subprocess.run(command,capture_output=True,timeout=10,check=False)
            (out/f'INVALID_{index}.stdout').write_bytes(child.stdout)
            (out/f'INVALID_{index}.stderr').write_bytes(child.stderr)
            expected = (json.dumps(dict(native_loaded=True,probe=[name,values]))+'\n').encode()
            ok = child.returncode == -signal.SIGABRT and child.stdout == expected
            invalid.append(dict(function=name,words=values,returncode=child.returncode,ok=ok))
            if not ok:
                failures.append(invalid[-1])
        if not failures:
            result['renewal_bridge'] = bridge_check(native,out/'renewal')
        result['status'] = 'passed' if not failures else 'failed'
    except BaseException as error:
        result.update(status='failed',error=repr(error),traceback=traceback.format_exc())
    finally:
        native.close(result['status'])
        save(out/'OBSERVATIONS.json',rows)
        save(out/'RATIONAL_CERTIFICATES.json',certificates)
        save(out/'INVALID.json',invalid)
        result.update(failures=failures,returned_exports=native.counts,invalid_native_attempts=len(invalid),
            rational_cases=len(certificates),max_widths={name:max((r['width'] for r in rows if r['function']==name),default=0) for name in (PHI_SYMBOL,SYMBOL)},
            proved_widths=WIDTHS,maximum_midpoint_error=max((float(r['midpoint_error']) for r in rows),default=0),
            wall_seconds=time.perf_counter()-started,own_cpu_seconds=time.process_time()-cpu,
            children_cpu_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
            sources_unchanged=all(pin(p)==identity for p,identity in sources.items()),
            journal=pin(out/'NATIVE_RETURNS.jsonl'),native=pin(args.native),model_training_steps=0,
            production_model_changed=False,independent_machine_refinement_proved=False)
        if not result['sources_unchanged']:
            result['status']='failed'
        save(out/'QUALIFICATION.json',result)
    print(json.dumps(result,sort_keys=True))
    return 0 if result['status']=='passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
