"""Unexecuted, fixed synthetic math/reference qualification; no original payload."""
from fractions import Fraction as F
from itertools import product
import math
import struct
from exact_budget import ExactBudget, ExactBudgetExceeded
from teacher_geometry import geometry, comparison_rows, serialize, verify_box, MUTABLE, EARLIER_MARGIN
from teacher_support import positive_support
from support_witness import verify as witness_verify
from lp_proposal import propose_once
from bounded_io import need


def packed(values):
    return struct.pack('<'+'d'*len(values),*values)


def bodies():
    parent=[0.0]*196
    parent[0],parent[48],parent[96]=4.0,3.0,2.0
    parent[192]=parent[193]=parent[194]=0.25
    reference=parent.copy()
    reference[0]+=1.0;reference[48]-=0.5;reference[194]+=0.25
    return packed(parent),packed(reference)


def independent_scores(parent_raw,reference_raw,u,h,q):
    p=list(map(F,struct.unpack('<196d',parent_raw)))
    r=list(map(F,struct.unpack('<196d',reference_raw)))
    # This reference constructs all absolute parameters directly, without the sparse row builder.
    for head in range(3):
        for k in range(49):
            word=48*head+k if k<48 else 192+head
            p[word]=p[word]+F(u[49*head+k])*(r[word]-p[word])
    scores=[F(0)]*4+[F(q[4]),F(q[5])]
    for a in range(1,4):
        scores[a]=p[191+a]+sum((p[48*(a-1)+k]*F(h[k]) for k in range(48)),F(0))
    return scores


def run(source,ledger):
    need(type(source) is bytes and type(ledger) is dict,'raw pinned source and explicit progress journal')
    ledger['phase']='synthetic_exact_affine_grid_started'
    ledger.update(affine_points_started=0,affine_points_completed=0,
        teacher_labels_started=0,teacher_labels_completed=0,comparison_equalities=0,
        RN_endpoint_cases=0,rejections=0,synthetic_head_invocations=0,synthetic_LP_wrapper_invocations=0)
    work=ExactBudget(operations=6000000,cpu_seconds=11,wall_seconds=17)
    parent,reference=bodies();parameter=geometry(parent,reference,work)
    masks=[[True]*6,[True,True,False,False,False,False],
        [False,True,True,False,False,False],[True,False,False,False,True,True]]
    labels=comparisons=points=0
    for h0,u0,u49,u146 in product((-1.0,0.0,1.0),(0.0,0.5,1.0),(0.0,0.5,1.0),(0.0,0.5,1.0)):
        work.tick();h=[h0]+[0.0]*47;q=[0.0]*6;u=[0.0]*147
        u[0],u[49],u[146]=u0,u49,u146;points+=1
        ledger['affine_points_started']=points
        direct=independent_scores(parent,reference,u,h,q)
        for mask in masks:
            for t in [a for a in range(6) if mask[a]]:
                rows=comparison_rows(parameter,packed(h),packed(q),mask,t,work);labels+=1
                ledger['teacher_labels_started']=labels
                for row in rows:
                    left=sum((a*F(u[j]) for j,a in row['coefficients']),F(0))
                    gap=direct[t]-direct[row['competitor']]
                    need((left<=row['bound'])==(gap>=row['margin']), 'independent full-parameter row equivalence')
                    comparisons+=1
                    ledger['comparison_equalities']=comparisons
                ledger['teacher_labels_completed']=labels
        candidate=serialize(parent,reference,u,parameter,work)
        checked=verify_box(parent,reference,candidate,parameter,work)
        need(checked['norm_squared']<=checked['reference_norm_squared'], 'every grid point exact box radius')
        ledger['affine_points_completed']=points
    for sign in (-1,1):
        h=[-1.0]+[0.0]*47;q=[0.0]*4+[sign*0.5,-sign*0.5];u=[0.5]*147
        direct=independent_scores(parent,reference,u,h,q)
        for t in range(6):
            rows=comparison_rows(parameter,packed(h),packed(q),masks[0],t,work);labels+=1
            ledger['teacher_labels_started']=labels
            for row in rows:
                left=sum((a*F(u[j]) for j,a in row['coefficients']),F(0))
                need((left<=row['bound'])==
                    (direct[t]-direct[row['competitor']]>=row['margin']), 'fixed terminal offsets included')
                comparisons+=1
                ledger['comparison_equalities']=comparisons
            ledger['teacher_labels_completed']=labels
    need((points,labels,comparisons)==(81,1065,3300),'fixed complete synthetic affine axes')
    ledger.update(affine_points=points,teacher_labels=labels,comparison_equalities=comparisons,
        phase='synthetic_rounding_and_support_started')

    # Half-ulp RN-even, both interval endpoints and signed zero are separate from LP tolerances.
    p=list(struct.unpack('<196d',parent));r=list(struct.unpack('<196d',reference))
    p[1]=1.0;r[1]=math.nextafter(1.0,math.inf);p[2]=-0.0;r[2]=0.0
    p,r=packed(p),packed(r);g=geometry(p,r,work);rounding=0
    for u1,expected in ((0.0,1.0),(0.5,1.0),(math.nextafter(0.5,math.inf),math.nextafter(1.0,math.inf)),
                        (1.0,math.nextafter(1.0,math.inf))):
        u=[0.0]*147;u[1]=u1;u[2]=1.0
        c=serialize(p,r,u,g,work)
        need(c[8:16]==packed([expected]) and c[16:24]==p[16:24], 'RN-even and zero-direction original word')
        rounding+=1
        ledger['RN_endpoint_cases']=rounding

    masks5=[[True]*6 for _ in range(5)];edges=[[None]*6 for _ in range(5)]
    edges[0][1]=[['1/2',1,'1/8'],['1/2',2,'1/4'],['0',4,'0']]
    edges[1][1]=[['1',3,'1/16']];edges[2][1]=[['1',3,'0']]
    teacher=bytes([1,1,1,5,0])
    support=positive_support(teacher,masks5,edges,budget=work.tick,work=work)
    need(support['states']==[0,1,2,3], 'exact positive edge support excludes zero branch')
    witness_verify(support,teacher,masks5,edges,work)
    def paths(actions):
        found=[]
        def visit(s,history,mass,fee):
            a=actions[s];history=history+((s,a),)
            if a in (0,4,5):
                found.append((history,mass,fee));return
            for prob,t,cost in edges[s][a]:
                if F(prob)>0:visit(t,history,mass*F(prob),fee+F(cost))
        visit(0,(),F(1),F(0))
        return found
    same=bytes([1,1,1,5,2]);different=bytes([1,1,0,5,0])
    need(paths(teacher)==paths(same) and paths(teacher)!=paths(different),
        'independent complete histories, reconverging fee paths, support matching sufficiency')
    need(len({row[2] for row in paths(teacher)})==2,'same terminal state retains two distinct cumulative fees')

    rejections=0
    def rejects(call,exception=ValueError):
        nonlocal rejections
        try:call()
        except exception:
            rejections+=1;ledger['rejections']=rejections
        else:raise AssertionError('required independent rejection did not occur')
    rejects(lambda: serialize(parent,reference,[0.0]*146,parameter,work))
    rejects(lambda: serialize(parent,reference,[math.nan]+[0.0]*146,parameter,work))
    rejects(lambda: serialize(parent,reference,[1.0000000001]+[0.0]*146,parameter,work))
    rejects(lambda: comparison_rows(parameter,packed([0.0]*48),packed([0.0]*6),[1]*6,0,work))
    bad=bytearray(parent);bad[144*8:145*8]=packed([1.0])
    rejects(lambda: verify_box(parent,reference,bytes(bad),parameter,work))
    bad2=bytearray(parent);bad2[:8]=packed([6.0])
    rejects(lambda: verify_box(parent,reference,bytes(bad2),parameter,work))
    rejects(lambda: witness_verify(dict(support,states=[0,1,2]),teacher,masks5,edges,work))
    rejects(lambda: witness_verify(dict(support,states=[0,1,2,3,4]),teacher,masks5,edges,work))
    invalid=[[None]*6 for _ in range(2)];invalid[0][1]=[['1/2',1,'0']]
    rejects(lambda:positive_support(bytes([1,0]),masks5[:2],invalid,budget=work.tick,work=work))
    invalid[0][1]=[['-1',1,'0']]
    rejects(lambda:positive_support(bytes([1,0]),masks5[:2],invalid,budget=work.tick,work=work))
    invalid[0][1]=[['1',0,'0']]
    rejects(lambda:positive_support(bytes([1,0]),masks5[:2],invalid,budget=work.tick,work=work))
    tiny=ExactBudget(operations=0,cpu_seconds=1,wall_seconds=1)
    rejects(lambda:tiny.add(F(1),F(2)),ExactBudgetExceeded)
    need(tiny.operations==0,'operation budget refuses before arithmetic')
    ledger.update(RN_endpoint_cases=rounding,rejections=rejections,synthetic_support_nodes=4,
        independent_history_paths=2,phase='synthetic_original_AST_constructor_started')

    import numpy as np
    from cached_program import CachedProgram,first_legal
    program=CachedProgram(source)
    ledger['phase']='synthetic_head_call_invocation'
    ledger['synthetic_head_invocations']=1
    q,_=program.call(program.network(parent),np.array([0.5]+[0.0]*47,dtype=np.float64))
    ledger['synthetic_head_calls_completed']=program.calls_completed
    need(list(q)==[0.0,2.25,1.75,1.25,0.0,0.0] and first_legal(q,[True]*6)==1,
        'one original AST with entirely synthetic exact head inputs')

    # One tiny 147-coordinate LP has a separate exact primal/dual proof: value 9/16.
    data=np.array([1.,1.,1.,1.,1.],dtype='<f8');cols=np.array([0,49,0,49,146],dtype='<i4')
    rowptr=np.array([0,2,3,4,5],dtype='<i4');bounds=np.array([1.,.75,.75,.5],dtype='<f8')
    objective=np.zeros(147,dtype='<f8');objective[[0,49,146]]=[.5,.25,.25]
    active=[j in (0,49,146) for j in range(147)]
    ledger['phase']='synthetic_LP_proposal_invocation'
    ledger['synthetic_LP_wrapper_invocations']=1
    result=propose_once(data,cols,rowptr,bounds,objective,active)
    ledger['synthetic_LP_calls_completed']=result['solver_calls']
    need(result['eligible_for_exact_check'] and result['status']==0 and result['options']['threads']==1 and
        result['warnings']==[dict(category='OptimizeWarning',message="Unrecognized options detected: {'threads': 1}. These will be passed to HiGHS verbatim.")],
        'single synthetic optimizer returns a point with only the exact thread passthrough notice')
    x=list(map(float.fromhex,result['point_f64_hex']))
    need(x[0]==.75 and x[49]==.25 and x[146]==.5 and
        all(x[j]==0 for j in range(147) if j not in (0,49,146)), 'unique exact synthetic primal optimum')
    primal=F(1,2)*F(x[0])+F(1,4)*F(x[49])+F(1,4)*F(x[146])
    dual=F(1,4)*1+F(1,4)*F(3,4)+F(1,4)*F(1,2)
    need(primal==dual==F(9,16),'independent nonnegative dual bound equals exact primal')
    need(rejections==12,'complete fixed synthetic rejection axis')
    return dict(complete=True,affine_points=points,teacher_labels=labels,comparison_equalities=comparisons,
        RN_endpoint_cases=rounding,source_only_synthetic_head_calls=program.calls_completed,
        synthetic_support_nodes=4,independent_history_paths=2,rejections=rejections,
        one_synthetic_LP=result,independent_LP_primal=str(primal),independent_LP_dual=str(dual),
        original_worlds=0,original_payload_reads=0,actual_model_calls=0,arithmetic=work.result())
