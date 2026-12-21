"""Independent exact dense solves and rational bounds; never feed native numeric outputs."""
from fractions import Fraction as F
import math

S,Q,P=1<<24,1<<16,1<<12
TICKS=(64,128,64,256)
TARGET=(S//8,-S//16)
Y=tuple(F(v,S) for v in TARGET)
LAMBDA,OMEGA=F(1),F(1,2)
def nearest(value):
    return math.floor(value+F(1,2))
def ratio(value):
    value=F(value)
    return [str(value.numerator),str(value.denominator)]
def upward(value):
    value=F(value);result=float(value)
    if F.from_float(result)<value:result=math.nextafter(result,math.inf)
    return result
def norm2(vector):
    return sum((x*x for x in vector),F())
def solve(matrix,vector):
    rows=[[F(x) for x in row]+[F(b)] for row,b in zip(matrix,vector)]
    for column in range(2):
        pivot=rows[column][column]
        if not pivot:raise ValueError("zero pivot")
        rows[column]=[x/pivot for x in rows[column]]
        for other in range(2):
            if other==column:continue
            multiple=rows[other][column]
            rows[other]=[a-multiple*b for a,b in zip(rows[other],rows[column])]
    return tuple(row[-1] for row in rows)
def matrix(ticks):
    delta=F(ticks,256)
    return ((1+delta,delta/2),(-delta/2,1+delta))
def forward_real(state,drive,ticks):
    delta=F(ticks,256)
    return solve(matrix(ticks),tuple(a+delta*b for a,b in zip(state,drive)))
def shadow_states(drive,ticks=TICKS):
    state=(F(0),F(0));result=[state]
    for t in ticks:
        state=forward_real(state,drive,t);result.append(state)
    return result
def forward_integer(state,drive,ticks):
    value=forward_real(tuple(F(x,S) for x in state),tuple(F(x,P) for x in drive),ticks)
    return tuple(nearest(x*S) for x in value)
def loss_adjoint_integer(state,target=TARGET):
    delta=tuple(x-y for x,y in zip(state,target))
    return (*[nearest(F(x,256)) for x in delta],sum(x*x for x in delta))
def vjp_integer(state,adjoint,ticks):
    a=matrix(ticks);transpose=tuple(zip(*a))
    exact=solve(transpose,tuple(F(x,Q) for x in adjoint))
    beta=tuple(nearest(x*Q) for x in exact)
    b=tuple(F(x,Q) for x in beta);z=tuple(F(x,S) for x in state);delta=F(ticks,256)
    contributions=(-delta*(b[0]*z[0]+b[1]*z[1]),
        delta*(b[1]*z[0]-b[0]*z[1]),delta*b[0],delta*b[1])
    return (*beta,*[nearest(x*Q) for x in contributions])
def update_integer(drive,gradients):
    total=tuple(sum(row[i] for row in gradients) for i in (0,1))
    following=tuple(nearest(F(32*u-g,32)) for u,g in zip(drive,total))
    return following,total
def sensitivity():
    columns=[shadow_states(basis)[-1] for basis in ((F(1),F(0)),(F(0),F(1)))]
    return tuple(zip(*columns))
SENSITIVITY=sensitivity()
def shadow_loss_gradient(drive):
    terminal=shadow_states(drive)[-1]
    residual=tuple(x-y for x,y in zip(terminal,Y))
    gradient=tuple(sum((SENSITIVITY[j][i]*residual[j] for j in range(2)),F()) for i in range(2))
    return norm2(residual)/2,gradient
def bounds():
    ez=F(0);states=[ez]
    for t in TICKS:
        ez=ez/(1+F(t,256))+F(1,S);states.append(ez)
    ea=ez+F(1,Q);eg=F(0);reverse=[]
    for t in reversed(TICKS):
        delta=F(t,256);r=1/(1+delta)
        contribution=delta*r*ea+(delta+1)/Q
        eg+=contribution;ea=r*ea+F(1,Q)
        reverse.append({"adjoint":ea,"drive_contribution":contribution})
    effective=eg+F(2,P);noise=eg/2+F(1,P)
    loss_gap=F(25,64)*ez+ez*ez/2
    return {"state":states,"gradient":eg,"effective":effective,"update_noise":noise,
        "drive_norm":F(45,224)+noise/F(49,200),"loss_gap":loss_gap,"reverse":reverse}
BOUNDS=bounds()
