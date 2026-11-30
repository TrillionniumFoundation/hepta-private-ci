"""Compare six images to the independent wedge heat-kernel integral and its four derivatives."""
import argparse
import json
from pathlib import Path
import subprocess
import numpy as np
import port

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--result',type=Path,required=True)
    args=p.parse_args()
    rng=np.random.default_rng(72401)
    cases=[([1,1],[0,0]),([.25,1.74],[.74,-.74]),([.001,1.0],[.4,.25]),
           ([.25,.251],[-.74,-.74]),([1.74,1.72],[.74,.74])]
    cases += [(rng.uniform(.25,1.75,2).tolist(),rng.uniform(-.75,.75,2).tolist()) for _ in range(20)]
    # The Bessel integral gets more accurate close to a smooth face in relative terms for Q than for S.
    script="""import{pathToFileURL}from'node:url';import{readFileSync}from'node:fs';
    const {fourUnitEvent}=await import(pathToFileURL(process.argv[1]));
    const cases=JSON.parse(readFileSync(0,'utf8'));
    console.log(JSON.stringify(cases.map(([a,b])=>[-.5,0].map(r=>fourUnitEvent(a,b,r)))));"""
    ref=json.loads(subprocess.run(['node','--input-type=module','-e',script,str(args.reference.resolve())],
        text=True,input=json.dumps(cases),capture_output=True,check=True).stdout)
    result=[]
    for j,corr in enumerate((True,False)):
        av=np.array([a for a,b in cases]);bv=np.array([b for a,b in cases])
        val,g=port.compute(av,bv,corr)
        q=np.array([v[j]['fire'] for v in ref]);dq=np.array([v[j]['fireGradient'] for v in ref])
        err_q=float(abs(q-val).max());err_g=float(abs(dq-g).max())
        assert err_q<1e-10 and err_g<1e-9
        h=1e-5;df=[]
        for k in range(4):
            col=np.eye(4)[k];der=[]
            for fac in (-2,-1,1,2):
                der.append(port.compute(av+fac*h*col[:2],bv+fac*h*col[2:],corr)[0])
            df.append((der[0]-8*der[1]+8*der[2]-der[3])/(12*h))
        fd_err=float(abs(np.stack(df,1)-g).max());assert fd_err<1e-8
        f,d=port.compute(np.array([[0.,.8],[-.5,1.]]),np.zeros((2,2)),corr)
        assert (f==1).all() and (d==0).all()
        result.append(dict(rho=-.5 if corr else 0,tested=len(cases),max_abs_event_vs_bessel=err_q,
                     max_abs_gradient_vs_bessel=err_g,max_abs_gradient_vs_four_point=fd_err,
                     absorbing_faces_exact=True,reference_q=float(val[0]),q_range=[float(val.min()),float(val.max())]))
    args.result.write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
