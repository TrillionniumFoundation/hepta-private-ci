"""Exact integer expressions for the two fixed HIA numerical kernels and no other inputs."""
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_qproof_20261229'
sys.path.insert(0,str(HERE.parent/'int01_proof_20261229'))
from solver import need,sha,Obligations

B=1<<24
Q=B*B
S=1<<64
D=1<<42
WIDTHS=(12,151)
WRITER='e814c3d5e288353ad0d92e8662b615b95643be33defc04fc2568274471d828bd'
SOURCE={12:'1a786c0b5d0ef755e0c9816c7fd26cb09c4d679159c5aac585ed3030623b527d',
        151:'6ce38bd45a1d72f76b5f9abc9dd2a52a9b6c8a66068c03afa3c921a6ddea3e74'}
BLOCKS={
'entry(w:readbuf,h:readbuf,dst:mutbuf)':'branch ok row(w,h,dst,start,start,zero,zero,zero,zero,zero) badlength()',
'row(ww:readbuf,hh:readbuf,oo:mutbuf,iz:usize,jz:usize,p0:u64,p1:u64,p2:u64,p3:u64,mass:u64)':
 'branch valid sum(ww,hh,oo,iz1,jz1,p0,p1,p2,p3,mass,a,b,c) badentry()',
'sum(w1:readbuf,h1:readbuf,o1:mutbuf,ii:usize,jj:usize,v0:u64,v1:u64,v2:u64,v3:u64,n:u64,x:u64,y:u64,z:u64)':
 'branch finish check(o1,s0,s1,s2,s3,total) row(w1,h1,o1,ii,jj,s0,s1,s2,s3,total)',
'check(ob:mutbuf,r0:u64,r1:u64,r2:u64,r3:u64,sm:u64)':'branch good result(ob,r0,r1,r2,r3) badsum()',
'result(buf:mutbuf,g0:u64,g1:u64,g2:u64,g3:u64)':'ret(success)',
'badlength()':'ret(lengthcode)','badentry()':'ret(rangeerr)','badsum()':'ret(sumerr)'}


def sources(repo):
    w=(repo/'tools/hcsn/analytic_q42_20261229/edit.hepta').read_bytes()
    m=(repo/'tools/hcsn/signed_q48_20261229/mix.hepta').read_bytes()
    short=m.replace(b'1208',b'96').replace(b'2416',b'192')
    need(sha(w)==WRITER and sha(m)==SOURCE[151] and sha(short)==SOURCE[12],'fixed assembly')
    return w.decode(),{12:short.decode(),151:m.decode()}


def parse(text,*,writer=False):
    lines=text.splitlines()
    expected=['hia-asm.v1 hepta.hia.program.v9 joint_signed',
              'fn signed_mix(w:readbuf,h:readbuf,dst:mutbuf) -> (u32) effects(read,write,trap) entry(entry)']
    shape=BLOCKS
    if writer:
        expected=['hia-asm.v1 hepta.hia.program.v8 spectrum_update',
                  'fn edit_mass(old:u64,biased_delta:u64) -> (u64) effects(trap) entry(entry)']
        shape={'entry(old:u64,biased_delta:u64)':'ret(updated)'}
    need(lines[:2]==expected and lines[-1]=='end','signature')
    blocks={}
    seen=set()
    body=lines[2:-1]
    for heading,terminal in shape.items():
        need(body.pop(0)=='block '+heading,'edge '+heading)
        name=heading.split('(')[0]
        ops=[]
        while body and body[0].startswith('  ') and ' = ' in body[0]:
            item=body.pop(0)
            match=re.fullmatch(r'  (\w+)(?::(\w+))? = ([\w.]+)\(([\w,]*)\)(?: \{"value":([0-9]+)\})?',item)
            need(match is not None,item)
            dest,ty,op,operands,value=match.groups()
            need(dest=='_' or dest not in seen,dest)
            seen.add(dest)
            need((op=='const')==(value is not None),op)
            ops.append((dest,ty,op,operands.split(',') if operands else [],int(value) if value else None))
        need(body.pop(0)=='  '+terminal,terminal)
        blocks[name]=ops
    need(not body,'whole input')
    return blocks


def terms(names):
    return [f'(declare-const {v} Int)' for v in names.split()]


def bound(name,lo,hi):
    return f'(and (<= {lo} {name}) (<= {name} {hi}))'


def eq(a,b):
    return f'(= {a} {b})'


def polynomial(prefix):
    return '(+ '+' '.join(f'(* {B**i} {prefix}{i})' for i in range(4))+')'


class Block:
    def __init__(self,ops):
        self.defs=[]
        self.claims=[]
        self.stores=[]
        self.incoming=[]
        self.operations=[]
        constants={}
        simple={'int.add.checked':'+','int.mul.checked':'*','int.sub.checked':'-',
                'compare.eq':'=','compare.ne':'distinct','compare.le':'<=','compare.lt':'<',
                'bool.and':'and','bool.or':'or','select':'ite'}
        for key,ty,op,args,val in ops:
            self.operations.append(op)
            if op=='const':
                need(ty in ['u64','u32','usize'] and 0<=val<(1<<32 if ty=='u32' else S),'constant')
                constants[key]=val
                expr=str(val)
            elif op in simple:
                expr=f'({simple[op]} {" ".join(args)})'
            elif op=='buffer.len':
                need(args[0] in ['w','h','dst'],'length')
                expr='len_'+args[0]
            elif op=='buffer.load.u64.le':
                self.incoming.append((key,*args))
                expr='word_'+key
            elif op=='buffer.store.u64.le':
                need(key=='_' and ty is None and args[0]=='buf','destination')
                self.stores.append((constants[args[1]],args[2]))
                continue
            elif op in ('int.shl.checked','int.shr.checked'):
                count=constants[args[1]]
                need(0<=count<64,'constant shift')
                expr=f'({"*" if op=="int.shl.checked" else "div"} {args[0]} {1<<count})'
            elif op=='bit.and':
                mask=constants[args[1]]
                need(mask>0 and mask&(mask+1)==0,'low mask')
                expr=f'(mod {args[0]} {mask+1})'
            elif op=='bit.or':
                # Integer addition implements OR only after proving disjoint supports.
                low,high,width={'y2':('yb','yc',16),'residue':('d0','left',24)}[key]
                need(set(args)=={low,high},'OR positions')
                self.claims.extend([bound(low,0,2**width-1),eq(f'(mod {high} {2**width})',0)])
                expr=f'(+ {low} {high})'
            else:
                raise ValueError(op)
            sort='Bool' if ty=='bool' else 'Int'
            self.defs.append(f'(define-fun {key} () {sort} {expr})')
            if op.startswith(('int.','bit.')) or op=='select':
                self.claims.append(bound(key,0,S-1))
