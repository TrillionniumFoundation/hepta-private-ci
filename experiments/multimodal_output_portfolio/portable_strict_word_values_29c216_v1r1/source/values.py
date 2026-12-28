"""Exact-real finite-graph value definition enclosed by fixed dyadic arithmetic.

Policy owners, state features and terminal words are read from the original
returns. This module does not generate/refine/quantize/train or differentiate.
"""
from dyadic import I, S
from words import canonical_json

def coefficients(math, definition):
    return {name:math.word(word) for name,word in definition['coefficients'].items()}

def terminal_table(math,row,trace,c):
    math.bump('terminal_tables')
    entries=[]
    for terminal in row['terminals']:
        value=math.word(terminal['hard_net_word'])
        exponent=math.neg(math.mul(c['eta'],value))
        exponential=math.exp(exponent,trace)
        entries.append({'tag':terminal['tag'],'hard_net_word':terminal['hard_net_word'],
                        'net_fraction':terminal['net_fraction'],
                        'fee_fraction':terminal['fee_fraction'],
                        'word_minus_fraction':terminal['word_minus_fraction'],
                        'input_interval':value.saved(),'exponent':exponent.saved(),
                        'exp':exponential.saved()})
    return {'row_id':row['row_id'],'entries':entries,
            'purpose':'same 21 fixed hard-net constants reused by both policy owners'}

def read_interval(saved):
    if type(saved) is not list or len(saved)!=2:
        raise ValueError('Explicit two-endpoint interval required')
    return I(*(int(x,16) for x in saved))

def normalized_ce(math,values,weights,trace,eta):
    if len(values)!=len(weights) or not values:
        raise ValueError('Nonempty matching values and unnormalized positive weights')
    terms=[]
    exps=[]
    for value,weight in zip(values,weights):
        exp=math.exp(math.neg(math.mul(eta,value)),trace)
        exps.append(exp)
        terms.append(math.mul(weight,exp))
    numerator=math.total(terms)
    denominator=math.total(weights)
    lnum=math.log(numerator,trace)
    lden=math.log(denominator,trace)
    ce=math.neg(math.div(math.sub(lnum,lden),eta))
    return ce,{'values':[x.saved() for x in values],
               'weights':[x.saved() for x in weights],
               'value_exponentials':[x.saved() for x in exps],
               'numerator':numerator.saved(),'denominator':denominator.saved(),
               'log_numerator':lnum.saved(),'log_denominator':lden.saved(),'ce':ce.saved()}

def evaluate_row(math,row,owner,table,trace,c):
    math.bump('rows')
    theta=[math.word(w) for w in owner['words'].words]
    if len(theta)!=115 or table['row_id']!=row['row_id']:
        raise ValueError('Complete fixed owner and matching terminal table required')
    decisions={}
    node_returns=[]
    def visit(path):
        math.bump('nodes')
        node=row['nodes'][path]
        gross=math.word(node['gross_word'])
        if not node['remaining']:
            node_returns.append({'path':path,'kind':'fixed-hard-leaf','value':gross.saved(),
                                 'original_word':node['gross_word']})
            return gross
        math.bump('decisions')
        actions=[gross]
        inverse_returns=[]
        for mode in range(4):
            child=visit(path+str(mode))
            child=math.meet(child,0,1,'proved reachable H2 node range',trace)
            inv=math.inverse(child,c['a'],c['kappa'],trace)
            action=math.sub(inv,c['price'])
            inverse_returns.append({'child':child.saved(),'inverse':inv.saved(),
                                    'post_inverse_price':c['price'].saved(),'action':action.saved()})
            actions.append(action)
        f=[math.word(w) for w in node['feature'].words]
        if len(f)!=22:
            raise ValueError('Fixed complete feature vector')
        affine=[];sigmoid=[];logits=[];ew=[]
        for a in range(5):
            dot=math.add(theta[110+a],math.total(math.mul(theta[22*a+j],f[j]) for j in range(22)))
            eg=math.exp(math.neg(dot),trace)
            sig=math.div(I(S,S),math.add(I(S,S),eg))
            head=math.add(c['low'],math.mul(c['span'],sig))
            logit=math.mul(c['eta'],head)
            affine.append(dot);sigmoid.append(sig);logits.append(logit)
            ew.append(math.exp(logit,trace))
        total=math.total(ew)
        prior=[math.div(w,total) for w in ew]
        ce,ce_return=normalized_ce(math,actions,ew,trace,c['eta'])
        raw_value=math.sub(ce,c['price'])
        value=math.meet(raw_value,0,1,'proved reachable H2 post-critic range',trace)
        decisions[path]=prior
        node_returns.append({'path':path,'kind':'exact-reference-decision',
                             'feature':node['feature'],'affine':[x.saved() for x in affine],
                             'sigmoid':[x.saved() for x in sigmoid],
                             'logits':[x.saved() for x in logits],
                             'prior':[x.saved() for x in prior],
                             'continuations':inverse_returns,'ce_return':ce_return,
                             'post_critic_price':c['price'].saved(),
                             'pre_domain_value':raw_value.saved(),'value':value.saved()})
        return value
    root=visit('')
    warmup=math.scale(c['price'],row['warmup_n'])
    j=math.sub(root,warmup)
    path_returns=[];weighted=[];mass=[]
    for terminal,entry in zip(row['terminals'],table['entries']):
        if terminal['tag']!=entry['tag']:
            raise ValueError('Fixed terminal table order')
        tag=terminal['tag'];path=terminal['path'];prob=I(S,S);prefix=''
        for ch in path:
            prob=math.mul(prob,decisions[prefix][int(ch)+1]);prefix+=ch
        if tag.endswith('S'):
            prob=math.mul(prob,decisions[prefix][0])
        exp=read_interval(entry['exp'])
        weighted.append(math.mul(prob,exp));mass.append(prob)
        path_returns.append({'tag':tag,'probability':prob.saved(),
                             'hard_net_word':terminal['hard_net_word'],
                             'original_exact_net':terminal['net_fraction'],
                             'exp_reference':exp.saved(),'weighted_term':weighted[-1].saved()})
    numerator=math.total(weighted);denominator=math.total(mass)
    lnum=math.log(numerator,trace);lden=math.log(denominator,trace)
    h=math.neg(math.div(math.sub(lnum,lden),c['eta']))
    return {'row_id':row['row_id'],'owner_record_id':owner['record_id'],
            'node_returns':node_returns,'termination_paths':path_returns,
            'J_root_before_warmup':root.saved(),'warmup_word_fee':warmup.saved(),
            'J':j.saved(),'H':h.saved(),'H_numerator':numerator.saved(),
            'H_probability_mass':denominator.saved(),'H_log_numerator':lnum.saved(),
            'H_log_denominator':lden.saved(),
            'exact_path_mass_is_one_but_both_interval_branches_are_retained':True,
            'H_has_no_additional_fee_deduction':True}

def context(math,kind,phase,row_values,machine_word,trace,c):
    math.bump('contexts')
    if kind not in ('J','H') or len(row_values)!=48:
        raise ValueError('Fixed full context')
    values=[read_interval(x) for x in row_values]
    value,returned=normalized_ce(math,values,[I(S,S)]*48,trace,c['eta'])
    point=math.word(machine_word)
    discrepancy=math.sub(value,point)
    return {'kind':kind,'phase':phase,'row_values':row_values,'context':value.saved(),
            'complete_CE_return':returned,'original_machine_word':machine_word,
            'reference_minus_original_machine_point':discrepancy.saved(),
            'discrepancy_scope':'this finite word-real reference versus one retained F64 result; not a universal IEEE graph or gradient error bound'}

def compare(math,contexts):
    initial=contexts['initial'];after=contexts['after_fixed_step_16']
    ji=read_interval(initial['J']['context']);ja=read_interval(after['J']['context'])
    hi=read_interval(initial['H']['context']);ha=read_interval(after['H']['context'])
    def status(lower,upper,strict):
        if lower.lo>upper.hi or (not strict and lower.lo>=upper.hi):
            return 'certified'
        if lower.hi<upper.lo or (strict and lower.hi<=upper.lo):
            return 'certified_not_satisfied'
        return 'inconclusive'
    return {'J_initial':ji.saved(),'J_after':ja.saved(),'H_initial':hi.saved(),'H_after':ha.saved(),
            'J_delta':math.sub(ja,ji).saved(),'H_delta':math.sub(ha,hi).saved(),
            'strict_J_improvement':status(ja,ji,True),'initial_H_floor':status(ha,hi,False),
            'acceptance_rule':'J_after.lo > J_initial.hi AND H_after.lo >= H_initial.hi',
            'both_sufficient_value_gates':ja.lo>ji.hi and ha.lo>=hi.hi,
            'automatic_adoption':False,'no_gradient_or_Armijo_certification':True,
            'negative_and_inconclusive_results_are_complete_results':True}
