"""Independent exact hinge minimization on fixed small synthetic distributions."""
from fractions import Fraction as F
from directed_mixture import envelopes, compare, Q128


def pmf(losses):
    combined={}
    for loss,mass in losses:combined[F(loss)]=combined.get(F(loss),F(0))+F(mass)
    return [dict(payoff=str(-loss),mass=str(mass)) for loss,mass in sorted(combined.items())]


def oracle(worlds):
    atoms=[]
    for world in worlds:
        for row in world:atoms.append((-F(row['payoff']),F(row['mass'])/len(worlds)))
    mean=-sum(loss*mass for loss,mass in atoms)
    values=[eta+20*sum(mass*max(loss-eta,F(0)) for loss,mass in atoms)
            for eta in sorted({loss for loss,_ in atoms})]
    return mean,min(values)


def fixtures():
    big=(1<<1999)+1
    output=[('constant_zero',[pmf([(0,1)])]),
            ('constant_negative_loss',[pmf([(-3,1)])]),
            ('partial_atom_tail',[pmf([(-1,'1/3'),(2,'2/3')])]),
            ('nondyadic_loss',[pmf([('1/3','2/5'),('-7/11','3/5')])]),
            ('all_mass_rounds_away',[pmf([(0,'1/3'),(1,'1/3'),(2,'1/3')])]),
            ('long_input_denominator',[pmf([(1,F(1,big)),(-1,1-F(1,big))]),
                                       pmf([(2,F(1,big+2)),(-2,1-F(1,big+2))])]),
            ('worldwise_safe_global_risk_baseline',[pmf([(0,1)]),pmf([(2,1)])]),
            ('worldwise_safe_global_risk_candidate',
             [pmf([(10,'1/1000'),('-21/100','999/1000')]),pmf([(2,1)])])]
    for variant in range(8):
        worlds=[]
        for j in range(1+variant%3):
            worlds.append(pmf([(F(variant-j-3,3),'1/6'),(F(variant+j+1,5),'1/3'),
                               (F(7-variant+j,4),'1/2')]))
        output.append((f'fixed_grid_{variant}',worlds))
    return output


def qualification():
    records=[]
    for name,worlds in fixtures():
        truth_mean,truth_risk=oracle(worlds)
        axis=[f'synthetic_{j}' for j in range(len(worlds))]
        for scale in (2,8,128,Q128):
            bound=envelopes(worlds,axis,scale)
            mean=[F(v) for v in bound['reward_mean_interval']]
            risk=[F(v) for v in bound['cvar95_interval']]
            passed=mean[0]<=truth_mean<=mean[1] and risk[0]<=truth_risk<=risk[1]
            if not passed:raise AssertionError('independent hinge oracle outside directed envelope')
            records.append(dict(name=name,scale=str(scale),oracle_mean=str(truth_mean),
                oracle_cvar95=str(truth_risk),bounds=bound,passed=passed))
    negative=[]
    for name,worlds in (
        ('mass_not_one',[[dict(payoff='0',mass='1/2')]]),
        ('duplicate_payoff',[[dict(payoff='0',mass='1/2'),dict(payoff='0',mass='1/2')]]),
        ('negative_mass',[[dict(payoff='0',mass='-1'),dict(payoff='1',mass='2')]]),
        ('noncanonical_rational',[[dict(payoff='0/1',mass='1')]]),
        ('nonfinite_encoding',[[dict(payoff='nan',mass='1')]])):
        rejected=False
        try:envelopes(worlds,['bad_case'])
        except ValueError:rejected=True
        if not rejected:raise AssertionError('bad input accepted: '+name)
        negative.append(dict(name=name,rejected=True))
    a=envelopes([pmf([(0,1)])],['world_a'])
    b=envelopes([pmf([(0,1)])],['world_b'])
    try:compare(a,b)
    except ValueError:negative.append(dict(name='different_world_axis',rejected=True))
    else:raise AssertionError('different world axes accepted')
    baseline=fixtures()[6][1];candidate=fixtures()[7][1]
    bm,br=oracle(baseline);cm,cr=oracle(candidate)
    assert (bm,br,cm,cr)==(F(-1),F(2),F(-180021,200000),F(52,25))
    assert oracle([candidate[0]])[1]==F(-29,5000)
    assert (cm-bm)/(cr-br)==F(19979,16000)
    return dict(complete=True,distributions=16,envelope_checks=len(records),
        independent_reference='minimum exact hinge objective over all finite support eta',
        records=records,negative_checks=negative,
        per_world_vs_global_counterexample=dict(mean_gain=str(cm-bm),cvar95_regression=str(cr-br),
            utility_zero_crossing_kappa='19979/16000',candidate_first_world_cvar95='-29/5000'),
        model_forwards=0,DP=0,LP=0,RNG=0)
