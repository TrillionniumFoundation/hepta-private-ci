"""Synthetic derivative/projection checks, without reading any model or TRAIN."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

import numpy as np
from scipy.sparse import csr_matrix

import train_once as program


def main():
    start=time.perf_counter();checks=[]
    A=np.array([[1.,2.],[-2.,1.],[.5,-1.]])
    b=np.array([.0625,-.25,.375]);x=np.array([.625,-.25])
    def objective(z):
        r=np.maximum(A@z-b,0.);return r@r/6.
    gradient=A.T@np.maximum(A@x-b,0.)/3.
    for j in range(2):
        d=np.zeros(2);d[j]=2.**-20
        actual=(objective(x+d)-objective(x-d))/(2*d[j])
        assert abs(actual-gradient[j])<1e-10
    checks.append('smooth squared-hinge gradient central difference')
    z=np.linspace(-1,1,147);assert np.array_equal(program.project(z),z)
    checks.append('interior projection is identity')
    z=np.full(147,3.);p=program.project(z)
    assert np.max(np.abs(p-128./147.))<1e-14
    checks.append('active L1 face matches closed form')
    z=np.zeros(147);z[0]=200.;p=program.project(z)
    assert p[0]==16. and np.count_nonzero(p)==1
    checks.append('isolated box face is clipped')
    z=np.ones(147);z[0]=100.;p=program.project(z)
    assert p[0]==16. and abs(p.sum()-128.)<1e-12
    assert np.max(np.abs(p[1:]-112./146.))<1e-14
    checks.append('joint box and L1 face satisfies common threshold')
    A=csr_matrix(([1.],([0],[0])),shape=(1,147));b=np.array([-1.])
    with tempfile.TemporaryDirectory(prefix='wsp-gradient-math-',dir='/tmp') as td:
        for method in ('fista','adam'):
            d,result=program.train(A,b,method,Path(td)/method)
            assert 250<=result['steps']<=50000 and result['steps']%250==0
            assert result['stop']=='PREDECLARED_NUMERIC_TRAINING_THRESHOLD'
            if method=='fista':assert result['steps']==250
            assert float((A@d-b).max())<=float(program.DELTA)/4.
            assert np.count_nonzero(d[1:])==0
            checks.append(method+' reaches feasible one-dimensional hinge set without model input at '+str(result['steps'])+' steps')
    here=Path(__file__).resolve().parent
    report={'status':'PASS','checks':checks,'check_count':len(checks),
        'source_sha256':hashlib.sha256((here/'train_once.py').read_bytes()).hexdigest(),
        'model_calls':0,'actual_TRAIN_rows_read':0,'wall_seconds':time.perf_counter()-start}
    output=here/'CONTROL_RESULT.json'
    with output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(report))


if __name__=='__main__':main()
