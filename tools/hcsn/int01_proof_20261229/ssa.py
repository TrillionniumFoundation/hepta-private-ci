"""Independent strict reader for this HIA v9 program, not a general HIA verifier."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import re
from collections import Counter
from solver import need,sha

HIA='1acda74dd81ec037728239bd0c1b429a43cc6b77773e247c3c82b7990dbbca70'
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_proof_20261229'
B=1<<32
M=B*B
F=1<<37
H=M//F
T=86_400_000_000
MAX=M-1+T
TAGS=['entry','decode','drive','tau','elapsed','product','divide','roundout']+['bad'+str(i) for i in range(1,6)]
HEAD=['hia-asm.v1 hepta.hia.program.v9 temporal_trace_v2',
      'fn temporal_v2_step_be(v0:readbuf,v1:mutbuf) -> (u32) effects(read,write,trap) entry(entry)']
INTEGERS={'u64','usize','u32'}
WIDTH={'u64':64,'usize':64,'u32':32}
ARITH={'int.add.checked','int.sub.checked','int.mul.checked','int.shr.checked','int.shl.checked',
       'int.add.wrap','int.sub.wrap','bit.and','bit.or'}


def load(repo):
    raw=(repo/'tools/hcsn/temporal_hia_20261229/temporal.hepta').read_bytes()
    need(sha(raw)==HIA,'exact source')
    return raw.decode()


def items(text):
    return text.split(',') if text else []


@dataclass(frozen=True)
class Instruction:
    line:int
    dest:str
    sort:str
    op:str
    args:tuple
    imm:int|None


class Program:
    def __init__(self,text):
        lines=text.splitlines()
        need(lines[:2]==HEAD and lines[-1:]==['end'] and text.endswith('\n'),'program header')
        self.args={}
        self.code={}
        self.types={}
        self.control={}
        self.ends={}
        self.lines={}
        self.ops={}
        for i,row in enumerate(lines[2:-1],3):
            if row.startswith('block '):
                name,args=re.fullmatch(r'block (\w+)\((.*)\)',row).groups()
                need(name not in self.args and len(self.args)==len(self.ends),'block structure')
                self.args[name]=[]
                self.code[name]=[]
                self.lines[name]=i
                local={}
                for k in items(args):
                    var,sort=k.split(':')
                    need(var==f'v{len(self.types)}' and sort in INTEGERS|{'mutbuf','readbuf'},'block argument')
                    self.args[name].append(var)
                    local[var]=self.types[var]=sort
                continue
            need(row.startswith('  ') and name not in self.ends,'instruction order')
            cmd=row[2:]
            if cmd.startswith(('branch ','jump ','ret(')):
                self.ends[name]=cmd
                self.control[name]=(i,tuple(re.findall(r'v\d+',cmd)))
                need(all(k in local for k in self.control[name][1]),'terminator scope')
                continue
            m=re.fullmatch(r'(_|v\d+):(\w+) = ([\w.]+)\(([^)]*)\)(?: \{"value":(\d+)\})?',
                           cmd.replace('_ = ','_:void = '))
            need(m is not None,('instruction',i))
            dst,sort,op,inputs,val=m.groups()
            args=tuple(items(inputs))
            sorts=[local[k] for k in args]
            if op=='const':
                ok=not args and sort in INTEGERS and int(val)<1<<WIDTH[sort]
            elif op.startswith('compare.') and op[8:] in ('eq','le','ne','lt'):
                ok=sort=='bool' and len(args)==2 and sorts[0]==sorts[1] and sorts[0] in INTEGERS
            elif op in ('bool.and','bool.or'):
                ok=sort=='bool' and sorts==['bool','bool']
            elif op=='buffer.len':
                ok=sort=='usize' and sorts in (['mutbuf'],['readbuf'])
            elif op=='buffer.load.u64.be':
                ok=sort=='u64' and sorts==['readbuf','usize']
            elif op=='buffer.store.u64.be':
                ok=sort=='void' and sorts==['mutbuf','usize','u64']
            elif op=='select':
                ok=sort=='u64' and sorts==['bool','u64','u64']
            elif op=='bit.not':
                ok=sort=='u64' and sorts==['u64']
            else:
                ok=op in ARITH and sort=='u64' and sorts==['u64','u64']
            need(ok and (val is not None)==(op=='const') and (sort=='void')==(dst=='_'),('signature',i))
            ins=Instruction(i,dst,sort,op,args,None if val is None else int(val))
            self.code[name].append(ins)
            if dst!='_':
                need(dst==f'v{len(self.types)}','unique SSA')
                self.ops[dst]=ins
                local[dst]=self.types[dst]=sort
        need(list(self.args)==TAGS==list(self.ends),'blocks')
        need([self.types[k] for k in self.args['entry']]==['readbuf','mutbuf'],'entry type')
        self.edges={}
        for k,cmd in self.ends.items():
            cond=None
            if cmd.startswith('ret('):
                r=re.fullmatch(r'ret\((v\d+)\)',cmd)[1]
                need(self.types[r]=='u32','return type')
                self.edges[k]=(None,[(None,[r])])
                continue
            z=cmd.split()
            if z[0]=='branch':
                cond=z[1]
                need(len(z)==4 and self.types[cond]=='bool','branch')
                z=z[2:]
            else:
                need(z[0]=='jump' and len(z)==2,'jump')
                z=z[1:]
            targets=[]
            for f in z:
                dest,args=re.fullmatch(r'(\w+)\(([^)]*)\)',f).groups()
                src=items(args)
                need([self.types[v] for v in src]==[self.types[v] for v in self.args[dest]],'edge types')
                targets.append((dest,src))
            self.edges[k]=(cond,targets)

    def counts(self):
        counts=Counter(ins.op for rows in self.code.values() for ins in rows)
        return dict(blocks=len(self.args),operations=sum(counts.values()),opcodes=dict(sorted(counts.items())),
                    terminators=len(self.ends),ssa_values=len(self.types),block_arguments=sum(map(len,self.args.values())))
