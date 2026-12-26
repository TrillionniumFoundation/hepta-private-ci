"""Bounded feasible active-set solver. Limits are failure, never stationarity."""
from fractions import Fraction as Q
from qp_arithmetic import InternalFailure, Invalid, ITERATION_CAP, Limited
from qp_linear import rank, solve_square
from qp_problem import Solution, admit, verify


def solve(problem,work,*,iteration_cap=ITERATION_CAP):
    if type(iteration_cap) is not int or not 0<=iteration_cap<=ITERATION_CAP:
        raise Invalid("The iteration cap may only tighten 128")
    if work.column is not None:
        raise Invalid("Nested exact column solves are forbidden")
    complete=False
    try:
        work.begin_column(problem.identity if hasattr(problem,"identity") else "invalid")
        n,m=admit(problem,work)
        d=(Q(),)*n
        active=[]
        for j in range(m):
            if problem.b[j]==0:
                rows=tuple(problem.a[k] for k in active+[j])
                if rank(rows,n,work)>len(active):active.append(j)
        seen=set()
        for iteration in range(iteration_cap):
            work.tick("iterations")
            key=(d,tuple(active))
            work.emit("iteration_started",identity=problem.identity,iteration=iteration,
                      direction=d,active=tuple(active),column_arithmetic=work.column_arithmetic)
            if key in seen:
                raise Limited("Exact active-set cycle detected")
            seen.add(key)
            hd=tuple(work.dot(row,d) for row in problem.h)
            residual=tuple(work.sub(g,value) for g,value in zip(problem.g,hd))
            k=len(active)
            matrix=tuple(tuple(problem.h[i])+tuple(problem.a[j][i] for j in active)
                         for i in range(n))
            matrix+=tuple(tuple(problem.a[j])+(Q(),)*k for j in active)
            values=solve_square(matrix,residual+(Q(),)*k,work,
                                problem.identity+"/iteration/"+str(iteration))
            p,lam=values[:n],values[n:]
            work.emit("search_direction_returned",identity=problem.identity,iteration=iteration,
                      p=p,active=tuple(active),multipliers=lam,direction=d)
            if not any(p):
                negative=[j for j,value in zip(active,lam) if value<0]
                if not negative:
                    multipliers=[Q() for _ in range(m)]
                    for j,value in zip(active,lam):multipliers[j]=value
                    witness=verify(problem,d,tuple(multipliers),work)
                    witness["iterations"]=iteration+1
                    witness["active"]=tuple(active)
                    solution=Solution(problem,d,tuple(multipliers),witness)
                    work.emit("column_solution_before_return",identity=problem.identity,
                              witness=witness,counts=dict(work.counts))
                    complete=True
                    return solution
                removed=min(negative)
                active.remove(removed)
                work.emit("constraint_removed",identity=problem.identity,iteration=iteration,
                          constraint=removed)
                continue
            alpha=Q(1);blocker=None
            candidates=[]
            for j in range(m):
                slack=work.sub(problem.b[j],work.dot(problem.a[j],d))
                rate=work.dot(problem.a[j],p)
                if slack<0:
                    work.emit("feasibility_failure",constraint=j,slack=slack,direction=d)
                    raise InternalFailure("The feasible active-set invariant was lost")
                if j not in active and rate>0:
                    bound=work.div(slack,rate)
                    candidates.append((j,bound))
                    if bound<alpha or (bound==alpha and bound<1 and (blocker is None or j<blocker)):
                        alpha,blocker=bound,j
            new=tuple(work.add(x,work.mul(alpha,y)) for x,y in zip(d,p))
            work.emit("step_returned_before_assert",identity=problem.identity,iteration=iteration,
                      alpha=alpha,blocker=blocker,all_positive_rate_bounds=tuple(candidates),
                      old_direction=d,new_direction=new)
            if not 0<=alpha<=1:raise InternalFailure("Invalid exact step")
            if any(work.dot(row,new)>b for row,b in zip(problem.a,problem.b)):
                raise InternalFailure("Returned exact step is infeasible")
            d=new
            if alpha<1:
                if blocker is None:raise InternalFailure("A bounded step has no blocker")
                proposed=sorted(active+[blocker])
                if rank(tuple(problem.a[j] for j in proposed),n,work)!=len(proposed):
                    raise InternalFailure("Blocking row is not independent")
                active=proposed
        work.emit("iteration_limit",identity=problem.identity,direction=d,active=tuple(active),
                  iteration_cap=iteration_cap,counts=dict(work.counts))
        raise Limited("128-or-tighter active-set iteration limit reached without exact KKT")
    except BaseException as exc:
        work.emit("column_failed",identity=getattr(problem,"identity","invalid"),
                  exception_type=type(exc).__name__,message=str(exc),counts=dict(work.counts))
        raise
    finally:
        if work.column is not None:work.end_column(complete)
