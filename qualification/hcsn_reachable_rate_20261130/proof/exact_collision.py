"""Prove an exact reachable summary collision by a four-dimensional interval contraction."""
import argparse
import json
import os
from pathlib import Path
from flint import arb as A, arb_mat as M
from reachable_rank import path, bits

def mid_matrix(mat):
    return M([[mat[i,j].mid() for j in range(mat.ncols())] for i in range(mat.nrows())])

def run(input_path,seed):
    coordinates={17:[6,7,10,11],37:[4,5,7,11],71:[6,7,10,11]}[seed]
    row=next(r for r in json.loads(input_path.read_text(),parse_float=str)['seeds'] if r['seed']==seed)
    def read(hist):
        # Exact decimal fixture; clip rounding at the prescribed .75 box boundary.
        return [A('.75') if float(x)>.749999999999 else A('-.75') if float(x)<-.749999999999 else A(x) for x in hist]
    base=read(row['controls'][0]); center=read(row['controls'][1])
    target,base_fire,_=path(base,coordinates)
    def evaluate(h):
        summary,fire,rows=path(h,coordinates)
        return M([[s-t] for s,t in zip(summary,target)]),M(rows[:4]),fire
    for _ in range(4):
        f,j,_=evaluate(center)
        dx=j.solve(f)
        for k,idx in enumerate(coordinates):
            center[idx]=(center[idx]-dx[k,0]).mid()
    f0,j0,_=evaluate(center)
    r=mid_matrix(j0.inv())
    assert not r.det().contains(0)
    eps=A('1e-48')
    box=center.copy()
    for idx in coordinates:
        box[idx]=A(center[idx],eps)
        assert abs(box[idx])<A('.75')
    _,jb,fb=evaluate(box)
    identity=M([[A(int(i==j)) for j in range(4)] for i in range(4)])
    defect=identity-r*jb
    row_sums=[sum(abs(defect[i,j]) for j in range(4)) for i in range(4)]
    contraction=max(float(a.upper()) for a in row_sums)
    shifts=[abs(v) for v in (r*f0).entries()]
    assert all(d+eps*k<eps for d,k in zip(shifts,row_sums)),(shifts,row_sums)
    assert all(k<A('.01') for k in row_sums)
    gap=base_fire-fb
    assert gap>A('.0155')
    return {'seed':seed,'bits':bits,'flux':os.environ.get('HCSN_ARB_FLUX','exact'),'columns_zero_based':coordinates,
        'histories_center_right':[v.str(68) for v in center],
        'coordinate_box_radius':'1e-48','jacobian_defect_row_sums':[v.str(8) for v in row_sums],
        'newton_displacement_bounds':[v.str(8) for v in shifts],
        'left_summary':[v.str(24) for v in target],'left_fire':base_fire.str(30),
        'right_fire_enclosure':fb.str(30),'firing_gap_enclosure':gap.str(30)}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('input',type=Path); p.add_argument('--seeds',type=int,nargs='+',default=[17,37,71])
    a=p.parse_args()
    print(json.dumps([run(a.input,s) for s in a.seeds],indent=2))
