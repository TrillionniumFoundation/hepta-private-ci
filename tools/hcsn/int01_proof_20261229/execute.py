"""Separate concrete execution of the parsed operations and the Euclidean invariant after each step."""
import argparse
from hashlib import sha256
from itertools import product
import json
import struct

from ssa import *


def pack(x,d,t,e):
    return x.to_bytes(16,'big',signed=True)+struct.pack('>qQQ',d,t,e)


def trunc(a,b):
    return (1 if a>=0 else -1)*(abs(a)//b)


def specification(src,n):
    if len(src)!=40 or n!=24:
        return 1,None,None
    x=int.from_bytes(src[:16],'big',signed=True)
    d,t,e=struct.unpack_from('>qQQ',src,16)
    status=2 if abs(x)>M else 3 if abs(d)>H else 4 if not 1<=t<=T else 5 if not e else 0
    if status:
        return status,None,None
    nxt=trunc(t*x+e*d*F,t+e)
    out=nxt.to_bytes(16,'big',signed=True)+struct.pack('>q',trunc(nxt,F))
    return 0,out,((x+M)*t+(d*F+M)*e,t+e)


def apply(ins,env):
    op=ins.op
    vals=tuple(env[k] for k in ins.args)
    if op=='const':
        y=ins.imm
    elif op=='buffer.len':
        y=len(vals[0])
    elif op=='buffer.load.u64.be':
        buf,pos=vals
        need(0<=pos<=len(buf)-8,'load')
        y=int.from_bytes(buf[pos:pos+8],'big')
    elif op=='buffer.store.u64.be':
        buf,pos,word=vals
        need(isinstance(buf,bytearray) and 0<=pos<=len(buf)-8,'write')
        buf[pos:pos+8]=word.to_bytes(8,'big')
        return
    elif op=='select':
        y=vals[1] if vals[0] else vals[2]
    elif op=='bit.not':
        y=~vals[0] & (M-1)
    else:
        a,b=vals
        if op=='int.add.checked':y=a+b
        elif op=='int.sub.checked':y=a-b
        elif op=='int.mul.checked':y=a*b
        elif op=='int.add.wrap':y=(a+b)%M
        elif op=='int.sub.wrap':y=(a-b)%M
        elif op=='int.shr.checked':
            need(0<=b<64,'right shift')
            y=a>>b
        elif op=='int.shl.checked':
            need(0<=b<64,'left shift')
            y=a<<b
        elif op=='bit.or':y=a|b
        elif op=='bit.and':y=a&b
        elif op=='bool.or':y=a or b
        elif op=='bool.and':y=a and b
        elif op=='compare.eq':y=a==b
        elif op=='compare.ne':y=a!=b
        elif op=='compare.lt':y=a<b
        elif op=='compare.le':y=a<=b
        else:raise ValueError(op)
    if ins.sort in INTEGERS:
        need(type(y)==int and 0<=y<1<<WIDTH[ins.sort],('checked range',ins.line))
    else:
        need(type(y)==bool,'boolean')
    env[ins.dest]=y


def number(values):
    return sum(x<<(32*j) for j,x in enumerate(values))


def interpret(p,src,n,*,trace=None):
    status,correct,terms=specification(src,n)
    output=bytearray([165])*n
    args=[src,output]
    block='entry'
    loads=stores=iterations=0
    while block is not None:
        env=dict(zip(p.args[block],args,strict=True))
        if block=='divide':
            k=args[1]
            N,W=terms
            q=number(args[10:13])
            r=number(args[13:])
            need(k==130-iterations>0 and number(args[2:7])==N and number(args[7:10])==W,'bound input')
            need(0<=r<W and 0<=q<=2*M and q*W+r==N>>k,'loop invariant')
        for row in p.code[block]:
            apply(row,env)
            loads+=int(row.op=='buffer.load.u64.be')
            stores+=int(row.op=='buffer.store.u64.be')
        condition,paths=p.edges[block]
        dest,values=paths[0 if condition is None or env[condition] else 1]
        args=[env[k] for k in values]
        if block=='divide':
            j=k-1
            impulse=(N>>j)&1
            decision=int((2*r+impulse)>=W)
            a,b=number(args[-6:-3]),number(args[-3:])
            need((env['v224'],env['v226'],env['v242'],env['v277'],env['v254'],env['v289'])==
                 (j,j//32,impulse,decision,0,0),'chosen bit and carry')
            need(a==2*q+decision and b==2*r+impulse-decision*W and (a,b)==divmod(N>>j,W),'step')
            iterations+=1
            if trace is not None:
                trace.append(dict(counter=k,bit=impulse,subtract=decision,prefix=str(N>>j),
                                  q=str(a),r=str(b),denominator=str(W)))
        block=dest
    need(args==[status] and iterations==(130 if not status else 0) and stores==(0 if status else 3)
         and loads==(0 if status==1 else 5),'termination and status')
    need(bytes(output)==(correct if status==0 else bytes([165])*n),'bytes or unchanged')
    return status,bytes(output)


def samples(repo,p):
    totals={}
    for filename,count in [('hcsn_int01_v2_20261229',96),('hcsn_int01_native_20261229',608)]:
        data=(repo/'research'/filename/'ABI.jsonl').read_bytes()
        pin={96:'0455fd7f1810e61d8fe84a23d4cfeee73dc488b2e38def099c46ea29ea91f473',
             608:'649430af2f0b124ecabc7626ec15ba144e4270282129c20a50093e0f7aa37f72'}[count]
        need(sha(data)==pin and len(data.splitlines())==count,'ABI evidence')
        for line in data.splitlines():
            row=json.loads(line)
            status,out=interpret(p,bytes.fromhex(row['input_hex']),24)
            need(status==0 and out.hex()==row['output_hex'],'actual archived result')
        totals[filename]=count
    examples=[]
    for case in [(M,H,T,M-1),(M,-H,T,M-1)]:
        src=pack(*case)
        frames=[]
        _,out=interpret(p,src,24,trace=frames)
        examples.append(dict(input_hex=src.hex(),output_hex=out.hex(),steps=frames))
    statuses=Counter()
    for x,d,t,e in product([-M-1,-M,-1,0,1,M,M+1],[-H-1,-H,0,H,H+1],[0,1,T,T+1],[0,1,M-1]):
        status,_=interpret(p,pack(x,d,t,e),24)
        statuses[str(status)]+=1
    for a,b in product(range(41),repeat=2):
        if (a,b)!=(40,24):
            status,_=interpret(p,bytes(a),b)
            statuses[str(status)]+=1
    return dict(archived=totals,grid=dict(sorted(statuses.items())),traces=len(examples),
                checked_iterations=130*(sum(totals.values())+statuses['0']+len(examples))),examples


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('repo',type=Path)
    args=a.parse_args()
    print(json.dumps(samples(args.repo,Program(load(args.repo)))[0],indent=2))
