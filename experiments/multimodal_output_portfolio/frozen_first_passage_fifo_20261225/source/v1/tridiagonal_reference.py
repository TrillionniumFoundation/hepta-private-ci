"""Independent tridiagonal and small dense elimination; all inputs retained by caller."""
from common import dec

def tridiagonal(lower, diagonal, upper, rhs, work):
    work.hit("tridiagonal_rhs_solves")
    n = len(diagonal)
    if not n or any(len(v) != n for v in (lower,upper,rhs)):
        raise ValueError("tridiagonal dimensions")
    a,b,c,d = [list(map(dec, x)) for x in (lower,diagonal,upper,rhs)]
    work.snapshot("tridiagonal",{"lower":a,"diagonal":b,"upper":c,"rhs":d})
    pivots = []
    for i in range(1,n):
        work.current["row"] = i
        work.check()
        if b[i-1] <= 0:
            raise ValueError("nonpositive M-matrix pivot")
        pivots.append(b[i-1])
        factor = a[i]/b[i-1]
        b[i] -= factor*c[i-1]
        d[i] -= factor*d[i-1]
    if b[-1] <= 0:
        raise ValueError("nonpositive last pivot")
    pivots.append(b[-1])
    x = [dec(0)]*n
    work.current["values"]["solution"] = x
    x[-1] = d[-1]/b[-1]
    for i in range(n-2,-1,-1):
        x[i] = (d[i]-c[i]*x[i+1])/b[i]
    residuals = []
    for i in range(n):
        value = dec(diagonal[i])*x[i]-dec(rhs[i])
        if i:
            value += dec(lower[i])*x[i-1]
        if i<n-1:
            value += dec(upper[i])*x[i+1]
        residuals.append(value)
    return {"values":x,"residuals":residuals,"minimum_pivot":min(pivots)}

def dense_solve(matrix, rhs, work):
    """Partial-pivot Gaussian elimination, not the tridiagonal recurrence."""
    work.hit("dense_block_rhs_solves")
    n = len(rhs)
    if len(matrix)!=n or any(len(row)!=n for row in matrix):
        raise ValueError("dense dimensions")
    a = [[dec(x) for x in row]+[dec(rhs[i])] for i,row in enumerate(matrix)]
    work.snapshot("dense_elimination",{"augmented_matrix":a})
    pivots = []
    for k in range(n):
        work.current["row"] = k
        work.check()
        pivot = max(range(k,n),key=lambda i:abs(a[i][k]))
        if not a[pivot][k]:
            raise ValueError("singular dense block")
        a[k],a[pivot] = a[pivot],a[k]
        pivots.append(abs(a[k][k]))
        for i in range(k+1,n):
            if not a[i][k]:
                continue
            factor = a[i][k]/a[k][k]
            a[i][k] = dec(0)
            for j in range(k+1,n+1):
                a[i][j] -= factor*a[k][j]
    x = [dec(0)]*n
    work.current["values"]["solution"] = x
    for i in range(n-1,-1,-1):
        x[i]=(a[i][-1]-sum((a[i][j]*x[j] for j in range(i+1,n)),dec(0)))/a[i][i]
    residuals = [sum((dec(matrix[i][j])*x[j] for j in range(n)),dec(0))-dec(rhs[i]) for i in range(n)]
    return {"values":x,"residuals":residuals,"minimum_pivot":min(pivots)}
