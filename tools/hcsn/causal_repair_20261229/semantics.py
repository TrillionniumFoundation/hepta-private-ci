"""Local masked HIA comparison repairs. Only constant author-written templates run."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from importlib.util import find_spec
import json
import math
import operator
import os
from pathlib import Path
import re


def require(ok, message):
    if not ok:
        raise ValueError(message)


# Use the public Python reference implementation only, never a selected image.
require(not any(k.startswith('HEPTA_HIA_') and v for k,v in os.environ.items()), 'unselected compiler required')
COMPILER = {
    'hia_agent_assembly.py':'2c7c2a62ec3a118f7118bc586adc6dd53ce38c9a51f7997548a0f887c9b6f2a7',
    'hia_program.py':'be01d89f00518a23ebd229a6fa906fec9fac00607f4b451b501a37c8b61ede11',
    'hia_program_runtime.py':'db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0',
    'hia_opcodes.py':'89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75',
    'hia_schema.py':'5fcd97ac08de8ab618f047a47388e15c543c0ec7ac109cb9666eedae670e067d',
    'hia_execution_observation_selection.py':'6c1d40e0d821b2a7c1205f3b8ef878033b4f398d785c773960920962904f679d'}
spec = find_spec('hepta')
require(spec is not None, 'set PYTHONPATH to the reference Hepta checkout')
base = Path(spec.origin).resolve().parent
for file, expected in COMPILER.items():
    require(sha256((base/file).read_bytes()).hexdigest()==expected, 'mismatched compiler '+file)

from hepta.hia_agent_assembly import assemble_program
from hepta.hia_opcodes import opcode_spec, check_instruction, OpcodeRejected
from hepta.hia_program_runtime import execute_program

OPS = ('eq','ne','lt','ge','gt','le')
ORACLE = (operator.eq,operator.ne,operator.lt,operator.ge,operator.gt,operator.le)
SCHEMAS = ('hepta.hia.program.v8','hepta.hia.program.v9')
WIDTHS = dict(u8=8,u16=16,u32=32,u64=64,usize=64)
TYPES = ('u32','u64','usize')
LINE = re.compile(r'\s*(\w+):(\w+) = ([.\w]+)\(([^)]*)\)(.*)')
HOLE = re.compile(r'(\s*\w+:bool = compare\.)\?(\(\w+,\s*\w+\))')
GLOBAL = ((0,0),(0,1),(1,0))


@dataclass(frozen=True)
class Site:
    schema: str
    typ: str
    masked: str
    witnesses: tuple


def interval(typ, op=None, args=(), tail=''):
    if typ not in WIDTHS:
        return None
    cap = (1 << WIDTHS[typ])-1
    if op == 'const':
        n = json.loads(tail)['value']
        require(type(n) is int and 0 <= n <= cap, 'const range')
        return n,n
    if op == 'int.cast' and args[0] is not None:
        lo,hi = args[0]
        if hi <= cap:
            return lo,hi
        if lo==hi and json.loads(tail)['mode']=='wrap':
            return lo%(cap+1),lo%(cap+1)
    return 0,cap


def witnesses(a,b,same):
    """One point per feasible ordering in the local interval overapproximation."""
    x,y = a
    u,v = b
    points = []
    if max(x,u) <= min(y,v):
        z = max(x,u)
        points.append((z,z))
    if not same and x < v:
        points.append((x,max(u,x+1)))
    if not same and y > u:
        points.append((max(x,u+1),u))
    require(points and all(x<=p<=y and u<=q<=v for p,q in points), 'bad witness')
    return tuple(points)


def sites(text):
    """Read inert text by basic block. Never pass a source line to the interpreter."""
    lines = text.splitlines()
    header,schema,_ = lines[0].split()
    require(header=='hia-asm.v1' and schema in SCHEMAS,'schema')
    defs = {}
    for no, line in enumerate(lines,1):
        if line.startswith(('fn ', 'block ')):
            defs = {n:(t,interval(t)) for n,t in re.findall(r'(\w+):(\w+)',line)}
            continue
        m = LINE.fullmatch(line)
        if not m:
            require(' = compare.' not in line, 'unsupported comparison')
            continue
        var, typ, op, arguments, tail = m.groups()
        args = [n.strip() for n in arguments.split(',') if n.strip()]
        if op.startswith('compare.'):
            require(typ=='bool' and len(args)==2 and not tail,'comparison shape')
            x,y = args
            t,a = defs[x]
            u,b = defs[y]
            require(t==u and t in TYPES, 'unsupported signature')
            masked = line[:m.start(3)]+'compare.?'+line[m.end(3):]
            require(HOLE.fullmatch(masked), 'unsupported mask')
            yield no, Site(schema,t,masked,witnesses(a,b,x==y)), OPS.index(op[8:]), line
        defs[var] = typ, interval(typ,op,[defs.get(x,(None,None))[1] for x in args],tail)


def suggest(masked, probabilities, budget=6):
    """Input is only the masked line and a distribution. Stable ties follow OPS."""
    require(type(budget) is int and 1<=budget<=6, 'budget')
    match = HOLE.fullmatch(masked)
    require(match and len(probabilities)==6 and all(math.isfinite(p) and p>=0 for p in probabilities)
            and abs(sum(probabilities)-1)<1e-10, 'mask or probability')
    order = sorted(range(6),key=lambda i:-probabilities[i])
    return [(i,match[1]+OPS[i]+match[2]) for i in order[:budget]]


def accepted(schema, left, right, op):
    require(schema in SCHEMAS and op in OPS, 'invalid opcode')
    try:
        check_instruction(opcode_spec('compare.'+op,schema),[left,right],['bool'],{})
        return True
    except OpcodeRejected:
        return False


@lru_cache(maxsize=36)
def template(schema,typ,op):
    # Every interpolated token is selected from a closed constant set.
    require(schema in SCHEMAS and typ in TYPES and op in OPS, 'template outside whitelist')
    return assemble_program(f"""hia-asm.v1 {schema} local_compare
fn cmp(x:{typ},y:{typ}) -> (bool) effects() entry(main)
block main(x:{typ},y:{typ})
  r:bool = compare.{op}(x,y)
  ret(r)
end
""")


@lru_cache(maxsize=None)
def probe(schema,typ,op,x,y):
    require(typ in TYPES and all(type(v) is int and 0<=v<1<<WIDTHS[typ] for v in (x,y)), 'probe range')
    trusted = template(schema,typ,op)
    result = execute_program(trusted,'cmp',[x,y],max_steps=8,max_heap_bytes=0,max_call_depth=1)
    require(result['status']=='returned' and result['steps']==3 and
            result['resources']['allocation_attempts']==0 and result['resources']['live_bytes']==0,
            'interpreter contract')
    require(result['result'] is ORACLE[OPS.index(op)](x,y), 'reference differs from Python relation')
    return result['result']


def verify_patch(site, opcode, checks):
    """Return one Boolean and the short-circuit probe count. Never inspect the hidden operator."""
    require(type(opcode) is int and 0<=opcode<6,'opcode')
    if not accepted(site.schema,site.typ,site.typ,OPS[opcode]):
        return False,0
    for n,(x,y,want) in enumerate(checks,1):
        if probe(site.schema,site.typ,OPS[opcode],x,y) is not want:
            return False,n
    return True,len(checks)
