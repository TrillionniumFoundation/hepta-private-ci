"""Independent n<=3 all-face oracle, using determinant/Cramer rather than active sets."""
from fractions import Fraction as Q
from itertools import combinations

COUNTS={"face_attempts":0,"determinants":0,"arithmetic_attempts":0}


def add(a,b): COUNTS["arithmetic_attempts"]+=1; return a+b
def sub(a,b): COUNTS["arithmetic_attempts"]+=1; return a-b
def mul(a,b): COUNTS["arithmetic_attempts"]+=1; return a*b
def div(a,b): COUNTS["arithmetic_attempts"]+=1; return a/b
def total(values):
    value=Q()
    for x in values:value=add(value,x)
    return value
def dot(a,b):return total(mul(x,y) for x,y in zip(a,b))


def determinant(matrix):
    COUNTS["determinants"]+=1
    n=len(matrix)
    if n==0:return Q(1)
    a=[list(row) for row in matrix]
    sign=Q(1);previous=Q(1)
    for k in range(n-1):
        pivot=next((i for i in reversed(range(k,n)) if a[i][k]!=0),None)
        if pivot is None:return Q()
        if pivot!=k:a[k],a[pivot]=a[pivot],a[k];sign=-sign
        value=a[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n):
                a[i][j]=div(sub(mul(value,a[i][j]),mul(a[i][k],a[k][j])),previous)
        for i in range(k+1,n):a[i][k]=Q()
        previous=value
    return mul(sign,a[-1][-1])


def cramer(matrix,rhs):
    det=determinant(matrix)
    if det==0:return None
    return tuple(div(determinant(tuple(tuple(rhs[i] if j==k else row[j]
        for j in range(len(rhs))) for i,row in enumerate(matrix))),det) for k in range(len(rhs)))


def all_faces(problem,emit):
    n=len(problem.g);m=len(problem.a)
    if not 1<=n<=3 or m>8:raise ValueError("The independent face oracle is bounded to n<=3,m<=8")
    accepted=[]
    for count in range(n+1):
        for indices in combinations(range(m),count):
            COUNTS["face_attempts"]+=1
            matrix=tuple(tuple(problem.h[i])+tuple(problem.a[j][i] for j in indices)
                         for i in range(n))
            matrix+=tuple(tuple(problem.a[j])+(Q(),)*count for j in indices)
            value=cramer(matrix,problem.g+tuple(problem.b[j] for j in indices))
            record={"indices":indices,"linear_solution":value}
            if value is None:record["status"]="singular_face"
            else:
                d,lam=value[:n],value[n:]
                feasible=all(dot(row,d)<=b for row,b in zip(problem.a,problem.b))
                dual=all(x>=0 for x in lam)
                record.update(primal_feasible=feasible,dual_feasible=dual)
                if feasible and dual:
                    obj=sub(dot(problem.g,d),div(dot(d,tuple(dot(row,d) for row in problem.h)),Q(2)))
                    accepted.append((d,obj))
                    record.update(status="exact_kkt_face",objective=obj)
                else:record["status"]="not_kkt"
            emit("independent_face_returned",identity=problem.identity,record=record,
                 reference_counts=dict(COUNTS))
    result={"accepted":tuple(accepted),"reference_counts":dict(COUNTS)}
    emit("independent_all_faces_returned",identity=problem.identity,record=result)
    if not accepted:raise AssertionError("Independent complete face enumeration found no KKT point")
    if any(value!=accepted[0] for value in accepted):
        raise AssertionError("Strictly convex face solutions disagree")
    return accepted[0]
