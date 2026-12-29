"""Sealed analytic integer solver and original event-driven HIA guard. CPU only."""
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
import base64
import ctypes as C
import gc
import itertools
import json
import lzma
import os
import resource
import subprocess
import sys
import time
import traceback


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return sha256(b).hexdigest()


def load(name):
    return json.loads(Path(name).read_bytes())


def verify():
    lock=load('FREEZE.json')
    for name,item in lock['files'].items():
        b=Path(name).read_bytes()
        need(len(b)==item['bytes'] and digest(b)==item['sha256'],'frozen input')
    need(digest(Path('science.py').read_bytes())==lock['science_sha256'],'source')
    return lock


def prepare(catalog):
    import importlib.util
    for k,pin in catalog['compiler']['files'].items():
        spec = importlib.util.find_spec(k[:-3].replace('/','.'))
        b=Path(spec.origin).read_bytes()
        need(len(b)==pin['bytes'] and digest(b)==pin['sha256'],'HIA implementation')
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    from hepta.hia_program import verify_program
    from hepta.hia_program_runtime import execute_program
    # Reuse the original comparison and message protocol verbatim.
    source=Path('delta26.py').read_text()
    block=source[source.index('def vm_and_native'):source.index('def run(base):')]
    ns=dict(C=C,sha256=sha256,subprocess=subprocess,need=need,GUARD='budget_guard.hia',
            assemble_program=assemble_program,verify_program=verify_program,execute_program=execute_program)
    exec(compile(block,'delta26-pinned.py','exec'),ns)
    root=Path.cwd()
    so=root/'libguard.so'
    r=build_core(assemble_program(Path('budget_guard.hia').read_bytes()),so,backend='native',kind='shared')
    prior=catalog['prior_artifact']
    need(r['ok'] and r['artifact_sha256']==digest(so.read_bytes())==prior['artifact_sha256'],'guard emission')
    for k in ('core_sha256','artifact_bytes','implementation_sha256','machine_text_bytes','profile','target'):
        need(r[k]==prior[k],'guard '+k)
    need(digest(Path('events.cpp').read_bytes())=='585b03e9c3e3331189a85cb74904026acfa67175a07de4b3a26f4ca570ab04a8',
         'event host')
    subprocess.run(['g++','-std=c++17','-O2','-Werror','-Wall','-Wextra','events.cpp',
                    '-L.','-Wl,-rpath,$ORIGIN','-lguard','-o','host'],check=True,timeout=30)
    return ns,C.CDLL(str(so)),dict(artifact=prior,host_sha256=digest(Path('host').read_bytes()),
             compiler=subprocess.check_output(['g++','-dumpfullversion'],text=True).strip())


class Tap:
    def __init__(self,base,log):
        self.base,self.log=base,log
    def write(self,x):
        n=self.base.write(x)
        need(n==len(x),'write')
        self.log.extend(x)
        return n
    def readline(self,n):
        x=self.base.readline(n)
        self.log.extend(x)
        return x
    def flush(self):
        self.base.flush()
    def read(self):
        return self.base.read()
    def close(self):
        self.base.close()


def real(ns,lib,plans):
    root=Path.cwd()
    cases=[]
    for _,k,q in plans:
        rem=k-sum(q[0])
        for i,x in enumerate(q):
            initial=rem if i else k
            cases.append(dict(arguments=[initial,*x],expected={'values':[initial-sum(x)]}))
    pure=ns['vm_and_native'](root,lib,cases)
    def execute(mode,fn):
        session=ns['Session'](root/'host',mode)
        log=bytearray()
        session.io.stdin=Tap(session.io.stdin,log)
        session.io.stdout=Tap(session.io.stdout,log)
        try:
            details=fn(session)
            result=session.finish()
            need(result['transcript']==digest(log),'stream')
            result.update(details=details,log_b85=base64.b85encode(lzma.compress(bytes(log),preset=3)).decode('ascii'))
            return result
        finally:
            session.close()
    primary=execute('real',lambda h:ns['episodes'](h,plans))
    base=execute('real',lambda h:ns['controls'](h,0))
    shift=execute('intervene',lambda h:ns['controls'](h,1))
    invalid=execute('real',ns['order'])
    need(base['transcript']!=shift['transcript'] and primary['rejected']==0,'controls')
    need(pure['cases']==2610 and primary['messages']==5220 and primary['abi_calls']==4698 and
         primary['details']['deadlines']==522 and primary['details']['reveals']==2088,'events')
    return dict(pure=pure,main=primary,base=base,shift=shift,invalid=invalid)


def run():
    begin=time.perf_counter()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(2**31,2**31))
    need(__debug__ and len(os.sched_getaffinity(0))==1 and not os.environ.get('CUDA_VISIBLE_DEVICES'),'CPU')
    verify()
    import interval
    catalog=load('SOURCES.json')
    cfg=load('PRE_RUN.json')
    old=load('OLD_GRID.json')['heldout_cartesian']
    new=load('NEW_GRID.json')
    old_rows=list(itertools.product(old['budget'],old['deadline_probability'],old['service_cost']))+[(1.,.35,.15)]
    fresh=list(itertools.product(new['budget'],new['deadline'],new['cost']))
    contexts=old_rows+fresh
    need(len(contexts)==len(set(contexts))==85,'profiles')
    table=[(i,k) for i in range(85) for k in new['old_k' if i<37 else 'new_k']]
    table += [(i,k) for i in cfg['large_index'] for k in cfg['units_large']]
    need(len(table)==len(set(table))==522,'workload')
    invalid=[(contexts[0],0),(contexts[0],2**32),(contexts[0],True),((2.1,.5,0),7),
             ((1,.5,1.1),7),((1,.1,.5),7),((1,.9,.5),7)]
    denied=0
    for c,k in invalid:
        try:
            interval.solve(c,k)
        except ValueError:
            denied+=1
    vals=[1,2,2,1]
    _,tie_upper,resolved=interval.integer_peak(lambda i:interval.Interval(vals[i]),0,3)
    need(denied==len(invalid) and not resolved and tie_upper>=2,'invalid input')
    initial=time.perf_counter()
    rows=[]
    plans=[]
    defects=[]
    for n,(i,k) in enumerate(table):
        small=n<458
        result=interval.solve(contexts[i],k,digits=48,exhaustive=small)
        repeat=None if small else interval.solve(contexts[i],k,digits=80)
        if repeat and max(D(result['lower']),D(repeat['lower']))>min(D(result['upper']),D(repeat['upper'])):
            defects.append([n,'enclosure mismatch'])
        for x in [result]+([repeat] if repeat else []):
            if D(x['upper_regret'])>D(cfg['thresholds']['absolute_upper_regret']) or x['target_calls']>65 or x['evaluated_totals']>248:
                defects.append([n,'regret or work'])
        y=result['add_target']
        q=[list(result['early'])]+[[t if j==l else 0 for j in range(4)] for l,t in enumerate(y)]
        need(all(sum(q[0])+sum(a)<=k for a in q[1:]) and min(itertools.chain.from_iterable(q))>=0,'feasible')
        plans.append((i,k,q))
        rows.append(dict(i=i,k=k,solution=result,repeat=repeat))
        if not n%32:
            gc.collect()
    sealed=json.dumps(plans,separators=(',',':')).encode('ascii')
    with Path('CHOSEN.json').open('xb') as f:
        f.write(sealed)
        f.flush()
        os.fsync(f.fileno())
    selected=time.perf_counter()
    ns,lib,build=prepare(catalog)
    built=time.perf_counter()
    host=real(ns,lib,plans)
    finished=time.perf_counter()
    verify()
    need(Path('CHOSEN.json').read_bytes()==sealed,'plans changed')
    report=dict(ok=not defects,defects=defects,profile_count=len(contexts),small=458,large=64,guard_denials=denied,
                ambiguity_control=True,plans_sha256=digest(sealed),input_freeze=digest(Path('FREEZE.json').read_bytes()),
                build=build,python=sys.version.split()[0],training_steps=0,updates=0,
                timing=dict(setup=initial-begin,solve_and_exhaust=selected-initial,build=built-selected,
                            vm_native_and_host=finished-built),
                rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    encoded=json.dumps(rows,sort_keys=True,separators=(',',':')).encode('ascii')
    report['rows_sha256']=digest(encoded)
    return dict(report=report,rows_b85=base64.b85encode(lzma.compress(encoded,preset=4)).decode('ascii'),host=host)


if __name__=='__main__':
    try:
        print(json.dumps(run(),allow_nan=False,separators=(',',':')))
    except Exception as exc:
        print(json.dumps(dict(error=type(exc).__name__,frames=[[Path(f.filename).name,f.lineno]
              for f in traceback.extract_tb(exc.__traceback__)[-9:]])))
        sys.exit(1)
