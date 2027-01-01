"""Offline research adapter. Exact unit-weight ridge from Pen-compatible Q48 moments.

This library does not authorize inference, attest source identity, select an owner,
or carry any training, deployment or quality permissions. The caller must pin the
contract, verify the assignment and check the actual reference reader separately.
"""
from hashlib import sha256
from struct import pack

Q=1<<24
WIDTH=48
ACTIONS=10
D=WIDTH+1
LIMIT=8*Q
ENCODER=sha256(b"hepta.native-population.identity-q24-encoder.v1").hexdigest()
IDS=[f"pen:digit:{i}" for i in range(ACTIONS)]


def need(ok,why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def checked_hash(raw):
    need(isinstance(raw,str) and len(raw)==64 and raw!=64*"0" and
         raw==bytes.fromhex(raw).hex(),"digest")
    return bytes.fromhex(raw)


def string(s):
    need(s.isascii() and 0<len(s)<=64 and all(x.isalnum() or x in ".:_-" for x in s),
         "restricted research ID")
    return pack(">Q",len(s))+s.encode("ascii")


def vector(v):
    need(all(type(x) is int and abs(x)<=LIMIT for x in v),"bounded Q24 vector")
    return pack(">Q",len(v))+pack(">"+str(len(v))+"q",*v)


def contract(feature_pin,kernel_pin):
    schema=digest(b"pen-phase:48:ordered:q24:"+checked_hash(feature_pin)+checked_hash(kernel_pin))
    return dict(encoder_digest=ENCODER,feature_schema_digest=schema,
        normalization_digest=digest(b"phase-as-is:lossless-multiply-2^24"),
        target_units_digest=digest(b"pen:one-hot:q24:non-operative-action-slots"),
        objective_digest=digest(b"unit-weight-squared-error"),
        prior_digest=digest(b"zero-prior;lambda=1;bias=unregularized"),
        generation=1,feature_width=WIDTH,action_ids=list(IDS))


def contract_digest(c):
    need(c["generation"]==1 and c["feature_width"]==WIDTH and c["action_ids"]==IDS,
         "fixed canonical semantics")
    order=("encoder_digest","feature_schema_digest","normalization_digest",
           "target_units_digest","objective_digest","prior_digest")
    pins=b"".join(checked_hash(c[name]) for name in order)
    return digest(b"hepta.head-learning.q24.unit-weight.bias-one.v1\0"+pins+
                  pack(">QQQ",1,WIDTH,ACTIONS)+b"".join(map(string,IDS)))


def head_digest(head,encoder=ENCODER,generation=1,width=WIDTH):
    return digest(b"hepta.neuron.cell-head.v1"+string(head["cell_id"])+
                  pack(">Q",generation)+checked_hash(encoder)+
                  pack(">QQq",width,head["action_width"],head["abstain_threshold_q24"])+
                  vector(head["weights_q24"])+vector(head["bias_q24"]))


def pgx_moments(body,pgx):
    """Numerical conversion only. Recheck ranges, sample IDs and semantics from source rows."""
    layout,g,b=pgx._read(body)
    s=layout.exponent
    need(0<=s<=24 and len(g)==D*(D+1)//2 and len(b)==D*ACTIONS,"exact Q24 layout")
    square=[0]*(D*D)
    for x,(i,j) in zip(g,pgx._UPPER,strict=True):
        square[i*D+j]=square[j*D+i]=x<<(48-2*s)
    rhs=[b[i*ACTIONS+a]<<(48-s) for a in range(ACTIONS) for i in range(D)]
    return square,rhs


def quotient(x,d):
    q,r=divmod(x,d)
    need(r==0,"expected exact division")
    return q


def nearest_even(x,d):
    need(d>0,"positive denominator")
    f,r=divmod(x,d)
    return f+int(2*r>d or (2*r==d and f%2))


def solve_system(a,b):
    """Exact Bareiss elimination and integer-scaled back substitution for SPD matrices."""
    n=len(a)
    m=len(b[0])
    need(n>0 and m>0 and len(b)==n and all(len(v)==n for v in a)
         and all(len(v)==m for v in b),"system dimensions")
    t=[list(r)+list(u) for r,u in zip(a,b,strict=True)]
    prev=1
    for i in range(n-1):
        p=t[i][i]
        need(p>0,"positive leading minor")
        for j in range(i+1,n):
            f=t[j][i]
            t[j][i]=0
            for k in range(i+1,n+m):
                t[j][k]=quotient(p*t[j][k]-f*t[i][k],prev)
        prev=p
    det=t[-1][n-1]
    need(det>0,"positive determinant")
    nums=[[0]*m for _ in range(n)]
    for i in reversed(range(n)):
        for k in range(m):
            rest=sum(t[i][j]*nums[j][k] for j in range(i+1,n))
            nums[i][k]=quotient(t[i][n+k]*det-rest,t[i][i])
    need(all(sum(a[i][j]*nums[j][k] for j in range(n))==det*b[i][k]
             for i in range(n) for k in range(m)),"exact normal-equation residual")
    return nums,det


def head(cell,params):
    need(len(params)==ACTIONS and all(len(r)==D for r in params),"action matrix")
    # Keep both non-action rows fixed and always abstain. No uncertainty model is fitted.
    weights=[x for r in params for x in r[:-1]]+[0]*(2*WIDTH)
    bias=[r[-1] for r in params]+[0,Q]
    result=dict(cell_id=cell,action_width=ACTIONS,weights_q24=weights,bias_q24=bias,
                abstain_threshold_q24=0)
    head_digest(result)
    return result


def read_moments(record,expected,sample_count):
    need(record["profile"]=="hepta.head-learning.moments.q48.v1" and
         record["contract_digest"]==contract_digest(expected) and
         record["sample_count"]==sample_count and 1<=sample_count<=65536,"moment binding")
    def parse(key,n):
        values=record[key]
        need(type(values) is list and len(values)==n and all(type(t) is str and
             1<=len(t)<=25 and str(int(t))==t and abs(int(t))<=sample_count*LIMIT**2
             for t in values),"canonical Q48 stream")
        return list(map(int,values))
    g=parse("gram_q48_decimal",D*D)
    r=parse("rhs_q48_decimal",ACTIONS*D)
    need(g[-1]==sample_count*Q**2 and all(g[i*D+j]==g[j*D+i]
         for i in range(D) for j in range(D)),"Gram shape")
    need(all(g[i*D+D-1]==sum(r[j*D+i] for j in range(ACTIONS)) for i in range(D)) and
         all(x>=0 and x%(Q**2)==0 for x in r[D-1::D]),"one-hot margins")
    return g,r


def candidate(cell,record,expected,sample_count):
    """Supply an independently pinned contract and count, never trust the worker to set them."""
    need(expected["encoder_digest"]==ENCODER and
         expected["target_units_digest"]==digest(b"pen:one-hot:q24:non-operative-action-slots") and
         expected["normalization_digest"]==digest(b"phase-as-is:lossless-multiply-2^24") and
         expected["objective_digest"]==digest(b"unit-weight-squared-error") and
         expected["prior_digest"]==digest(b"zero-prior;lambda=1;bias=unregularized"),"declared law")
    g,r=read_moments(record,expected,sample_count)
    a=[[g[i*D+j]+int(i==j and i<WIDTH)*Q**2 for j in range(D)] for i in range(D)]
    b=[[Q*r[k*D+i] for k in range(ACTIONS)] for i in range(D)]
    nums,d=solve_system(a,b)
    params=[[nearest_even(x,d) for x in v] for v in zip(*nums,strict=True)]
    return head(cell,params)
