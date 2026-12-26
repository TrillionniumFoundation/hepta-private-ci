"""Minimum-norm action inequalities and exact combined-halfspace certificates."""
import time
from fractions import Fraction as F


class FunctionBudget(Exception):
    pass


class NumericalLimit(Exception):
    pass


def compile_problem(np,data,margin):
    phi,base = data['phi'],data['base']
    m = len(data['row'])
    matrix = np.zeros((m,159),dtype='<f8')
    exact_b = []
    for k,(n,a,b,strict) in enumerate(zip(data['row'],data['winner'],data['other'],data['strict'])):
        n,a,b = int(n),int(a),int(b)
        if a in (1,2,3):
            matrix[k,(a-1)*53:a*53] += phi[n]
        if b in (1,2,3):
            matrix[k,(b-1)*53:b*53] -= phi[n]
        exact_b.append(F(float(base[n,b]))-F(float(base[n,a]))+(margin if strict else 0))
    assert np.isfinite(matrix).all() and np.all(np.any(matrix != 0,axis=1))
    return matrix,np.asarray([float(x) for x in exact_b],dtype='<f8'),exact_b


def optimize(np,minimize,matrix,rhs,progress):
    started = time.process_time()
    state = dict(function_calls_started=0,function_calls_completed=0,
        matvecs_started=0,matvecs_completed=0,accepted_iterations=0,last_lambda=None,
        last_value=None,last_gradient_norm=None)

    def objective(multiplier):
        if state['function_calls_started'] >= 8192:
            raise FunctionBudget('predeclared 8192 analytic objective/gradient calls')
        state['function_calls_started'] += 1
        assert np.isfinite(multiplier).all() and np.min(multiplier) >= 0
        state['matvecs_started'] += 1
        primal = matrix.T@multiplier
        state['matvecs_completed'] += 1
        state['matvecs_started'] += 1
        gradient = matrix@primal-rhs
        state['matvecs_completed'] += 1
        value = .5*float(primal@primal)-float(rhs@multiplier)
        if not np.isfinite(value) or not np.isfinite(gradient).all():
            raise NumericalLimit('nonfinite objective or analytic gradient; retain last finite dual')
        state['function_calls_completed'] += 1
        state['last_lambda'] = multiplier.copy()
        state['last_value'] = value
        state['last_gradient_norm'] = float(np.linalg.norm(gradient))
        return value,gradient

    def callback(multiplier):
        state['accepted_iterations'] += 1
        if state['accepted_iterations'] % 64 == 0:
            progress(multiplier,state)
        if state['accepted_iterations'] >= 4096:
            raise StopIteration

    try:
        result = minimize(objective,np.zeros(len(rhs)),method='L-BFGS-B',jac=True,
            bounds=[(0,None)]*len(rhs),callback=callback,
            options=dict(maxiter=4096,maxfun=8192,maxls=50,maxcor=20,ftol=1e-15,gtol=1e-10))
        multiplier = np.maximum(result.x,0.0)
        status = dict(optimizer_success=bool(result.success),status=int(result.status),
            message=str(result.message),reported_iterations=int(result.nit),reported_calls=int(result.nfev))
    except (FunctionBudget,NumericalLimit) as error:
        assert state['last_lambda'] is not None
        multiplier = state['last_lambda'].copy()
        status = dict(optimizer_success=False,status=type(error).__name__,message=str(error))
    assert np.isfinite(multiplier).all() and np.min(multiplier) >= 0
    before = time.process_time()
    candidate = matrix.T@multiplier
    candidate_finite = bool(np.isfinite(candidate).all())
    detail = dict({k:v for k,v in state.items() if k != 'last_lambda'},**status,
        optimization_CPU_seconds=before-started,candidate_construction_CPU_seconds=time.process_time()-before,
        candidate_construction_matvecs=1,candidate_finite=candidate_finite,
        model_backpropagation_steps=0,dual_gradient_evaluations=state['function_calls_completed'])
    return multiplier,candidate.reshape(3,53) if candidate_finite else None,detail


def rational_certificate(data,multiplier,candidate,radius,margin):
    phi = [[F(float(v)) for v in row] for row in data['phi']]
    base = [[F(float(v)) for v in row] for row in data['base']]
    weights = [[F(0)]*3 for _ in phi]
    beta = F(0)
    multiply_adds = 0
    for weight,n,a,b,strict in zip(multiplier,data['row'],data['winner'],data['other'],data['strict']):
        weight,n,a,b = F(float(weight)),int(n),int(a),int(b)
        assert weight >= 0
        beta += weight*(base[n][b]-base[n][a]+(margin if strict else 0))
        if a in (1,2,3):
            weights[n][a-1] += weight
        if b in (1,2,3):
            weights[n][b-1] -= weight
    dual_vector = [[F(0)]*53 for _ in range(3)]
    for row,coefficient in zip(phi,weights):
        for action in range(3):
            if coefficient[action]:
                for j in range(53):
                    dual_vector[action][j] += coefficient[action]*row[j]
                    multiply_adds += 1
    norm2 = sum((x*x for row in dual_vector for x in row),F(0))
    impossible_all_radii = norm2 == 0 and beta > 0
    excludes = beta > 0 and (impossible_all_radii or beta*beta > radius*radius*norm2)
    certificate = dict(beta=str(beta),dual_vector_norm_squared=str(norm2),
        unscaled_weak_dual_value=str(beta-norm2/2),
        necessary_radius_squared=None if impossible_all_radii else str(beta*beta/norm2 if beta>0 and norm2 else F(0)),
        impossible_all_radii=impossible_all_radii,excludes_this_margin_problem=excludes,
        excludes_original_closed_domain=excludes and margin == 0,
        rational_dual_multiply_adds=multiply_adds,margin=str(margin),radius=str(radius),
        candidate=None)
    if candidate is None:
        return certificate
    delta = [[F(float(v)) for v in row] for row in candidate]
    parameter_norm2 = sum((x*x for row in delta for x in row),F(0))
    scores = []
    for row,original in zip(phi,base):
        score = original.copy()
        for action in range(3):
            score[action+1] += sum((delta[action][j]*row[j] for j in range(53)),F(0))
        scores.append(score)
    arm_violations = original_violations = strict_zeros = 0
    maximum_violation = F(0)
    minimum_original_gap = None
    for n,a,b,strict in zip(data['row'],data['winner'],data['other'],data['strict']):
        n,a,b = int(n),int(a),int(b)
        gap = scores[n][a]-scores[n][b]
        arm_gap = gap-(margin if strict else 0)
        arm_violations += arm_gap < 0
        original_violations += gap < 0
        strict_zeros += bool(strict) and gap == 0
        maximum_violation = max(maximum_violation,-arm_gap)
        minimum_original_gap = gap if minimum_original_gap is None else min(minimum_original_gap,gap)
    certificate['candidate'] = dict(norm_squared=str(parameter_norm2),inside_original_ball=parameter_norm2<=radius*radius,
        arm_violations=arm_violations,original_negative_gaps=original_violations,strict_zero_gaps=strict_zeros,
        maximum_arm_violation=str(maximum_violation),minimum_original_gap=str(minimum_original_gap),
        exact_original_greedy_constraints_met=original_violations==0 and strict_zeros==0,
        rational_primal_multiply_adds=len(phi)*159)
    return certificate
