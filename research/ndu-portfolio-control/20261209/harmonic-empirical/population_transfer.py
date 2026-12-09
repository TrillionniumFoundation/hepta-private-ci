"""Uniform sampling error for genuine harmonic utility and conditional output MMD."""
from fractions import Fraction as F
import itertools,json,math,sys
from pathlib import Path
import numpy as np
from empirical_kernel import SCALE,KERNEL_ERROR,INVERSE_ERROR


def inner(b,A,B,S):
    return (F(int(S[A,B]),SCALE)-F(int(S[A,-1]),SCALE)-F(int(S[B,-1]),SCALE)+1)


def exact_aggregation(m,s):
    c=F(3,4); i=F(1,4); p=m['p']
    ps=[1-p,p]
    z=[a+v*(b-a) for (a,b),v in zip(m['z'],s)]
    d=[pk*(zk-c) for zk,pk in zip(z,ps)]
    g=lambda w:w/(1+i*w)
    h=sum(pk*g(zk) for pk,zk in zip(ps,z))
    centered=g(c)+sum((pk*(g(c+dv/pk)-g(c)) if pk else 0) for pk,dv in zip(ps,d))
    assert h==centered
    return h/(1+F(1,8)*h)


def calculate(fold,base,raw):
    records=json.loads((raw/f'receipts/{fold.upper()}_RECORDS.json').read_bytes())
    N=2*len(records); bits=[b for r in records for b in r['bits']]
    K=np.load(base/f'{fold}-gram-scaled-int64.npy',allow_pickle=False)
    assert K.shape==(2*N+1,2*N+1)
    pure=tuple(itertools.product((0,1),repeat=2))
    rows=[]
    for v,w in itertools.combinations_with_replacement(pure,2):
        A=[2*j+v[b] for j,b in enumerate(bits)]
        B=[2*j+w[b] for j,b in enumerate(bits)]
        kk=int(K[np.ix_(A,B)].astype(object).sum())
        V=F(kk,N*N*SCALE)-F(sum(int(K[i,-1])+int(K[j,-1]) for i,j in zip(A,B)),N*SCALE)+1
        contributions=[]
        for j in range(0,N,2):
            left=inner(bits,A[j],B[j+1],K)
            right=inner(bits,B[j],A[j+1],K)
            contributions.append((left+right)/2)
        U=sum(contributions)/len(contributions)
        rows.append({'v':v,'w':w,'V':str(V),'U':str(U),'absolute_difference':str(abs(V-U))})
    VU=max(F(r['absolute_difference']) for r in rows)
    # Both source bounds use the ideal real parameters, with approximations
    # inserted after concentration. The two events split the total 0.05.
    h=math.sqrt(math.log(10/.025)/(2*N))
    risk_stat=3*math.sqrt(math.log(20/.025)/(2*len(records)))
    child_L=F(64,81);parent_L=F(324,361);p_der=F(16,1539)
    harmonic=float(parent_L)*(float(child_L)+2*float(p_der))*h+float(INVERSE_ERROR)
    # Comparing the rounded V matrix to ideal U needs one 3*kernel error.
    risk=risk_stat+float(VU)+3*float(KERNEL_ERROR)
    m0=json.loads((base/f'{fold}-coefficients.json').read_bytes())
    m={'p':F(m0['p']),'z':[[F(y) for y in x] for x in m0['z']]}
    for a,b in itertools.product([F(0),F(1,3),F(1)],repeat=2):exact_aggregation(m,(a,b))
    return {'fold':fold,'independent_prefixes_assumed':N,'independent_kernel_blocks_assumed':len(records),
       'harmonic_halfwidth':harmonic,'uniform_R_vs_V_halfwidth':risk,'uniform_W_plus_R_halfwidth':harmonic+risk,
       'sampling_probability_at_least':.95,'family':'all continuous bit-dependent second-action probabilities',
       'kernel_V_U_matrix_discrepancy_upper':str(VU),'centering_value':'3/4','perspective_partial_d_upper':'64/81',
       'perspective_partial_p_upper':'16/1539','risk_Hoeffding_term':risk_stat,'matrix':rows}


if __name__=='__main__':
    base,raw,out=map(Path,sys.argv[1:])
    reports=[calculate(fold,base,raw) for fold in ('fit','test')]
    out.write_text(json.dumps(reports,indent=2)+'\n')
    for report in reports:print(report['fold'],report['harmonic_halfwidth'],report['uniform_R_vs_V_halfwidth'],report['uniform_W_plus_R_halfwidth'],float(F(report['kernel_V_U_matrix_discrepancy_upper'])))
