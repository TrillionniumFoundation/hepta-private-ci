"""Independent 90-digit HCSN count-budget references.

No candidate, shared CDF helper, or forest message engine is imported.
Small problems use full joint count enumeration. One-event paths retain
every (resource sum,last count) state. Derivatives replace a product factor;
they never divide by a probability. Exact binary64 inputs are converted
before physical waits or fee differences are formed.
"""
from fractions import Fraction
import itertools
import math
from mpmath import mp

PRECISION = 90


def _binary(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError("finite binary64 scalar required")
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("finite binary64 scalar required")
    return Fraction.from_float(x)


def _mp(x):
    return mp.mpf(x.numerator) / x.denominator


def _out(x):
    x = float(x)
    if not math.isfinite(x):
        raise ArithmeticError("reference output outside finite binary64")
    return x


def _product(values):
    p = mp.mpf(1)
    for x in values:
        p *= x
    return p


def _normal_cdf(x):
    return mp.erfc(-x / mp.sqrt(2)) / 2


def _first_passage(beta, diffusion, distance, time):
    """Reflection-principle CDF, survival and x,xx,t derivatives.

    dX=-beta dt+sqrt(2 diffusion)dW. Includes defective beta<0 laws.
    No clipping, probability floor, scipy or candidate primitive is used.
    """
    if diffusion <= 0 or distance <= 0:
        raise ValueError("positive diffusion and distance required")
    z = mp.mpf(0)
    if time <= 0:
        return z, mp.mpf(1), z, z, z
    sigma = mp.sqrt(2 * diffusion * time)
    a = (beta * time - distance) / sigma
    b = (-beta * time - distance) / sigma
    normalizer = mp.sqrt(2 * mp.pi)
    pa = mp.exp(-a*a/2) / normalizer
    pb = mp.exp(-b*b/2) / normalizer
    k = beta / diffusion
    e = mp.exp(k * distance)
    nb = _normal_cdf(b)
    cdf = _normal_cdf(a) + e*nb
    survival = _normal_cdf(-a) - e*nb
    dx = -pa/sigma + e*(k*nb-pb/sigma)
    dxx = -a*pa/sigma**2 + e*(k*k*nb-2*k*pb/sigma-b*pb/sigma**2)
    dt = distance*pa/(time*sigma)
    return cdf, survival, dx, dxx, dt


def _count_law(cell, now, remaining):
    """Complete renewal tails, with exact elapsed/age/refractory arithmetic."""
    beta, diffusion = _binary(cell["beta"]), _binary(cell["diffusion"])
    reset, refractory = _binary(cell["reset"]), _binary(cell["refractory"])
    coordinate = _binary(now["coordinate"])
    if min(diffusion, reset, refractory) <= 0 or remaining < 0:
        raise ValueError("invalid physical input")
    kind = now["kind"]
    if kind == "active":
        if coordinate <= 0:
            raise ValueError("positive active distance required")
        available, distance0 = remaining, coordinate
    elif kind == "refractory":
        if not 0 <= coordinate < refractory:
            raise ValueError("age outside [0,h)")
        available, distance0 = remaining-refractory+coordinate, reset
    else:
        raise ValueError("invalid phase")
    zero = mp.mpf(0)
    if available <= 0:
        return dict(p=[mp.mpf(1)], dx=[zero], dxx=[zero], dt=[zero],
                    terms=0, available=available, kind=kind, diffusion=_mp(diffusion))
    ratio = available/refractory
    terms = ratio.numerator//ratio.denominator+1
    if terms > 8:
        raise ValueError("reference scope is at most eight complete renewal tails")
    tails = [_first_passage(_mp(beta), _mp(diffusion),
                           _mp(distance0+(count-1)*reset),
                           _mp(available-(count-1)*refractory))
             for count in range(1, terms+1)]
    # Survival differences avoid cancellation between CDFs near one.
    p = [tails[0][1]]
    for i in range(terms-1):
        p.append(tails[i][0]-tails[i+1][0] if tails[i][0] <= mp.mpf(".5")
                 else tails[i+1][1]-tails[i][1])
    p.append(tails[-1][0])
    derivatives = []
    for column in (2, 3, 4):
        row = [-tails[0][column]]
        row.extend(tails[i][column]-tails[i+1][column] for i in range(terms-1))
        row.append(tails[-1][column])
        derivatives.append(row)
    if any(x < 0 for x in p):
        raise ArithmeticError("reference lost a nonnegative probability")
    if abs(mp.fsum(p)-1) > mp.mpf("1e-75"):
        raise ArithmeticError("complete reference mass failed")
    for row in derivatives:
        if abs(mp.fsum(row)) > mp.mpf("1e-70")*max(mp.mpf(1), max(map(abs,row))):
            raise ArithmeticError("reference derivative mass failed")
    return dict(p=p, dx=derivatives[0], dxx=derivatives[1], dt=derivatives[2],
                terms=terms, available=available, kind=kind, diffusion=_mp(diffusion))


def _prepare(problem, state, dual, maximum_cells):
    cells, current = problem["cells"], state["cells"]
    if not 1 <= len(cells) <= maximum_cells or len(current) != len(cells):
        raise ValueError("reference dimension outside its scope")
    duration, elapsed = _binary(problem["duration"]), _binary(state["elapsed"])
    if not 0 <= elapsed <= duration:
        raise ValueError("elapsed time outside original window")
    temperature, fixed_dual = _binary(problem["temperature"]), _binary(dual)
    if temperature <= 0 or fixed_dual < 0:
        raise ValueError("positive temperature and nonnegative dual required")
    if len(problem["hit_costs"]) != len(cells):
        raise ValueError("one hit cost per cell required")
    weights = problem["resource_weights"]
    if len(weights) != len(cells) or any(type(w) is not int or w < 0 for w in weights):
        raise ValueError("nonnegative integer resource weights required")
    prior, increments = [], []
    for cell, now in zip(cells, current):
        if type(cell["count"]) is not int or cell["count"] < 0:
            raise ValueError("nonnegative root history required")
        increment = now["added_count"]
        if type(increment) is not int or increment < 0:
            raise ValueError("nonnegative added history required")
        increments.append(increment)
        prior.append(cell["count"]+increment)
    pairs, seen = [], set()
    for row in problem["pair_costs"]:
        if len(row) != 3:
            raise ValueError("invalid pair row")
        i,j,fee = row
        if type(i) is not int or type(j) is not int or not 0 <= i < j < len(cells):
            raise ValueError("ordered pair indices required")
        if (i,j) in seen:
            raise ValueError("duplicate pair")
        seen.add((i,j))
        pairs.append((i,j,_binary(fee)))
    for name in ("resource_initial","resource_budget"):
        if type(problem[name]) is not int or problem[name] < 0:
            raise ValueError("nonnegative integer resource quantities required")
    remaining = duration-elapsed
    return dict(
        cells=cells, current=current,
        laws=[_count_law(c,s,remaining) for c,s in zip(cells,current)],
        linear=[_binary(v) for v in problem["hit_costs"]], pairs=pairs, prior=prior,
        weights=weights,
        used=problem["resource_initial"]+sum(w*n for w,n in zip(weights,increments)),
        budget=problem["resource_budget"], temperature=_mp(temperature),
        dual=_mp(fixed_dual), terminal=_mp(_binary(problem["terminal_cost"])))


def _cost(counts, data):
    """Direct full cost difference; no shifted-potential helper."""
    prior = data["prior"]
    value = sum((fee*k for fee,k in zip(data["linear"],counts)), Fraction(0))
    for i,j,fee in data["pairs"]:
        value += fee*((prior[i]+counts[i])*(prior[j]+counts[j])-prior[i]*prior[j])
    return value


def enumerate_reference(problem, state, dual):
    """One-to-four-cell complete enumeration, at 90 decimal digits."""
    with mp.workdps(PRECISION):
        data = _prepare(problem,state,dual,4)
        laws = data["laws"]
        size = len(laws)
        temperature, fixed_dual = data["temperature"],data["dual"]
        axes = [range(len(law["p"])) for law in laws]
        h,h_base,bad_h,good_h,bad_base,good_base = (mp.mpf(0) for _ in range(6))
        derivatives = [[mp.mpf(0) for _ in range(3)] for _ in laws]
        bad_derivatives = [[mp.mpf(0) for _ in range(3)] for _ in laws]
        marginals = [[mp.mpf(0) for _ in law["p"]] for law in laws]
        penalty = mp.exp(-fixed_dual/temperature)
        already_overflow = data["used"] > data["budget"]
        center = -fixed_dual/temperature if already_overflow else mp.mpf(0)
        center_scale = mp.exp(center)
        delta_partition,delta_base_partition = mp.mpf(0),mp.mpf(0)
        for counts in itertools.product(*axes):
            probability = _product(laws[i]["p"][k] for i,k in enumerate(counts))
            fee = _mp(_cost(counts,data))
            base_factor = mp.exp(-fee/temperature)
            overflow = data["used"]+sum(w*k for w,k in zip(data["weights"],counts)) > data["budget"]
            factor = base_factor*(penalty if overflow else 1)
            weighted = probability*factor
            # Cancel common penalties first, before subtracting a tiny fee.
            offset = -(fixed_dual/temperature if overflow else 0)-center
            difference = mp.expm1(offset-fee/temperature)
            delta_partition += probability*difference
            delta_base_partition += probability*mp.expm1(-fee/temperature)
            h += weighted
            h_base += probability*base_factor
            if overflow:
                bad_h += weighted
                bad_base += probability*base_factor
            else:
                good_h += weighted
                good_base += probability*base_factor
            for i,k in enumerate(counts):
                marginals[i][k] += weighted
                other = _product(laws[j]["p"][counts[j]] for j in range(size) if j != i)
                for column,name in enumerate(("dx","dxx","dt")):
                    replaced = laws[i][name][k]*other
                    # The derivative of complete total mass is zero.
                    derivatives[i][column] += replaced*center_scale*difference
                    if overflow:
                        bad_derivatives[i][column] += replaced*factor
        if h <= 0 or h_base <= 0:
            raise ArithmeticError("nonpositive reference partition")
        risk,feasible = bad_h/h,good_h/h
        log_h = center+mp.log1p(delta_partition) if abs(delta_partition) <= mp.mpf(".5") else mp.log(h)
        log_base = mp.log1p(delta_base_partition) if abs(delta_base_partition) <= mp.mpf(".5") else mp.log(h_base)
        rows = []
        total_time,risk_time = mp.mpf(0),mp.mpf(0)
        for i,(law,now) in enumerate(zip(laws,data["current"])):
            hx,hxx,ht = (v/h for v in derivatives[i])
            nx,nxx,nt = (v/h for v in bad_derivatives[i])
            qx = nx-risk*hx
            qxx = nxx-risk*hxx-2*hx*qx
            qt = nt-risk*ht
            if already_overflow:
                qx=qxx=qt=mp.mpf(0)
            vx,vxx,vz = -temperature*hx,-temperature*(hxx-hx*hx),-temperature*ht
            active = now["kind"] == "active"
            total_time += ht
            risk_time += qt
            rows.append(dict(
                kind=now["kind"],history_count=data["prior"][i],
                log_h_x=_out(hx) if active else None,
                h_xx_over_h=_out(hxx) if active else None,
                log_h_z=None if active else _out(ht),
                V_x=_out(vx) if active else None,V_xx=_out(vxx) if active else None,
                V_z=None if active else _out(vz),
                risk_x=_out(qx) if active else None,risk_xx=_out(qxx) if active else None,
                risk_z=None if active else _out(qt),
                u_star=_out(2*law["diffusion"]*hx) if active else 0.0,
                Z=_out(mp.sqrt(2*law["diffusion"])*vx) if active else 0.0))
        penalized = data["terminal"]-temperature*log_h
        # Independent positive variance integral for the incremental budget cost.
        # d KL(Q_r || Q_0)/dr = r q_r (1-q_r); scale to [0,1] for tiny r.
        extra = mp.mpf(0)
        if bad_base>0 and good_base>0 and fixed_dual>0:
            odds_log = mp.log(bad_base/good_base)
            ratio = fixed_dual/temperature
            def integrand(unit):
                q = 1/(1+mp.exp(-odds_log+ratio*unit))
                return unit*q*(1-q)
            extra = temperature*ratio*ratio*mp.quad(integrand,[0,1])
        original = data["terminal"]-temperature*log_base+extra
        return dict(
            h=_out(h),log_h=_out(log_h),conditional_risk=_out(risk),
            conditional_feasible=_out(feasible),penalized_value=_out(penalized),
            original_policy_value=_out(original),unpenalized_log_h=_out(log_base),
            constraint_extra_cost=_out(extra),
            h_horizon_over_h=_out(total_time),V_horizon=_out(-temperature*total_time),
            risk_horizon=_out(risk_time),cells=rows,
            controlled_count_marginals=[[_out(v/h) for v in row] for row in marginals],
            configurations=math.prod(map(len,axes)),precision_decimal_digits=PRECISION,
            reference_method="complete_joint_count_enumeration_no_probability_division")


def path_reference(problem, dual):
    """Uncapped resource/last-count transfer for one-event paths.

    All resource weights equal one and edges join consecutive indices.
    Missing edges have zero coupling. Every resource 0..N remains explicit.
    selected_cells uses integer Python keys, also stored as each row's index.
    """
    with mp.workdps(PRECISION):
        state = dict(elapsed=0.0,cells=[
            dict(kind=c["kind"],coordinate=c["coordinate"],added_count=0)
            for c in problem["cells"]])
        data = _prepare(problem,state,dual,128)
        size = len(data["laws"])
        if any(w != 1 for w in data["weights"]):
            raise ValueError("path reference requires unit resource weights")
        coupling = [Fraction(0) for _ in range(max(0,size-1))]
        for i,j,fee in data["pairs"]:
            if j != i+1:
                raise ValueError("path reference requires consecutive edges")
            coupling[i] = fee
        for law in data["laws"]:
            if any(v != 0 for name in ("p","dx","dxx","dt") for v in law[name][2:]):
                raise ValueError("complete one-event window required")
        selected = sorted(set((0,size//2,size-1)))
        temperature,fixed_dual = data["temperature"],data["dual"]
        factors,differentials = [],[]
        for i,law in enumerate(data["laws"]):
            linear = data["linear"][i]
            if i:
                linear += coupling[i-1]*data["prior"][i-1]
            if i+1 < size:
                linear += coupling[i]*data["prior"][i+1]
            row,drow = [],[]
            name = "dx" if law["kind"] == "active" else "dt"
            for k in (0,1):
                coefficient = mp.exp(-_mp(linear*k)/temperature)
                p = law["p"][k] if k < len(law["p"]) else mp.mpf(0)
                dp = law[name][k] if k < len(law["p"]) else mp.mpf(0)
                row.append(p*coefficient)
                drow.append(dp*coefficient)
            factors.append(row)
            differentials.append(drow)
        zero = mp.mpf(0)
        values = [[factors[0][0],zero],[zero,factors[0][1]]]
        dvalues = {target: ([[differentials[0][0],zero],[zero,differentials[0][1]]]
                            if target == 0 else [[zero,zero],[zero,zero]])
                   for target in selected}
        for i in range(1,size):
            edge_factor = mp.exp(-_mp(coupling[i-1])/temperature)
            new_values = [[mp.mpf(0),mp.mpf(0)] for _ in range(i+2)]
            new_derivatives = {target:[[mp.mpf(0),mp.mpf(0)] for _ in range(i+2)]
                               for target in selected}
            for resource,row in enumerate(values):
                for previous in (0,1):
                    prefix = row[previous]
                    for k in (0,1):
                        edge = edge_factor if previous and k else 1
                        factor = factors[i][k]*edge
                        new_values[resource+k][k] += prefix*factor
                        for target in selected:
                            value = dvalues[target][resource][previous]*factor
                            if target == i:
                                value += prefix*differentials[i][k]*edge
                            new_derivatives[target][resource+k][k] += value
            values,dvalues = new_values,new_derivatives
        penalty = mp.exp(-fixed_dual/temperature)
        h,h_base,bad_h,good_h,bad_base,good_base = (mp.mpf(0) for _ in range(6))
        dh,dn = {i:mp.mpf(0) for i in selected},{i:mp.mpf(0) for i in selected}
        for resource,row in enumerate(values):
            overflow = data["used"]+resource > data["budget"]
            factor = penalty if overflow else mp.mpf(1)
            mass = mp.fsum(row)
            h_base += mass
            weighted = mass*factor
            h += weighted
            if overflow:
                bad_h += weighted
            else:
                good_h += weighted
            for i in selected:
                derivative = mp.fsum(dvalues[i][resource])*factor
                dh[i] += derivative
                if overflow:
                    dn[i] += derivative
        if h <= 0 or h_base <= 0:
            raise ArithmeticError("nonpositive path partition")
        risk,feasible = bad_h/h,good_h/h
        log_h = mp.log(h)
        value = data["terminal"]-temperature*log_h
        original = value-fixed_dual*risk
        selected_rows = {}
        for i in selected:
            law = data["laws"][i]
            active = law["kind"] == "active"
            response,risk_response = dh[i]/h,dn[i]/h-risk*dh[i]/h
            selected_rows[i] = dict(
                index=i,kind=law["kind"],
                u_star=_out(2*law["diffusion"]*response) if active else 0.0,
                risk_x=_out(risk_response) if active else None,
                risk_z=None if active else _out(risk_response),
                log_h_x=_out(response) if active else None,
                log_h_z=None if active else _out(response))
        return dict(
            h=_out(h),log_h=_out(log_h),unpenalized_log_h=_out(mp.log(h_base)),
            q=_out(risk),value=_out(value),J=_out(original),
            conditional_risk=_out(risk),conditional_feasible=_out(feasible),
            penalized_value=_out(value),original_policy_value=_out(original),
            selected_cells=selected_rows,selected_indices=selected,
            full_resource_slots=size+1,configurations=2**size,
            precision_decimal_digits=PRECISION,
            reference_method="uncapped_full_resource_last_count_transfer")
