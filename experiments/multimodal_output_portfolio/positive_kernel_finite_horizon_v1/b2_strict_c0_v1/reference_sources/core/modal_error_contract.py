"""Exact rational sufficient predicates; not a claim of observed critic error.

All quantities refer to one fixed real operator/domain. Source-only; no
exponential/log approximations, model, native worker, target or solver calls.
"""
from fractions import Fraction as F


def _f(x, name, *, nonnegative=False):
    if type(x) is not F or (nonnegative and x < 0):
        raise TypeError(name+' must be an explicit exact Fraction')
    return x


def whole_box(weights, increments, lower, upper, rho_min, kappa_min, amplitude_max):
    """Two-atom population law, Z=(v_plus-v_minus)/(x_plus-x_minus).

    The same state/coefficients/increments/law are held fixed while child
    values range over the ENTIRE square [lower,upper]^2, not just saved points.
    """
    if (type(weights) is not tuple or type(increments) is not tuple
            or len(weights)!=2 or len(increments)!=2):raise ValueError('Two explicit atoms')
    for x in (*weights,*increments,lower,upper,rho_min,kappa_min,amplitude_max):_f(x,'box operand')
    if (min(weights)<=0 or lower>=upper or rho_min<=0 or kappa_min<0
            or amplitude_max<0 or increments[0]==increments[1]):
        raise ValueError('Positive support, nondegenerate increments and monotone cubic')
    total=sum(weights,F());p=tuple(w/total for w in weights)
    dx=increments[1]-increments[0];width=upper-lower
    margin=min(p)*dx*dx-2*amplitude_max*width
    if margin<=0:raise ValueError('Sufficient WHOLE-box monotonicity gate not proved')
    return {'normalized_weights':p,'increment_difference':dx,'box_width':width,
        'strict_margin':margin,'sup_norm_contraction':1/(1+rho_min),
        'coefficient_and_law_fixed_in_comparison':True,
        'input_box_invariance_proved_here':False,'IEEE_enclosure_proved_here':False}


def node_error(emit_error, continuations, *, aggregation_error=F(), outside_fee_error=F()):
    """Finite-horizon max/CE error; Emit error is NEVER discounted by depth.

    Each continuation tuple=(local_operator_error,L,tuple(child_errors)).
    CE uses the SAME positive weights on both sides. L applies only to its
    continuation child edge. Law/driver/fee approximation belongs in local
    error, not silently in a previously certified L.
    """
    _f(emit_error,'emit',nonnegative=True)
    _f(aggregation_error,'aggregation',nonnegative=True)
    _f(outside_fee_error,'outside fee',nonnegative=True)
    action_errors=[emit_error]
    if type(continuations) is not tuple:raise TypeError('Finite continuation table')
    for local,L,children in continuations:
        _f(local,'local error',nonnegative=True);_f(L,'L',nonnegative=True)
        if not 0<=L<=1 or type(children) is not tuple or not children:
            raise ValueError('Contractive continuation with finite children')
        for e in children:_f(e,'child error',nonnegative=True)
        action_errors.append(local+L*max(children))
    return {'action_errors':tuple(action_errors),
        'value_error':max(action_errors)+aggregation_error+outside_fee_error,
        'independent_current_policy_or_critic_error_not_automatically_included':True}


def pre_entry_decision(estimates, errors, allowed, *, entry_fee, critic_fee):
    """Conditional robust action decision; errors must be justified externally.

    Index0 is pre-entry static Stop; indices1..4 are continuation values before
    this one entry fee. The critic has already cost critic_fee in BOTH cases.
    A rejected continuation defaults to Stop, which still loses critic_fee
    versus an offline constant-Stop baseline. No free router is invented.
    """
    if (type(estimates) is not tuple or type(errors) is not tuple or type(allowed) is not tuple
            or len(estimates)!=5 or len(errors)!=5 or len(allowed)!=5
            or any(type(a) is not bool for a in allowed) or not allowed[0]):
        raise ValueError('Five declared actions including feasible Stop')
    for x in estimates:_f(x,'estimate')
    for e in errors:_f(e,'uniform error',nonnegative=True)
    _f(entry_fee,'entry fee',nonnegative=True);_f(critic_fee,'critic fee',nonnegative=True)
    bounds=tuple((v-e,v+e) for v,e in zip(estimates,errors))
    safe=tuple(a for a in range(1,5) if allowed[a]
        and bounds[a][0]-entry_fee-critic_fee>bounds[0][1])
    action=max(safe,key=lambda a:(bounds[a][0],-a)) if safe else 0
    return {'chosen':action,'all_intervals':bounds,'safe_continuations':safe,
        'conditional_lower_gain_against_free_static':
            bounds[action][0]-entry_fee-critic_fee-bounds[0][1] if action else -critic_fee,
        'entry_fee_paid':entry_fee if action else F(), 'critic_fee_paid':critic_fee,
        'uniform_error_is_a_caller_premise_not_inferred_from_training_loss':True,
        'independent_CE_risk_gate_still_required':True,'automatic_deployment':False}


def interval_endpoint_gate(old_J, new_J, old_CE, new_CE, *, ndu_margin, risk_floor):
    """Real endpoint adoption predicate after COMPLETE new hard generation.

    The caller binds same input/target law, fixed psi, all costs, full owner,
    source, complete output seals and valid interval provenance. This scalar
    predicate alone cannot authenticate those premises or issue deployment.
    """
    for interval in (old_J,new_J,old_CE,new_CE):
        if type(interval) is not tuple or len(interval)!=2:raise TypeError('Exact interval')
        for x in interval:_f(x,'interval endpoint')
        if interval[0]>interval[1]:raise ValueError('Ordered real interval')
    _f(ndu_margin,'strict gain margin',nonnegative=True);_f(risk_floor,'risk baseline')
    return {'NDU_gain_lower':new_J[0]-old_J[1],
        'NDU_pass':new_J[0]>old_J[1]+ndu_margin,
        'CE_pass':new_CE[0]>=risk_floor,
        'CE_change_lower':new_CE[0]-old_CE[1],
        'all_hard_outputs_and_fees_must_be_rebound':True,'automatic_adoption':False}


def perfect_continuation_ceiling(maximum_gross,terminal_fee,current_fee,root_fee,rho_min):
    """A real upper bound; nonnegative kappa/A and normalized law are premises.

    terminal_fee is BEFORE C0. current_fee and root_fee are AFTER C0. This
    function deliberately does not move costs across a noncash-additive C0.
    It assumes all child net values are bounded above by maximum_gross minus
    the same terminal fee. Unequal costs need their smallest child fee here.
    """
    for value in (maximum_gross,terminal_fee,current_fee,root_fee,rho_min):
        _f(value,'explicit ceiling operand',nonnegative=True)
    if maximum_gross>1 or rho_min<=0:raise ValueError('Unit quality and positive rho')
    child_upper=maximum_gross-terminal_fee
    return {'child_upper':child_upper,
        'continuation_upper':max(F(),child_upper/(1+rho_min))-current_fee-root_fee,
        'premises_not_verified_here':('normalized_positive_law','kappa>=0','A>=0',
            'implicit_real_root','complete_fixed_fee_placement'),
        'does_not_imply_that_IEEE_return_is_outward_bounded':True}
