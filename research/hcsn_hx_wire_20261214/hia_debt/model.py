"""Direct new-debt loss, contract A, using the native HIA Q27 recurrent ABI."""
import argparse
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json

import numpy as np
from numpy.polynomial import Chebyshev,Polynomial
from scipy.interpolate import CubicHermiteSpline

import flow
from debt_put.solution import contract,pair,PANELS
from native_hia2.generate import Q,ROOT as BASE,build,quant,workload,wire
from native_hia2.bounds import certify
from native_hia2.loop import training_program

ROOT=Path(__file__).resolve().parent
H,RATIO=contract(**PANELS['A'])


def exact(x):
    return pair(H,RATIO,x,panic=False)


C0,P0,DC0,DP0=map(float,exact(flow.D))


def fit():
    x=np.linspace(.0001,1.6,4096)
    c,p,_,_=exact(x)

    def coeff(y):
        polynomial=Chebyshev.fit(1.25*x-1,y/x**2,24,domain=[-1,1])
        return [quant(a) for a in polynomial.convert(kind=Polynomial).coef]

    return dict(call=coeff(c),panic=coeff(1-p),c0=quant(C0),p0=quant(P0))


def reference_kernel():
    """Independent FP64 interpolation on the same grid as debt_put/train.py."""
    x=np.arange(5121)/1024
    c,p,dc,dp=exact(x)
    spline=CubicHermiteSpline(x,np.column_stack((c,p)),np.column_stack((dc,dp)),extrapolate=False)
    def kernel(t):
        z=np.maximum(t,0.)
        if not np.all(z<=5.):
            raise ValueError('spline range')
        c,p=np.moveaxis(spline(z),-1,0)
        dc,dp=np.moveaxis(spline(z,1),-1,0)
        return c-C0+flow.C0,p-P0+flow.P0,dc,dp
    return kernel


def shifted(t):
    c,p,dc,dp=exact(t)
    return c-C0+flow.C0,p-P0+flow.P0,dc,dp


def assembly(poly, loop=False, scale=8):
    # Retain the 17 exported function names for bridge.cpp compatibility.
    lines=build(poly).splitlines()
    lines[0]='hia-asm.v1 hepta.hia.program.v8 debt_A_cell'
    if loop:
        lines[0]='hia-asm.v1 hepta.hia.program.v8 debt_A_memory'
        lines[1]='exports(hx2_train)'
        fn='fn hx2_train('
        template=training_program(scale)
        if template.count(fn)!=1:
            raise ValueError('unexpected training entry')
        lines.extend((fn+template.split(fn,1)[1]).splitlines())
    return '\n'.join(lines)+'\n'


def sources(poly):
    return dict(cell=assembly(poly),loop=assembly(poly,True),unscaled=assembly(poly,True,1))


def constants(poly):
    return dict(panel='A',barrier=H.B,coupon=H.C,q=RATIO,
                equity_center=C0,loss_center=P0,contact_slope_coefficient=H.Q/H.D,
                loss_at_contact=H.D-H.Q,rest_slopes=[DC0,DP0],
                invariant=certify(poly))


def compile_all(folder,poly):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import emit_program_machine,compile_program_machine
    folder.mkdir(parents=True,exist_ok=False)
    records={}
    for name,src in sources(poly).items():
        target=folder/(name+'.so')
        start=perf_counter()
        program=assemble_program(src.encode())
        image=emit_program_machine(program)
        data=compile_program_machine(image,program=program,output=target,kind='shared',linker='ld')
        dt=perf_counter()-start
        rec={k:data[k] for k in ('profile','target','core_sha256','implementation_sha256',
                                 'machine_text_sha256','object_sha256','artifact_sha256',
                                 'artifact_bytes','exports','claims')}
        if rec['artifact_sha256']!=sha256(target.read_bytes()).hexdigest():
            raise ValueError('changed image')
        rec.update(assembly_sha256=sha256(src.encode()).hexdigest(),
                   assembly_bytes=len(src.encode()),compile_seconds=dt)
        records[name]=rec
        print(name,rec['artifact_sha256'],rec['artifact_bytes'],dt)
    return records


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--build',type=Path)
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--export',type=Path)
    opts=parser.parse_args()
    frozen=ROOT/'fit.json'
    if opts.record:
        poly=fit()
        frozen.write_text(wire(poly))
    else:
        poly=json.loads(frozen.read_text())
    if opts.export:
        opts.export.mkdir(parents=True,exist_ok=False)
        for name,src in sources(poly).items():
            (opts.export/(name+'.hia')).write_text(src)
    if opts.build:
        actual=compile_all(opts.build.resolve(),poly)
        metadata=dict(compiler_commit='dafd797f12c3175241d5977166a243db51b2cea7',
                      path='local Hepta direct x86-64 emitter and GNU ld',contract=constants(poly),
                      bridge_sha256=sha256((BASE/'bridge.cpp').read_bytes()).hexdigest(),
                      workload_sha256=sha256(wire(workload(assembly(poly))).encode()).hexdigest(),
                      images=actual)
        if opts.record:
            (ROOT/'build.json').write_text(json.dumps(metadata,indent=2,default=float)+'\n')
        else:
            expected=json.loads((ROOT/'build.json').read_text())['images']
            for name in actual:
                for key in ('assembly_sha256','core_sha256','object_sha256','artifact_sha256'):
                    if actual[name][key]!=expected[name][key]:
                        raise ValueError((name,key))


if __name__=='__main__':
    main()
