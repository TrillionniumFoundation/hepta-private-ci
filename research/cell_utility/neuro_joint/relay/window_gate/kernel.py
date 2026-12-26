"""Compile the HIA scalar kernel and compare with an independent integer formula."""
import ctypes
from hashlib import sha256
from itertools import product
from math import ceil,floor,isqrt,isfinite
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from prefix import root
from ..model import check


HEPTA = "f33d8da316de8fdf27b504371f1a5310997ff548"
HERE = Path(__file__).resolve().parent
Q = 1<<24
M = Q*Q
FALLBACK,ERROR = Q+1,Q+2


def formula(p,l,h,b):
    if not (0<=p<=Q and 0<=l<=h<=Q and h-l<=1 and 0<=b<=M):
        return ERROR
    lower = max(0,Q-isqrt((Q-h)**2+b))
    upper = min(Q,isqrt(l*l+b))
    return FALLBACK if not b or lower>upper else min(max(p,lower),upper)


def packet(p,q,b):
    p,q = float(p),float(q)
    check(isfinite(p) and isfinite(q) and 0.<=p<=1. and 0.<=q<=1.,"probability")
    check(type(b) is int and 0<=b<=M,"budget")
    return round(p*Q),floor(q*Q),ceil(q*Q),b


def examples():
    rng = Random(2412912)
    invalid = [(Q+1,0,0,1),(0,Q+1,Q+1,1),(1,0,Q+1,0),(0,1,0,M),
               (123,0,2,7),(0,0,0,M+1),((1<<64)-1,0,1,1)]
    limits = [(p,l,h,b) for p,(l,h),b in product(
        (0,1,Q//2,Q-1,Q),((0,0),(0,1),(Q//2,Q//2+1),(Q-1,Q),(Q,Q)),
        (0,1,Q-1,Q,2*Q,M//50,M))]
    cases = list(invalid)+limits
    for _ in range(4096):
        l = rng.randint(0,Q)
        h = min(l+rng.randint(0,1),Q)
        b = rng.choice([rng.randint(0,M),rng.randint(0,2*Q),1<<rng.randint(0,48)])
        cases.append((rng.randint(0,Q),l,h,b))
    return cases,len(invalid)+len(limits)


class Kernel:
    def __init__(self,source):
        tree = Path(source).resolve()
        git = lambda *args:subprocess.check_output(["git","-C",str(tree),*args],text=True).strip()
        check(git("rev-parse","HEAD")==HEPTA and not git("status","--short","--","hepta"),"compiler")
        check(not any(k=="hepta" or k.startswith("hepta.") for k in sys.modules),"fresh process")
        sys.path.insert(0,str(tree))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import execute_program
        from hepta.hia_program_native import build_program_machine
        source = (HERE/"gate.hepta").read_bytes()
        started = perf_counter_ns()
        images = []
        for _ in range(2):
            program = assemble_program(source)
            check(program.scalar_entrypoints==frozenset(("guard","root24")),"exports")
            with TemporaryDirectory(prefix="hia_window_") as directory:
                lib = Path(directory)/"gate.so"
                record = build_program_machine(program,lib,linker="ld")
                raw = lib.read_bytes()
                check(sha256(raw).hexdigest()==record["artifact_sha256"],"image")
                images.append((program.sha256,raw))
                self.lib = ctypes.CDLL(str(lib))
        check(images[0]==images[1],"nondeterministic image")
        self.build_ns = perf_counter_ns()-started
        self.native = self.lib.guard
        self.native.argtypes = (ctypes.c_uint64,)*4
        self.native.restype = ctypes.c_uint64
        self.timing = {"calls":0,"native_ns":0,"formula_ns":0}
        cases,edge = examples()
        start = perf_counter_ns()
        for args in cases:
            check(self.native(*args)==formula(*args),"native check")
        end = perf_counter_ns()
        steps = []
        selected = cases[:edge]+cases[edge:edge+32]
        for args in selected:
            reply = execute_program(program,"guard",list(args))
            check(reply["status"]=="returned" and reply["result"]==formula(*args),"interpreter")
            steps.append(reply["steps"])
        self.test_clock = dict(synthetic=end-start,interpreter=perf_counter_ns()-end)
        self.identity = dict(hepta=HEPTA,core=program.sha256,image=sha256(raw).hexdigest(),
                             size=len(raw),synthetic=len(cases),inputs=root(cases),
                             interpreted=len(selected),max_steps=max(steps))

    def __call__(self,*args):
        t = perf_counter_ns()
        result = self.native(*args)
        u = perf_counter_ns()
        expected = formula(*args)
        v = perf_counter_ns()
        check(result==expected and result!=ERROR,"native disagreement")
        self.timing["calls"] += 1
        self.timing["native_ns"] += u-t
        self.timing["formula_ns"] += v-u
        return result
