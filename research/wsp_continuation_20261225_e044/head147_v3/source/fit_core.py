"""Same compiled quadratic and ball for algebraic editing and head-gradient Adam."""
from fractions import Fraction as F
import time


def exact_spd_margin(matrices, margin):
    """Exact LDL proves each binary64 Gram minus margin*I is positive definite."""
    pivots = []
    for matrix in matrices:
        n = len(matrix)
        a = [[F(float(x)) for x in row] for row in matrix]
        assert all(a[i][j] == a[j][i] for i in range(n) for j in range(n))
        lower = [[F(0)]*n for _ in range(n)]
        diagonal = []
        for j in range(n):
            value = a[j][j]-margin-sum((lower[j][k]**2*diagonal[k] for k in range(j)), F(0))
            assert value > 0
            assert value.numerator.bit_length() <= 65536 and value.denominator.bit_length() <= 65536
            diagonal.append(value)
            lower[j][j] = F(1)
            for i in range(j+1,n):
                numerator = a[i][j]-sum((lower[i][k]*lower[j][k]*diagonal[k]
                                        for k in range(j)), F(0))
                lower[i][j] = numerator/value
        pivots.append([str(x) for x in diagonal])
    return pivots


def project(np, delta, radius):
    norm = float(np.linalg.norm(delta))
    target = float(radius)*(1-2**-40)
    if norm > target:
        delta = delta*(target/norm)
    return delta


def direct(np, gram, rhs, radius):
    assert radius > 0
    eigenvalues, basis = np.linalg.eigh(gram)
    assert np.isfinite(eigenvalues).all() and (eigenvalues > 0).all()
    projected_rhs = np.einsum('aij,ai->aj', basis, rhs)

    def value(mu):
        return np.einsum('aij,aj->ai', basis, projected_rhs/(eigenvalues+mu))

    mu = 0.0
    unbounded = value(mu)
    bracket_steps = bisections = 0
    if float(np.linalg.norm(unbounded)) > float(radius):
        low, high = 0.0, 1.0
        while float(np.linalg.norm(value(high))) > float(radius):
            high *= 2.0
            bracket_steps += 1
            assert bracket_steps <= 64
        for _ in range(96):
            middle = (low+high)/2
            if float(np.linalg.norm(value(middle))) > float(radius):
                low = middle
            else:
                high = middle
            bisections += 1
        mu = high
    delta = project(np, value(mu), radius)
    return delta, dict(multiplier=mu, eigenvalue_min=float(eigenvalues.min()),
        eigenvalue_max=float(eigenvalues.max()), bracket_steps=bracket_steps,
        bisections=bisections, unconstrained_norm=float(np.linalg.norm(unbounded)),
        gradient_evaluations=0, parameter_constructions=1)


def adam(np, gram, rhs, radius, steps=4096):
    delta = np.zeros_like(rhs)
    first, second = np.zeros_like(delta), np.zeros_like(delta)
    trace = []
    for step in range(1, steps+1):
        gradient = 2*(np.einsum('aij,aj->ai', gram, delta)-rhs)
        first = .9*first+.1*gradient
        second = .999*second+.001*gradient*gradient
        delta -= .01*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)
        delta = project(np, delta, radius)
        assert np.isfinite(delta).all()
        if step in (1,16,64,256,1024,4096):
            trace.append(dict(step=step, norm=float(np.linalg.norm(delta)),
                objective_without_constant=float(np.einsum('ai,aij,aj->',delta,gram,delta)
                                                  -2*np.sum(rhs*delta))))
    return delta, dict(steps=steps, gradient_evaluations=steps,
        real_parameter_update_steps=steps, compiled_Gram_matrix_vector_products=3*steps, trace=trace)


def rational_certificate(gram, rhs, constant, radius, margin, delta, multiplier):
    """Certified lower bound for the exact real quadratic defined by saved F64 words."""
    mu = F(float(multiplier))
    assert mu >= 0 and margin > 0
    norm_squared = F(0)
    objective = F(float(constant))
    residual_squared = F(0)
    for g, b, x in zip(gram, rhs, delta):
        g = [[F(float(v)) for v in row] for row in g]
        b = [F(float(v)) for v in b]
        x = [F(float(v)) for v in x]
        norm_squared += sum((v*v for v in x), F(0))
        for i in range(len(x)):
            product = sum((g[i][j]*x[j] for j in range(len(x))), F(0))
            objective += x[i]*product-2*b[i]*x[i]
            residual_squared += (product+mu*x[i]-b[i])**2
    assert norm_squared <= radius*radius
    lower = (objective+mu*(norm_squared-radius*radius)
             -residual_squared/(margin+mu))
    assert lower <= objective
    return dict(norm_squared=str(norm_squared), objective=str(objective),
        lower_bound=str(lower), gap=str(objective-lower),
        residual_squared=str(residual_squared), multiplier=str(mu),
        certified_domain='exact real quadratic of frozen binary64 Gram/RHS, exact declared radius',
        proof='LDL G>=mI; inf L_mu >= L_mu(x)-||(G+muI)x-b||^2/(m+mu)')


def solve(np, gram, rhs, constant, radius, ridge):
    assert gram.shape == (3,53,53) and rhs.shape == (3,53)
    assert np.isfinite(gram).all() and np.isfinite(rhs).all()
    assert np.array_equal(gram, gram.transpose(0,2,1))
    start = time.process_time()
    pivots = exact_spd_margin(gram, ridge/2)
    shared_proof_cpu = time.process_time()-start
    start = time.process_time()
    edited, direct_result = direct(np, gram, rhs, radius)
    direct_result['CPU_seconds'] = time.process_time()-start
    start = time.process_time()
    trained, adam_result = adam(np, gram, rhs, radius)
    adam_result['CPU_seconds'] = time.process_time()-start
    start = time.process_time()
    direct_result['certificate'] = rational_certificate(gram,rhs,constant,radius,ridge/2,
                                                       edited,direct_result['multiplier'])
    adam_result['certificate'] = rational_certificate(gram,rhs,constant,radius,ridge/2,
                                                     trained,0.0)
    common_lower = F(direct_result['certificate']['lower_bound'])
    for result in (direct_result,adam_result):
        gap = F(result['certificate']['objective'])-common_lower
        assert gap >= 0
        result['gap_to_shared_certified_lower_bound'] = str(gap)
    return edited, trained, dict(direct=direct_result, adam=adam_result,
        strong_convexity_margin=str(ridge/2), exact_LDL_positive_pivots=pivots,
        shared_exact_LDL_CPU_seconds=shared_proof_cpu,
        exact_certificate_CPU_seconds=time.process_time()-start,
        new_Actor_calls=0, new_worlds=0)

