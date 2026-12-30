"""Independent exact/interval controls for full-body necessary-bound scope."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import rational_gelu_intervals as ri


def dot(a,b):return sum((x*y for x,y in zip(a,b,strict=True)),F(0))
def mv(a,x):return [dot(row,x) for row in a]
def upper_norm(x):return ri.sqrt_bounds(dot(x,x))[1]
def sub(a,b):return a[0]-b[1],a[1]-b[0]
def max_abs(a):return max(abs(a[0]),abs(a[1]))


def main():
    checks=[]
    def check(name,condition):
        if not condition:raise AssertionError(name)
        checks.append({'name':name,'passed':True})
    p=[F(9,10),F(9,100)]+[F(1,500)]*5
    check('log54_is_not_necessary_for_target_point9',sum(p)==1 and p[0]==F(9,10) and 9<p[0]/p[1]<54)
    p=[F(3,5)]+[F(1,15)]*6
    check('six_log9_margins_are_not_sufficient',sum(p)==1 and all(p[0]/x==9 for x in p[1:]) and p[0]<F(9,10))
    difference=sub(ri.gelu_bounds(F(2)),ri.gelu_bounds(F(3,2)))
    check('unit_gelu_lipschitz_shortcut_is_false',difference[0]>F(1,2))
    w=[F(2,3),F(-1,4)];b=[F(-1,2),F(1,3)]
    old=[[F(1,2),F(-1,3)],[F(1,4),F(1,2)]]
    edit=[[F(1,5),F(-1,7)],[F(-1,8),F(1,6)]]
    new=[[x+y for x,y in zip(row,change,strict=True)] for row,change in zip(old,edit,strict=True)]
    hi=[F(1),F(2)];hj=[F(-1,2),F(1)];d=[x-y for x,y in zip(hi,hj,strict=True)]
    def score(matrix,h):
        z=[x+y for x,y in zip(mv(matrix,h),b,strict=True)]
        result=(F(0),F(0))
        for coefficient,value in zip(w,z,strict=True):
            result=ri.add_bounds(result,ri.scale_bounds(coefficient,ri.gelu_bounds(value)))
        return result
    baseline=sub(score(old,hi),score(old,hj));updated=sub(score(new,hi),score(new,hj))
    gain=sub(updated,baseline)
    R=upper_norm([x for row in edit for x in row]);W=upper_norm([x for row in old for x in row])
    head=upper_norm(w);dh=upper_norm(d);direction=upper_norm(mv(old,d));beta=min(upper_norm(hi),upper_norm(hj));L=F(113,100)
    absolute=head*L*(direction+R*dh)
    contrast=head*R*(L*dh+beta*(direction+R*dh/2))
    check('absolute_margin_encloses_independent_gelu_intervals',max_abs(updated)<=absolute)
    check('contrast_change_encloses_independent_gelu_intervals',max_abs(gain)<=contrast)
    check('directional_absolute_bound_is_no_worse_than_frobenius',absolute<=head*L*(W+R)*dh)
    check('directional_contrast_bound_is_no_worse_than_frobenius',contrast<=head*R*dh*(L+beta*(W+R/2)))
    check('different_sample_anchors_break_absolute_margin_inference',F(1)-F(0)>L*F(1)*F(0))
    check('changing_head_is_outside_fixed_head_bound',ri.gelu_bounds(F(1))[0]>0)
    result={'schema':'hepta.fullbody_bound.synthetic_controls.v1','passed':True,'checks':checks,'check_count':len(checks),
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'helper_sha256':hashlib.sha256(Path(ri.__file__).read_bytes()).hexdigest(),
        'real_model_inputs_read':False,'model_forwards':0,'new_candidates':0,
        'notes':{'anchor_control':'Same feature and same body but arbitrary per-sample offsets 1 and 0 give margin1 despite zero feature distance.',
                 'head_control':'With fixed body, changing a zero head to1 creates positive GELU(1)-GELU(0) margin; a fixed-zero-head impossibility does not constrain head edits.'}}
    output=Path(__file__).with_name('fullbody_bound_negative_results.json')
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'passed':True,'checks':len(checks),'output':str(output)}))


if __name__=='__main__':main()
