"""42 separate exact QPs and a checked binary64 proposal boundary; no model calls."""
from dataclasses import dataclass
from fractions import Fraction as Q
import math
from qp_arithmetic import HEAD_ARITHMETIC_CAP, InternalFailure, Invalid, Limited
from qp_active_set import solve
from qp_problem import Problem, Solution, admit as admit_problem, verify as verify_problem

RIDGE=Q(1,64)
TRUST=Q(1,2)
ALPHAS=(Q(1,2),Q(1,4),Q(1,8))


@dataclass(frozen=True)
class HeadRequest:
    identity: str
    x_words: tuple
    weights: tuple
    theta_words: tuple
    gradient_words: tuple


@dataclass(frozen=True)
class Geometry:
    request: HeadRequest
    x: tuple
    theta: tuple
    gradient: tuple
    h: tuple


@dataclass(frozen=True)
class HeadDirection:
    geometry: Geometry
    columns: tuple
    direction: tuple
    arithmetic_attempts: int


def word(value,work):
    work.tick("float_parses")
    if type(value) is not str or len(value)>40:raise Invalid("Canonical binary64 hex is required")
    try:x=float.fromhex(value)
    except (ValueError,OverflowError) as exc:raise Invalid("Invalid binary64 word") from exc
    if not math.isfinite(x) or x.hex()!=value:
        raise Invalid("Only finite canonical binary64 hex words are accepted")
    return work.checked(Q.from_float(x))


def admit(request,work):
    if work.head_start is None:
        raise Invalid("Head admission requires an active charged head scope")
    if type(request) is not HeadRequest or type(request.identity) is not str or not 0<len(request.identity)<=128:
        raise Invalid("A named frozen head request is required")
    if any(type(x) is not tuple for x in
           (request.x_words,request.weights,request.theta_words,request.gradient_words)):
        raise Invalid("Immutable head input tuples are required")
    if len(request.x_words) not in (2,4) or len(request.weights)!=len(request.x_words):
        raise Invalid("Only the fixed two-static or four-query visible rows are admitted")
    for row in request.x_words:
        if type(row) is not tuple or len(row)!=9:raise Invalid("Visible row must have nine entries")
    for matrix in (request.theta_words,request.gradient_words):
        if len(matrix)!=9 or any(type(row) is not tuple or len(row)!=42 for row in matrix):
            raise Invalid("Head arrays must be nine by forty-two with bias last")
    for value in request.weights:work.checked(value)
    if any(x<0 for x in request.weights) or work.total(request.weights)!=1:
        raise Invalid("Declared exact metric row weights must be a probability vector")
    x=tuple(tuple(word(v,work) for v in row) for row in request.x_words)
    theta=tuple(tuple(word(v,work) for v in row) for row in request.theta_words)
    gradient=tuple(tuple(word(v,work) for v in row) for row in request.gradient_words)
    if any(row[-1]!=1 or any(not -1<=v<=1 for v in row[:-1]) for row in x):
        raise Invalid("Visible features must be bounded and bias exactly one")
    if any(not -(2 if i==8 else 1)<=theta[i][j]<=(2 if i==8 else 1)
           for i in range(9) for j in range(42)):
        raise Invalid("The unchanged weight/bias boxes are required before any column solve")
    h=tuple(tuple(work.add(work.total(work.mul(r,work.mul(row[i],row[j]))
                for row,r in zip(x,request.weights)),RIDGE if i==j else Q())
                for j in range(9)) for i in range(9))
    value=Geometry(request,x,theta,gradient,h)
    work.emit("head_admitted_before_solve",identity=request.identity,x_words=request.x_words,
              weights=request.weights,theta_words=request.theta_words,
              gradient_words=request.gradient_words,h=h,ridge=RIDGE,trust=TRUST)
    return value


def column_problem(geometry,column,work):
    if type(geometry) is not Geometry or type(column) is not int or not 0<=column<42:
        raise Invalid("A bound geometry and fixed column index are required")
    a=[];b=[]
    for i in range(9):
        radius=Q(2 if i==8 else 1)
        row=tuple(Q(i==j) for j in range(9))
        a.extend((row,tuple(-x for x in row)))
        b.extend((work.sub(radius,geometry.theta[i][column]),
                  work.add(radius,geometry.theta[i][column])))
    for row in geometry.x:
        a.extend((row,tuple(-x for x in row)));b.extend((TRUST,TRUST))
    return Problem(geometry.request.identity+"/column/"+str(column),geometry.h,
        tuple(geometry.gradient[i][column] for i in range(9)),tuple(a),tuple(b))


def solve_head(request,work):
    began=work.counts["arithmetic_attempts"]
    complete=False
    work.begin_head(getattr(request,"identity","invalid"))
    try:
        geometry=admit(request,work)
        solutions=[]
        for j in range(42):
            pb=column_problem(geometry,j,work)
            solution=solve(pb,work)
            if solution.problem is not pb:raise InternalFailure("Cross-column witness")
            solutions.append(solution)
            paid=work.counts["arithmetic_attempts"]-began
            work.emit("head_column_returned",identity=request.identity,column=j,
                      cumulative_arithmetic=paid,witness=solution.witness)
        d=tuple(tuple(solutions[j].direction[i] for j in range(42)) for i in range(9))
        result=HeadDirection(geometry,tuple(solutions),d,work.counts["arithmetic_attempts"]-began)
        work.emit("head_direction_returned",identity=request.identity,direction=d,
                  exact_zero_direction=not any(x for row in d for x in row),
                  arithmetic_attempts=result.arithmetic_attempts)
        complete=True
        return result
    finally:
        work.end_head(complete)


def check_candidate(geometry,words,work):
    if (type(geometry) is not Geometry or type(words) is not tuple or len(words)!=9
            or any(type(row) is not tuple or len(row)!=42 for row in words)):
        raise Invalid("Candidate dimensions or owner differ")
    candidate=tuple(tuple(word(v,work) for v in row) for row in words)
    delta=tuple(tuple(work.sub(candidate[i][j],geometry.theta[i][j]) for j in range(42))
                for i in range(9))
    box=all(-(2 if i==8 else 1)<=candidate[i][j]<=(2 if i==8 else 1)
            for i in range(9) for j in range(42))
    effects=[]
    for row in geometry.x:
        values=[]
        for j in range(42):
            work.tick("candidate_trust_rows")
            values.append(work.dot(row,tuple(delta[i][j] for i in range(9))))
        effects.append(tuple(values))
    trust=all(abs(v)<=TRUST for row in effects for v in row)
    value={"box_feasible":box,"exact_saved_x_trust_feasible":trust,"delta":delta,
           "logit_changes_as_exact_saved_words":tuple(effects),
           "all_parameter_words_unchanged":words==geometry.request.theta_words}
    work.emit("candidate_checked_before_decision",identity=geometry.request.identity,
              candidate_words=words,record=value)
    return value


def convert_direction(direction,work):
    if (type(direction) is not tuple or len(direction)!=9
            or any(type(row) is not tuple or len(row)!=42 for row in direction)):
        raise Invalid("Exact direction must be nine by forty-two")
    cast=[];underflow=[]
    for i,row in enumerate(direction):
        current=[]
        for j,value in enumerate(row):
            work.checked(value)
            work.tick("direction_float_conversions")
            number=float(value)
            if not math.isfinite(number):raise Limited("Nonfinite direction conversion")
            if value!=0 and number==0:underflow.append((i,j))
            current.append(number)
        cast.append(tuple(current))
    result={"cast":tuple(cast),"words":tuple(tuple(x.hex() for x in row) for row in cast),
            "nonzero_coordinates_rounded_to_zero":tuple(underflow)}
    work.emit("direction_conversion_before_decision",record=result)
    return result


def _exact_matrix(matrix,rows,columns,work):
    if (type(matrix) is not tuple or len(matrix)!=rows
            or any(type(row) is not tuple or len(row)!=columns for row in matrix)):
        raise Invalid("Consumer exact matrix dimensions differ")
    for row in matrix:
        for value in row:work.checked(value)


def verify_head_direction(request,direction,work):
    """Reconstruct the declared request, then check every column's actual KKT."""
    geometry=admit(request,work)
    if (type(direction) is not HeadDirection or type(direction.columns) is not tuple
            or len(direction.columns)!=42 or type(direction.geometry) is not Geometry):
        raise Invalid("A complete forty-two-column direction is required")
    claimed=direction.geometry
    if type(claimed.request) is not HeadRequest or claimed.request!=request:
        raise Invalid("Direction request differs from the separate declared request")
    _exact_matrix(claimed.x,len(geometry.x),9,work)
    _exact_matrix(claimed.theta,9,42,work)
    _exact_matrix(claimed.gradient,9,42,work)
    _exact_matrix(claimed.h,9,9,work)
    _exact_matrix(direction.direction,9,42,work)
    if claimed!=geometry:
        raise Invalid("Claimed geometry differs from the re-admitted request")
    for j,solution in enumerate(direction.columns):
        problem=column_problem(geometry,j,work)
        if type(solution) is not Solution:
            raise Invalid("A complete column solution record is required")
        n,m=admit_problem(solution.problem,work)
        if solution.problem!=problem:
            raise Invalid("Column problem differs from canonical request geometry")
        if (type(solution.direction) is not tuple or len(solution.direction)!=n
                or type(solution.multipliers) is not tuple or len(solution.multipliers)!=m):
            raise Invalid("Consumer direction or multiplier dimensions differ")
        for value in solution.direction+solution.multipliers:work.checked(value)
        if tuple(direction.direction[i][j] for i in range(9))!=solution.direction:
            raise Invalid("Aggregate direction and column witness differ")
        try:
            witness=verify_problem(problem,solution.direction,solution.multipliers,work)
        except InternalFailure as exc:
            raise Invalid("Consumer exact KKT verification rejected the column") from exc
        work.emit("consumer_column_verified",identity=request.identity,column=j,
                  canonical_problem=problem,recomputed_witness=witness,counts=dict(work.counts))
    return geometry


def _propose_verified(geometry,direction,work):
    converted=convert_direction(direction.direction,work)
    cast=converted["cast"]
    underflow=converted["nonzero_coordinates_rounded_to_zero"]
    if underflow:
        return {"status":"direction_not_representable","underflow_coordinates":underflow,
                "proposals":(),"qp_exact_zero":False}
    outputs=[]
    for alpha in ALPHAS:
        rows=[]
        for i in range(9):
            radius=float(2 if i==8 else 1)
            row=[]
            for j in range(42):
                work.tick("candidate_coordinates")
                old=float.fromhex(geometry.request.theta_words[i][j])
                value=max(-radius,min(radius,old+float(alpha)*cast[i][j]))
                row.append(value.hex())
            rows.append(tuple(row))
        words=tuple(rows)
        checked=check_candidate(geometry,words,work)
        status=("admissible" if checked["box_feasible"] and checked["exact_saved_x_trust_feasible"]
                else "representation_infeasible")
        if checked["all_parameter_words_unchanged"] and any(v for row in direction.direction for v in row):
            status="candidate_collapsed"
        record={"alpha":alpha,"candidate_words":words,"status":status,"checks":checked}
        work.emit("proposal_returned",identity=geometry.request.identity,record=record)
        outputs.append(record)
    return {"status":"proposed","proposals":tuple(outputs),
            "qp_exact_zero":not any(v for row in direction.direction for v in row)}


def proposals(request,direction,work):
    """No proposal/zero claim precedes canonical reconstruction and full KKT."""
    began=dict(work.counts)
    complete=False
    identity=(request.identity if type(request) is HeadRequest and type(request.identity) is str
              else "invalid")
    work.begin_head("consumer/"+str(identity))
    try:
        geometry=verify_head_direction(request,direction,work)
        result=_propose_verified(geometry,direction,work)
        work.emit("consumer_returned",identity=request.identity,record=result,
                  actual_work_delta={k:work.counts[k]-began[k] for k in began},
                  producer_reported_arithmetic_not_used=True)
        complete=True
        return result
    finally:
        work.end_head(complete)
