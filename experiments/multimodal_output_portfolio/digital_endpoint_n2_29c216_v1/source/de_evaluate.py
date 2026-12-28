"""One fixed actual N2 endpoint capsule, five exact-real values; no gradients."""
from fractions import Fraction
from dyadic import I,S
from de_math import point,c0,ce
from de_contract import MODES
def row_value(math,row,trace):
    math.bump('endpoint_rows');eta=math.q(4)
    table={tuple(e['key']):e['hard_return'] for e in row['hard_entries']}
    fees=row['fees']
    logs=[point(math,x) for x in row['policy']['log_words']]
    weights=[math.exp(x,trace) for x in logs]
    static=point(math,table[('static',15)]['joint'])
    action=[math.sub(static,point(math,fees['static_total'][15]))]
    path_weights=[weights[0]];paths=[('static',15)];C0=[]
    for m,record in enumerate(row['native_records']):
        scalar=record['scalar_steps'][0]
        event={'raw_weights':(scalar['complement'],scalar['probability_plus']),
               'increments':scalar['increments']}
        gross=[point(math,table[('paid',m,s)]['joint']) for s in (-1,1)]
        children=[math.sub(x,point(math,fees['terminal'][m])) for x in gross]
        u,detail=c0(math,children,event,scalar['coefficients'],trace)
        current=point(math,fees['current'][m]);root=point(math,fees['dynamic_root'])
        q=math.sub(math.sub(u,current),root)
        action.append(q)
        ew=[point(math,x) for x in event['raw_weights']];mass=math.total(ew)
        for j,s in enumerate((-1,1)):
            path_weights.append(math.mul(weights[m+1],math.div(ew[j],mass)))
            paths.append(('paid',m,s))
        C0.append({'mode':m,'C0':detail,'current_outside':current.saved(),
            'dynamic_root_outside':root.saved(),'action':q.saved()})
    J0,jdetail=ce(math,action,weights,eta,trace)
    critic=point(math,fees['critic']);J=math.sub(J0,critic)
    qualities=[];H=[]
    for m in range(4):
        values=[point(math,table[k]['per_modality'][m]) for k in paths]
        h,detail=ce(math,values,path_weights,eta,trace)
        H.append(h);qualities.append({'mode':MODES[m],'CE':detail})
    return {'row_identity':row['row_identity'],'observation_identity':row['observation_identity'],
        'fee_identity':row['fee_identity'],'C0':C0,'action_ce':jdetail,'critic_outside':critic.saved(),
        'J':J.saved(),'H':[x.saved() for x in H],'path_order':[list(k) for k in paths],
        'path_weights':[x.saved() for x in path_weights],
        'path_weight_mass':math.total(path_weights).saved(),'four_gross_CEs':qualities,
        'new_model_codec_native_calls':0,'H_has_no_cash_or_C0_risk_deduction':True}
def context_value(math,column,rows,trace):
    math.bump('endpoint_contexts')
    if column not in ('J','H_T','H_I','H_A','H_V') or len(rows)!=2:raise ValueError('Fixed five N2 contexts')
    saved=[r['J'] if column=='J' else r['H'][MODES.index(column[2:])] for r in rows]
    values=[I(*(int(x,16) for x in pair)) for pair in saved]
    value,detail=ce(math,values,[I(S,S),I(S,S)],math.q(4),trace)
    return {'column':column,'value':value.saved(),'complete_context_CE':detail,
        'context_law':'exact equal weights on the two preregistered ordered observations',
        'profile':'ndu.digital-endpoint.n2.normalized-utility-four-gross.v1'}
def compare_saved(current,trial):
    """Optional saved-interval comparison; never an optimizer/adoption API."""
    keys=('profile','objective_definition_sha256','cohort_identity','target_law_identity',
          'preference_source_sha256','fee_policy_sha256','context_row_order')
    if any(current[k]!=trial[k] for k in keys):raise ValueError('Same fixed task/preferences/fees/context contract')
    if current['candidate_identity']==trial['candidate_identity']:raise ValueError('Distinct retained candidates')
    def pair(doc,name):
        a,b=doc['values'][name];a,b=int(a,16),int(b,16)
        if a>b:raise ValueError('Ordered saved strict interval')
        return a,b
    old=pair(current,'J');new=pair(trial,'J')
    gates={'strict_J':new[0]>old[1]}
    for m in MODES:gates['gross_'+m]=pair(trial,'H_'+m)[0]>=pair(current,'H_'+m)[1]
    return {'sufficient_interval_gates':gates,'accepted':all(gates.values()),
        'nonacceptance':'not_certified_by_these_intervals; no automatic rerun, precision increase or adoption',
        'scope':'five finite endpoint values only; no Armijo, gradient, natural heldout or IEEE equivalence certification'}
