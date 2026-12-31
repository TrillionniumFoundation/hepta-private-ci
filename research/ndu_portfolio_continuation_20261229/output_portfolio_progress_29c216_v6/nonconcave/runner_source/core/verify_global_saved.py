"""Independent saved inequalities and covering-tree verifier; no optimization or isqrt."""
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


def verify(records, expected_spec, *, deadline_ns):
    check(type(records) is list and 1 <= len(records) <= 32780,'RECORD_COUNT')
    keys(expected_spec,'id r R L z0 beta epsilon max_splits')
    check(type(expected_spec['max_splits']) is int and 0<=expected_spec['max_splits']<=4096,'SPLIT_CAP')
    check(type(expected_spec['id']) is str and 1<=len(expected_spec['id'])<=64,'INPUT_ID')
    check(all(type(expected_spec[k]) is list for k in ('r','R','L','z0')) and
          all(type(row) is list for row in expected_spec['R']+expected_spec['L']),'INPUT_SEQUENCE')
    r=raw_vector(expected_spec['r']);R=tuple(raw_vector(x) for x in expected_spec['R'])
    L=tuple(raw_vector(x) for x in expected_spec['L']);z0=raw_vector(expected_spec['z0'])
    beta,epsilon=raw_rational(expected_spec['beta']),raw_rational(expected_spec['epsilon'])
    check(len(r)==len(R)==4 and all(len(x)==4 for x in R),'FOUR_DIMENSIONS')
    check(1<=len(z0)==len(L)<=4 and all(len(x)==4 for x in L),'RISK_SHAPE')
    check(all(R[i][j]==R[j][i] for i in range(4) for j in range(4)),'SYMMETRIC_R')
    check(0<=beta<=4 and 0<epsilon<=1,'DOMAIN')
    check(all(abs(x)<=4 for x in r+z0+sum(R,())+sum(L,())),'COEFFICIENT_CAP')
    curvature=max([F(0)]+[-R[i][i]+sum(abs(R[i][j]) for j in range(4) if i!=j) for i in range(4)])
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
            keys(row,'type spec scope bits')
            check(kind=='input' and same(row['spec'],expected_spec) and row['scope']=='original F over Delta4'
                  and type(row['bits']) is int and row['bits']==96,'ORIGINAL_INPUT')
            continue
        if kind=='point':
            keys(row,'type id a z base base_gradient u root value tau')
            check(type(row['id']) is int and row['id']==len(point_table),'POINT_SEQUENCE')
            a=vector(row['a'])
            check(len(a)==4 and min(a)>=0 and sum(a)==1 and a not in point_coordinates,'POINT_FEASIBILITY')
            if row['id']<4:check(a==standard[row['id']],'INITIAL_VERTICES')
            z=tuple(z0[j]+prod(L[j],a) for j in range(len(L)))
            check(vector(row['z'])==z,'POINT_Z')
            rad=F(1)+prod(z,z);root=row['root']
            keys(root,'bits radicand lower upper')
            check(type(root['bits']) is int and root['bits']==96 and f(root['radicand'])==rad,'ROOT_INPUT')
            lo,hi=f(root['lower']),f(root['upper']);scale=1<<96
            check(1<=lo<=hi and (lo*scale).denominator==(hi*scale).denominator==1,'ROOT_GRID')
            check((lo==hi and lo*lo==rad) or (hi-lo==F(1,scale) and lo*lo<rad<hi*hi), 'CANONICAL_ROOT')
            linear=prod(r,a);quadratic=sum((a[i]*R[i][j]*a[j] for i in range(4) for j in range(4)),F(0))/2
            base=linear-quadratic;bg=tuple(r[i]-sum((R[i][j]*a[j] for j in range(4)),F(0)) for i in range(4))
            u=tuple(sum((z[j]*L[j][i] for j in range(len(L))),F(0)) for i in range(4))
            value=(base-beta*(hi-1),base-beta*(lo-1));tau=(beta/hi,beta/lo)
            check(f(row['base'])==base and vector(row['base_gradient'])==bg and vector(row['u'])==u,'POINT_POLYNOMIAL')
            check(vector(row['value'])==value and vector(row['tau'])==tau,'POINT_VALUE')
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
            check(row['scope']=='global original-objective interval over Delta4; no neural-model claim','FINAL_SCOPE')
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
