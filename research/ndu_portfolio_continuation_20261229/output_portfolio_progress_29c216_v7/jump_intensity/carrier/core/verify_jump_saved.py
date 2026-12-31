"""Independent marked-fixture, square-witness and covering-tree verifier; no producer import."""
from fractions import Fraction as F
import time


def check(ok, code):
    if not ok:
        raise ValueError(code)


def f(s):
    check(type(s) is str and len(s) <= 5000, 'RATIONAL')
    value=F(s)
    check(str(value)==s and max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=8192,
          'RATIONAL')
    return value


def vector(v):
    check(type(v) is list,'VECTOR')
    return tuple(f(s) for s in v)


def prod(a,b):
    check(len(a)==len(b),'DOT_SHAPE')
    total=F(0)
    for i in range(len(a)):
        total+=a[i]*b[i]
    return total


def keys(row, names):
    check(type(row) is dict and set(row)==set(names.split()),'SCHEMA')



def same(a,b):
    if type(a) is not type(b):return False
    if type(a) is dict:
        return set(a)==set(b) and all(same(a[k],b[k]) for k in a)
    if type(a) is list:
        return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return type(a) in (str,int,bool,type(None)) and a==b


def raw_rational(s):
    check(type(s) is str and len(s)<=80,'INPUT_RATIONAL')
    value=F(s)
    check(str(value)==s and max(abs(value.numerator).bit_length(),
                              value.denominator.bit_length())<=64,'INPUT_RATIONAL')
    return value


def raw_vector(v):
    check(type(v) is list,'INPUT_SEQUENCE')
    return tuple(raw_rational(x) for x in v)


def label(x, code):
    check(type(x) is str and 1 <= len(x) <= 64 and
          all(c.isascii() and (c.isalnum() or c in '_.-') for c in x), code)


def encoded(x):
    if type(x) is F: return str(x)
    if type(x) in (tuple,list): return [encoded(y) for y in x]
    if type(x) is dict: return {k:encoded(v) for k,v in x.items()}
    check(type(x) in (str,int,bool,type(None)), 'ENCODED_TYPE')
    return x


def input_model(s):
    keys(s, 'schema id r R L z0 beta epsilon max_splits registry current marks comparison')
    check(s['schema'] == 'ndu.jump-risk.delta4.v1', 'INPUT_SCHEMA')
    check(type(s['id']) is str and 1 <= len(s['id']) <= 64, 'INPUT_ID')
    check(type(s['max_splits']) is int and 0 <= s['max_splits'] <= 4096, 'SPLIT_CAP')
    check(all(type(s[k]) is list for k in ('r','R','L','z0')) and
          all(type(row) is list for row in s['R']+s['L']), 'INPUT_SEQUENCE')
    r=raw_vector(s['r']);R=tuple(raw_vector(row) for row in s['R'])
    L=tuple(raw_vector(row) for row in s['L']);z0=raw_vector(s['z0'])
    beta,epsilon=raw_rational(s['beta']),raw_rational(s['epsilon'])
    check(len(r)==len(R)==4 and all(len(row)==4 for row in R), 'FOUR_DIMENSIONS')
    check(1<=len(L)==len(z0)<=4 and all(len(row)==4 for row in L), 'RISK_SHAPE')
    check(all(R[i][j]==R[j][i] for i in range(4) for j in range(4)), 'SYMMETRIC_R')
    check(all(abs(x)<=4 for x in r+z0+sum(R,())+sum(L,())), 'COEFFICIENT_CAP')
    check(0<=beta<=4 and 0<epsilon<=1, 'OBJECTIVE_DOMAIN')
    registry=s['registry'];keys(registry,'event_model scope channels patterns')
    check(registry['event_model']=='finite_exclusive_unit_marks' and
          registry['scope']=='explicit_finite_fixture', 'EVENT_MODEL')
    channel=registry['channels'];patterns=registry['patterns']
    check(type(channel) is list and len(channel)<=4, 'CHANNELS')
    for name in channel:label(name,'CHANNELS')
    check(channel==sorted(set(channel)), 'CHANNELS')
    check(type(patterns) is list and len(patterns)<=8, 'EVENT_PATTERNS')
    normalized=[]
    for pat in patterns:
        check(type(pat) is list and 1<=len(pat)<=4 and
              all(type(v) is str and v in channel for v in pat), 'EVENT_PATTERNS')
        check(pat==sorted(set(pat)), 'EVENT_PATTERNS');normalized.append(tuple(pat))
    check(normalized==sorted(set(normalized)), 'EVENT_PATTERNS')
    cur=s['current'];keys(cur,'state_id critic_id value budget')
    label(cur['state_id'],'CURRENT_STATE');label(cur['critic_id'],'CRITIC_ID')
    before=raw_rational(cur['value'])
    check(abs(before)<=4 and type(cur['budget']) is int and 0<=cur['budget']<=1024, 'CURRENT_STATE')
    check(type(s['marks']) is list and len(s['marks'])==len(patterns), 'MARK_COVERAGE')
    ids=[];net=[];lambda0=[];lambda_a=[];at_vertices=[]
    known={cur['state_id']:(before,cur['budget'])}
    for j,item in enumerate(s['marks']):
        keys(item,'id channels lambda0 lambda_a after');label(item['id'],'MARK_ID')
        check(item['id'] not in ids, 'MARK_ID')
        check(type(item['channels']) is list and same(item['channels'],patterns[j]), 'MARK_COVERAGE')
        base=raw_rational(item['lambda0'])
        check(type(item['lambda_a']) is list and len(item['lambda_a'])==4, 'INTENSITY_SHAPE')
        co=raw_vector(item['lambda_a'])
        check(abs(base)<=4 and all(abs(x)<=4 for x in co), 'INTENSITY_COEFFICIENT')
        rates=tuple(base+co[i] for i in range(4))
        check(min(rates)>=0 and max(rates)<=4, 'INTENSITY_DOMAIN')
        after=item['after'];keys(after,'state_id critic_id value fee budget_cost budget_after')
        label(after['state_id'],'RESET_STATE')
        check(type(after['critic_id']) is str and after['critic_id']==cur['critic_id'], 'CRITIC_ID')
        value,fee=raw_rational(after['value']),raw_rational(after['fee'])
        check(abs(value)<=4 and 0<=fee<=4, 'RESET_VALUE_FEE')
        cost,remaining=after['budget_cost'],after['budget_after']
        check(type(cost) is int and type(remaining) is int and
              0<=cost<=cur['budget'] and remaining==cur['budget']-cost, 'RESET_BUDGET')
        state=(value,remaining)
        check(after['state_id'] not in known or known[after['state_id']]==state, 'STATE_IDENTITY')
        known[after['state_id']]=state
        ids.append(item['id']);net.append(value-before-fee)
        lambda0.append(base);lambda_a.append(co);at_vertices.append(rates)
    box=s['comparison'];keys(box,'scope innovation_bound margin')
    check(box['scope']=='registered_innovation_box', 'COMPARISON_SCHEMA')
    bound,margin=raw_rational(box['innovation_bound']),raw_rational(box['margin'])
    check(0<=bound<=4 and 0<margin<=1 and all(abs(v)<=bound for v in net), 'INNOVATION_BOX')
    check(beta*bound<=1-margin, 'COMPARISON_DOMAIN')
    mean0=F(0);variance0=F(0);mean_a=[F(0)]*4;variance_a=[F(0)]*4
    for j,d in enumerate(net):
        mean0+=lambda0[j]*d;variance0+=lambda0[j]*d*d
        for i in range(4):
            mean_a[i]+=lambda_a[j][i]*d
            variance_a[i]+=lambda_a[j][i]*d*d
    check(all(variance0+x>=0 for x in variance_a), 'JUMP_VARIANCE_DOMAIN')
    total=tuple(r[i]+mean_a[i] for i in range(4))
    kR=max([F(0)]+[-R[i][i]+sum(abs(R[i][j]) for j in range(4) if i!=j) for i in range(4)])
    g_vertices=[]
    for k in range(4):
        g_vertices.append(tuple(variance_a[i]+2*sum((L[j][i]*(z0[j]+L[j][k])
                                                   for j in range(len(L))),F(0)) for i in range(4)))
    Dq2=max(sum(t*t for t in v) for v in g_vertices);curvature=kR+beta*Dq2/4
    model={'mark_ids':ids,'net_innovations':net,'lambda0':lambda0,'lambda_a':lambda_a,
           'intensities_at_vertices':at_vertices,'mean0':mean0,'mean_a':mean_a,'r_total':total,
           'variance0':variance0,'variance_a':variance_a,'kappa_R':kR,'gq_at_vertices':g_vertices,
           'Dq2':Dq2,'kappa':curvature,'innovation_bound':bound,'comparison_margin':margin}
    return total,R,L,z0,beta,epsilon,curvature,model


def verify(records, expected_spec, *, deadline_ns):
    check(type(records) is list and 1 <= len(records) <= 32780,'RECORD_COUNT')
    r,R,L,z0,beta,epsilon,curvature,model=input_model(expected_spec)
    standard=tuple(tuple(F(int(i==j)) for i in range(4)) for j in range(4))
    point_table,point_coordinates,cell_table,live={},{},{},{}
    incumbent=None;pending=None;splits=0;final=None
    for count,row in enumerate(records):
        check(type(deadline_ns) is int and time.monotonic_ns()<deadline_ns,'READER_DEADLINE')
        check(type(row) is dict and type(row.get('type')) is str,'RECORD_TYPE')
        kind=row['type']
        check(final is None,'TRAILING_RECORD')
        for name in ('cell','center_point','selected_point','best_point','depth'):
            if name in row:check(type(row[name]) is int and row[name]>=0,'INTEGER_IDENTITY')
        for name in ('parent','branch'):
            if name in row and row[name] is not None:
                check(type(row[name]) is int and row[name]>=0,'INTEGER_IDENTITY')
        for name in ('edge','children','active_cells'):
            if name in row:check(type(row[name]) is list and all(type(x) is int and x>=0 for x in row[name]),'INTEGER_IDENTITY')
        if count==0:
            keys(row,'type spec model scope bits')
            check(kind=='input' and same(row['spec'],expected_spec) and row['scope']=='full jump mean and jump risk over Delta4'
                  and type(row['bits']) is int and row['bits']==96,'ORIGINAL_INPUT')
            check(same(row['model'],encoded(model)), 'INPUT_MODEL')
            continue
        if kind=='point':
            keys(row,'type id a z base base_gradient u root value tau mark_intensities jump_mean jump_variance effective_factors effective_rates')
            check(type(row['id']) is int and row['id']==len(point_table),'POINT_SEQUENCE')
            a=vector(row['a'])
            check(len(a)==4 and min(a)>=0 and sum(a)==1 and a not in point_coordinates,'POINT_FEASIBILITY')
            if row['id']<4:check(a==standard[row['id']],'INITIAL_VERTICES')
            z=tuple(z0[j]+prod(L[j],a) for j in range(len(L)))
            check(vector(row['z'])==z,'POINT_Z')
            rates=tuple(model['lambda0'][j]+sum((model['lambda_a'][j][i]*a[i]
                        for i in range(4)),F(0)) for j in range(len(model['mark_ids'])))
            mean=sum((rates[j]*model['net_innovations'][j] for j in range(len(rates))),F(0))
            variance=sum((rates[j]*model['net_innovations'][j]**2 for j in range(len(rates))),F(0))
            check(vector(row['mark_intensities'])==rates and min(rates,default=F(0))>=0,
                  'POINT_INTENSITY')
            check(f(row['jump_mean'])==mean and f(row['jump_variance'])==variance and variance>=0,
                  'POINT_JUMP')
            check(mean==model['mean0']+prod(model['mean_a'],a) and
                  variance==model['variance0']+prod(model['variance_a'],a), 'POINT_JUMP_FORM')
            rad=F(1)+prod(z,z)+variance;root=row['root']
            keys(root,'bits radicand lower upper')
            check(type(root['bits']) is int and root['bits']==96 and f(root['radicand'])==rad,'ROOT_INPUT')
            lo,hi=f(root['lower']),f(root['upper']);scale=1<<96
            check(1<=lo<=hi and (lo*scale).denominator==(hi*scale).denominator==1,'ROOT_GRID')
            check((lo==hi and lo*lo==rad) or (hi-lo==F(1,scale) and lo*lo<rad<hi*hi), 'CANONICAL_ROOT')
            linear=model['mean0']+prod(r,a);quadratic=sum((a[i]*R[i][j]*a[j] for i in range(4) for j in range(4)),F(0))/2
            base=linear-quadratic;bg=tuple(r[i]-sum((R[i][j]*a[j] for j in range(4)),F(0)) for i in range(4))
            u=tuple(model['variance_a'][i]/2+sum((z[j]*L[j][i] for j in range(len(L))),F(0))
                    for i in range(4))
            value=(base-beta*(hi-1),base-beta*(lo-1));tau=(beta/hi,beta/lo)
            check(f(row['base'])==base and vector(row['base_gradient'])==bg and vector(row['u'])==u,'POINT_POLYNOMIAL')
            check(vector(row['value'])==value and vector(row['tau'])==tau,'POINT_VALUE')
            factors=tuple(tuple(sorted((1-tau[0]*d,1-tau[1]*d))) for d in model['net_innovations'])
            effective=tuple((rates[j]*lo,rates[j]*hi) for j,(lo,hi) in enumerate(factors))
            check(same(row['effective_factors'],encoded(factors)) and
                  same(row['effective_rates'],encoded(effective)) and
                  all(pair[0]>=model['comparison_margin'] for pair in factors), 'POINT_COMPARISON')
            point_table[row['id']]={'a':a,'value':value,'tau':tau,'u':u,'bg':bg}
            point_coordinates[a]=row['id']
            if incumbent is None or value[0]>point_table[incumbent]['value'][0]:incumbent=row['id']
        elif kind=='cell':
            keys(row,'type id parent branch depth vertices center_point kappa upper_terms upper edge diameter_squared')
            check(type(row['id']) is int and row['id']==len(cell_table),'CELL_SEQUENCE')
            vs=tuple(vector(v) for v in row['vertices'])
            check(len(vs)==4 and all(len(v)==4 and min(v)>=0 and sum(v)==1 for v in vs),'CELL_VERTICES')
            if row['id']==0:
                check(pending is None and row['parent'] is None and row['branch'] is None
                      and type(row['depth']) is int and row['depth']==0 and vs==standard,'ROOT_CELL')
            else:
                check(pending is not None,'UNPLANNED_CELL')
                branch=len(pending['seen'])
                check(branch<2 and row['id']==pending['children'][branch] and row['parent']==pending['cell']
                      and type(row['branch']) is int and row['branch']==branch,'CHILD_IDENTITY')
                parent=cell_table[pending['cell']]
                proposed=list(parent['vs']);proposed[parent['edge'][branch]]=pending['midpoint']
                check(vs==tuple(proposed) and type(row['depth']) is int and row['depth']==parent['depth']+1,'CHILD_GEOMETRY')
            center=tuple(sum((v[i] for v in vs),F(0))/4 for i in range(4))
            check(type(row['center_point']) is int and row['center_point'] in point_table,'CENTER_ID')
            p=point_table[row['center_point']]
            check(p['a']==center and f(row['kappa'])==curvature,'CELL_CENTER')
            terms=[]
            for v in vs:
                delta=tuple(v[i]-center[i] for i in range(4));slope=prod(p['u'],delta)
                terms.append(prod(p['bg'],delta)+max(-p['tau'][0]*slope,-p['tau'][1]*slope)
                             +curvature*sum(x*x for x in delta)/2)
            upper=p['value'][1]+max(terms)
            check(vector(row['upper_terms'])==tuple(terms) and f(row['upper'])==upper,'CELL_UPPER')
            edge_values=[(sum((vs[i][k]-vs[j][k])**2 for k in range(4)),i,j) for i in range(4) for j in range(i+1,4)]
            max_length=max(x[0] for x in edge_values)
            edge=next((i,j) for length,i,j in edge_values if length==max_length)
            check(row['edge']==list(edge) and all(type(x) is int for x in row['edge'])
                  and f(row['diameter_squared'])==max_length,'LONGEST_EDGE')
            c={'vs':vs,'upper':upper,'edge':edge,'length':max_length,'depth':row['depth']}
            cell_table[row['id']]=c
            if row['id']==0:live[0]=c
            else:pending['seen'].append(row['id'])
        elif kind=='prune':
            keys(row,'type cell best_point lower upper')
            check(pending is None and type(row['cell']) is int and row['cell'] in live,'PRUNE_IDENTITY')
            lower=point_table[incumbent]['value'][0];upper=live[row['cell']]['upper']
            check(row['best_point']==incumbent and f(row['lower'])==lower and f(row['upper'])==upper
                  and upper<=lower,'PRUNE_BOUND')
            del live[row['cell']]
        elif kind=='split_start':
            keys(row,'type cell edge midpoint children best_point lower global_upper')
            check(pending is None and live and splits<expected_spec['max_splits'],'SPLIT_START')
            selected=min(live,key=lambda n:(-live[n]['upper'],n))
            lower=point_table[incumbent]['value'][0];upper=max([lower]+[c['upper'] for c in live.values()])
            c=live[selected];i,j=c['edge']
            mid=tuple((c['vs'][i][k]+c['vs'][j][k])/2 for k in range(4))
            check(row['cell']==selected and row['edge']==[i,j] and vector(row['midpoint'])==mid,'SPLIT_GEOMETRY')
            check(row['children']==[len(cell_table),len(cell_table)+1] and all(type(x) is int for x in row['children']), 'PLANNED_CHILDREN')
            check(row['best_point']==incumbent and f(row['lower'])==lower and f(row['global_upper'])==upper
                  and upper-lower>epsilon and c['length']>0,'SPLIT_PRIORITY')
            pending={'cell':selected,'children':row['children'],'midpoint':mid,'seen':[]}
        elif kind=='split_finish':
            keys(row,'type cell children')
            check(pending is not None and row['cell']==pending['cell'] and row['children']==pending['children']
                  and pending['seen']==pending['children'],'SPLIT_COMPLETION')
            del live[pending['cell']]
            for child in pending['children']:live[child]=cell_table[child]
            pending=None;splits+=1
        elif kind=='final':
            keys(row,'type id status selected_point allocation value lower upper gap epsilon active_cells counts scope')
            check(pending is None and len(cell_table)>=1 and row['id']==expected_spec['id'],'FINAL_TREE')
            lower=point_table[incumbent]['value'][0];upper=max([lower]+[c['upper'] for c in live.values()])
            check(row['selected_point']==incumbent and vector(row['allocation'])==point_table[incumbent]['a']
                  and vector(row['value'])==point_table[incumbent]['value'],'FINAL_ALLOCATION')
            check(f(row['lower'])==lower and f(row['upper'])==upper and f(row['gap'])==upper-lower
                  and f(row['epsilon'])==epsilon,'FINAL_GAP')
            check(row['active_cells']==sorted(live),'FINAL_COVERAGE')
            expected_counts={'points':len(point_table),'cells':len(cell_table),'splits':splits,
                             'root_constructions':len(point_table),'records_before_final':count}
            check(row['counts']==expected_counts and all(type(x) is int for x in row['counts'].values()),'FINAL_COUNTS')
            if upper-lower<=epsilon:check(row['status']=='COMPLETE_EPSILON','FALSE_HOLD')
            elif splits==expected_spec['max_splits']:
                check(row['status']=='HOLD_SPLIT_CAP','STOP_PRIORITY')
            else:check(row['status']=='HOLD_DEADLINE','FALSE_PRECISION')
            check(row['scope']=='global explicit-fixture jump-risk interval over Delta4; no CTMC or neural-model claim','FINAL_SCOPE')
            final=row
        else:
            raise ValueError('UNKNOWN_RECORD')
    check(final is not None and pending is None,'MISSING_FINAL')
    return {'passed':True,'id':expected_spec['id'],'status':final['status'],'allocation':final['allocation'],
            'lower':final['lower'],'upper':final['upper'],'gap':final['gap'],
            'checked_records':len(records),'checked_cells':len(cell_table),'checked_points':len(point_table),
            'new_square_roots':0,'producer_imports':0,'physical_model_calls':0,
            'producer_deadline_trigger_independently_observed':False,
            'stop_reason_scope':('producer_declared_deadline_external_evidence_required'
                if final['status']=='HOLD_DEADLINE' else 'exact_saved_precision_or_split_condition')}


def verify_diagnostics(records, expected, case_specs, *, deadline_ns):
    """Independently consume finite diagnostics: endpoint squares, never root construction."""
    check(type(records) is list and type(expected) is list and 1<=len(expected)<=16 and
          len(records)==len(expected) and type(case_specs) is list, 'DIAGNOSTIC_COUNT')
    ids=[];checked_roots=0
    for row,spec in zip(records,expected):
        check(type(deadline_ns) is int and time.monotonic_ns()<deadline_ns, 'DIAGNOSTIC_DEADLINE')
        keys(row,'type id input case_spec evidence root_constructions')
        check(type(spec) is dict and type(spec.get('kind')) is str, 'DIAGNOSTIC_INPUT')
        label(spec.get('id'),'DIAGNOSTIC_ID')
        check(row['type']=='diagnostic' and row['id']==spec['id'] and
              row['id'] not in ids and same(row['input'],spec), 'DIAGNOSTIC_ID')
        ids.append(row['id']);kind=spec['kind'];case=None;number=0
        if kind=='effective_factor':
            keys(spec,'id kind beta u intensity z expected_sign')
            beta,u,rate=raw_rational(spec['beta']),raw_rational(spec['u']),raw_rational(spec['intensity'])
            z=raw_vector(spec['z'])
            check(1<=len(z)<=4 and all(abs(x)<=4 for x in z) and
                  0<=beta<=4 and abs(u)<=4 and 0<=rate<=4, 'DIAGNOSTIC_DOMAIN')
            rad=F(1)+sum(t*t for t in z)+rate*u*u
            ev=row['evidence'];keys(ev,'root factor_interval effective_rate_interval sign comparison_scope')
            root=ev['root'];keys(root,'bits radicand lower upper')
            check(type(root['bits']) is int and root['bits']==96 and f(root['radicand'])==rad,
                  'DIAGNOSTIC_ROOT')
            lo,hi=f(root['lower']),f(root['upper']);scale=1<<96
            check(1<=lo<=hi and (lo*scale).denominator==(hi*scale).denominator==1 and
                  ((lo==hi and lo*lo==rad) or (hi-lo==F(1,scale) and lo*lo<rad<hi*hi)),
                  'DIAGNOSTIC_ROOT')
            factors=tuple(sorted((1-beta*u/lo,1-beta*u/hi)))
            lower,upper=factors
            sign='POSITIVE' if lower>0 else 'NEGATIVE' if upper<0 else 'ZERO' if lower==upper==0 else 'UNRESOLVED'
            check(type(spec['expected_sign']) is str and spec['expected_sign']==sign, 'DIAGNOSTIC_CLASS')
            evidence={'root':{'bits':96,'radicand':rad,'lower':lo,'upper':hi},
                      'factor_interval':factors,'effective_rate_interval':(rate*lower,rate*upper),
                      'sign':sign,'comparison_scope':'point diagnostic only; no global comparison admission'}
            number=1;checked_roots+=1
        elif kind=='cojump_counterexample':
            keys(spec,'id kind x increment intensity')
            x,k,rate=raw_rational(spec['x']),raw_rational(spec['increment']),raw_rational(spec['intensity'])
            check(abs(x)<=4 and 0<k<=4 and 0<rate<=4, 'DIAGNOSTIC_DOMAIN')
            before=x*x;single=x*x+2*x*k+k*k;joint=x*x+4*x*k+4*k*k
            actual=rate*(4*x*k+4*k*k);marginal=rate*(4*x*k+2*k*k)
            evidence={'value_before':before,'one_channel_value':single,'joint_event_value':joint,
                      'joint_generator':actual,'marginal_sum_generator':marginal,
                      'generator_error':actual-marginal,'required_error':2*rate*k*k,
                      'joint_net_variance':rate*(4*x*k+4*k*k)**2,
                      'naive_channel_net_variance':2*rate*(2*x*k+k*k)**2,
                      'classification':'MARGINAL_ONLY_MODEL_REJECTED'}
        elif kind in ('support_birth','edge_curvature'):
            keys(spec,('id kind case_id mark_id from to' if kind=='support_birth' else
                       'id kind case_id at direction root expected_sign'))
            matches=[c for c in case_specs if type(c) is dict and c.get('id')==spec['case_id']]
            check(len(matches)==1,'DIAGNOSTIC_CASE');case=matches[0]
            r,R,L,z0,beta,epsilon,curvature,model=input_model(case)
            if kind=='support_birth':
                a,b=raw_vector(spec['from']),raw_vector(spec['to'])
                check(all(len(x)==4 and min(x)>=0 and sum(x)==1 for x in (a,b)), 'DIAGNOSTIC_SIMPLEX')
                check(type(spec['mark_id']) is str and spec['mark_id'] in model['mark_ids'], 'DIAGNOSTIC_MARK')
                j=model['mark_ids'].index(spec['mark_id']);d=model['net_innovations'][j]
                rate_a=model['lambda0'][j]+prod(model['lambda_a'][j],a)
                rate_b=model['lambda0'][j]+prod(model['lambda_a'][j],b)
                check(rate_a==0 and rate_b>0,'DIAGNOSTIC_BIRTH')
                change=prod(model['lambda_a'][j],tuple(b[i]-a[i] for i in range(4)))
                check(rate_b-rate_a==change,'DIAGNOSTIC_BIRTH')
                evidence={'mark_id':spec['mark_id'],'net_innovation':d,'rate_from':rate_a,'rate_to':rate_b,
                          'rate_direction':change,'jump_mean_direction':change*d,
                          'jump_variance_direction':change*d*d,
                          'scope':'exact affine intensity derivative on this directed segment'}
            else:
                a,d=raw_vector(spec['at']),raw_vector(spec['direction'])
                check(len(a)==len(d)==4 and min(a)>=0 and sum(a)==1 and sum(d)==0 and
                      min(a[i]+d[i] for i in range(4))>=0,'DIAGNOSTIC_SIMPLEX')
                z=tuple(z0[j]+prod(L[j],a) for j in range(len(L)))
                rad=F(1)+prod(z,z)+model['variance0']+prod(model['variance_a'],a)
                root=raw_rational(spec['root'])
                check(root>=1 and root*root==rad and (root*(1<<96)).denominator==1,'DIAGNOSTIC_ROOT')
                drd=sum((d[i]*R[i][k]*d[k] for i in range(4) for k in range(4)),F(0))
                Ld=tuple(prod(row,d) for row in L);ld2=prod(Ld,Ld)
                gd=2*prod(z,Ld)+prod(model['variance_a'],d)
                second=-drd-beta*ld2/root+beta*gd*gd/(4*root**3)
                sign='POSITIVE' if second>0 else 'NEGATIVE' if second<0 else 'ZERO'
                check(type(spec['expected_sign']) is str and spec['expected_sign']==sign,'DIAGNOSTIC_CLASS')
                evidence={'radicand':rad,'exact_root':root,'direction_R_direction':drd,
                          'L_direction_squared':ld2,'gq_dot_direction':gd,
                          'second_directional_derivative':second,'sign':sign,
                          'scope':'fixed critic, control-independent beta, one-sided feasible edge'}
        else:
            raise ValueError('DIAGNOSTIC_KIND')
        check(same(row['case_spec'],case),'DIAGNOSTIC_CASE')
        check(type(row['root_constructions']) is int and row['root_constructions']==number,
              'DIAGNOSTIC_COUNTS')
        check(same(row['evidence'],encoded(evidence)), 'DIAGNOSTIC_WITNESS')
    return {'passed':True,'ids':ids,'checked_records':len(records),'checked_saved_roots':checked_roots,
            'new_square_roots':0,'producer_imports':0,'physical_model_calls':0,
            'scope':'exact saved finite diagnostics, not stochastic model verification'}
