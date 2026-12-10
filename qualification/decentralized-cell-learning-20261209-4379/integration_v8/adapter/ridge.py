"""Exact dual least squares for small observer-owned proposal panels."""
from fractions import Fraction
from math import lcm
from local_owner import Q, Propensity, need, digest


def _solve(a,b):
    n=len(a)
    m=[list(map(Fraction,row+y)) for row,y in zip(a,b)]
    for j in range(n):
        pivot=next(i for i in range(j,n) if m[i][j])
        m[pivot],m[j]=m[j],m[pivot]
        m[j]=[v/m[j][j] for v in m[j]]
        for i in range(n):
            if i!=j and m[i][j]!=0:
                m[i]=[x-m[i][j]*u for x,u in zip(m[i],m[j])]
    return [row[n:] for row in m]


def nearest_even(a,b):
    n,r=divmod(a,b)
    return n+int(2*r>b or (2*r==b and n%2))


def _dot(u,v):
    return sum(x*y for x,y in zip(u,v,strict=True))


def fit(cut,epoch,identity,verified=False,width=None):
    """One-hot SUM squared loss, lambda=2, unpenalized intercept. No propensity weighting."""
    need(digest(vars(epoch))==cut.epoch,'cut epoch')
    active=[r for r in cut.rows if not verified or r.verified]
    need(0<len(active)<=64,'empty or oversized panel')
    n=len(active)
    width=epoch.width if width is None else width
    need(1<=width<=epoch.width,'mask')
    m=len(epoch.roster)
    x=[row.features[:width] for row in active]
    y=[[int(row.action_index==j) for j in range(m)] for row in active]
    need(all(row.propensity is Propensity.UNKNOWN for row in active),'behavior contract')
    # [K+2I,1; 1',0][alpha;b]=[Y;0]. First n equations scaled by Q^2.
    A=[[_dot(a,b)+2*Q*Q*(i==j) for j,b in enumerate(x)]+[Q*Q] for i,a in enumerate(x)]
    A.append([1]*n+[0])
    B=[[v*Q*Q for v in row] for row in y]+[[0]*m]
    sol=_solve(A,B)
    for a,b in zip(A,B):
        need([_dot(a,c) for c in zip(*sol)]==b,'exact dual residual')
    weights=[]
    bias=[]
    for column in zip(*sol):
        den=lcm(*(v.denominator for v in column))
        alpha=[int(v*den) for v in column[:-1]]
        bias.append(nearest_even(int(column[-1]*den)*Q,den))
        weights.extend(nearest_even(_dot(row,alpha),den) for row in zip(*x))
        weights.extend([0]*(epoch.width-width))
    head=dict(cell_id='cell:local-observation-qualification', input_width=epoch.width,
              action_width=m,weights_q24=weights+[0]*(2*epoch.width),bias_q24=bias+[0,0],
              abstain_threshold_q24=0)
    tag=identity.canonical_cell_head_digest_v1(head,epoch.encoder,epoch.generation)
    head['expected_head_digest']=tag
    return dict(head=head,cut_frontier=cut.frontier,epoch=cut.epoch,n=n,width=width,
                supervision='isolated_verified' if verified else 'observed_proposal',
                objective='ridge_sum_lambda2_unpenalized_bias',authority='local_evaluation_only')


def forward(head,x):
    width=head['input_width']
    need(len(x)==width and all(type(v) is int and abs(v)<=8*Q for v in x),'feature')
    scores=[]
    for i,b in enumerate(head['bias_q24']):
        z=Q*b+_dot(x,head['weights_q24'][i*width:(i+1)*width])
        q=abs(z)//Q
        need(q<=8*Q,'logit range')
        scores.append(q if z>=0 else -q)
    need(scores[-1]>=0,'negative uncertainty')
    return scores[:-2],scores[-1]>head['abstain_threshold_q24']


def infer(cut,epoch,identity,packet,x):
    need(cut.frontier==packet['cut_frontier'] and
         cut.epoch==packet['epoch']==digest(vars(epoch)), 'stale readout')
    identity.verify_cell_head_identity(packet['head'],epoch.encoder,epoch.generation)
    scores,abstain=forward(packet['head'],x)
    if abstain or scores.count(max(scores))>1:return None
    return epoch.roster[scores.index(max(scores))]
