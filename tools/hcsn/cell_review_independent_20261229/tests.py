"""Negative controls exercise the numerical checks after identity verification."""
from pathlib import Path
import struct
import sys
import check as c


def rejected(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError('malformed input accepted')


def perturb(mapping,key,index,fn):
    old = mapping[key]
    def edit(a,p):
        if not p:
            return a+.02
        k = p[0]
        return a[:k]+(edit(a[k],p[1:]),)+a[k+1:]
    mapping[key] = edit(old,index)
    try:
        rejected(fn)
    finally:
        mapping[key] = old


def run(*roots):
    d = c.inputs(*roots)
    c.continuous(d)
    c.physical_recheck(d)
    h = b"{'descr':'<f8', 'fortran_order':False, 'shape':(1,)}"
    prefix = b'\x93NUMPY\x01\x00'+len(h).to_bytes(2,'little')+h
    rejected(lambda:c.npy(prefix+struct.pack('<d',float('nan'))))
    rejected(lambda:c.npy(prefix+b'\0'))
    rejected(lambda:c.npy(prefix.replace(b'<f8',b'|O8')+b'\0'*8))
    rejected(lambda:c.evaluate((1,.35,.15),c.sym(.1,.7)))
    rejected(lambda:c.evaluate((1,.35,.15),c.sym(.1,-.1)))
    rejected(lambda:c.read(Path(__file__),'0'*64))
    for obj,key,path in [(d['weights'][0],'b1',(5,)),(d['q'],'conditional_z',(0,3)),
                         (d['q'],'slsqp_q',(0,0,0,1)),(d['q'],'late_only_q',(0,0,1,1))]:
        perturb(obj,key,path,lambda:c.continuous(d))
    for k,path in [('raw_actual_final',(0,0,0)),('refined_actual_z',(1,1)),
                   ('raw_actual_gradient',(1,2)),('raw_directional_fd',(0,))]:
        perturb(d['physical'],k,path,lambda:c.physical_recheck(d))
    d['report']['seeds'][0]['slsqp'][0]['optimizer_success'] = False
    rejected(lambda:c.continuous(d))
    d['report']['seeds'][0]['slsqp'][0]['optimizer_success'] = True
    perturb(d['scores'],'oracle_value',(0,0),lambda:c.check_oracles(d))
    perturb(d['grid'],'regret',(0,0,0,0),lambda:c.integer(d))
    print('17 negative controls rejected')


if __name__=='__main__':
    roots = list(map(Path,sys.argv[1:]))
    run(*(roots*3 if len(roots)==1 else roots))
