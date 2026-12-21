"""Independent IEEE integer decoder and exact bound review; no author import."""
from pathlib import Path
from fractions import Fraction
import hashlib,json,math,os,resource,sys,time,traceback
ROOT=Path(__file__).resolve().parent
COUNTS={k:0 for k in ('F32_words_decoded','BA_products','coefficient_squares','sqrt_envelopes',
                      'per_layer_support_expressions','global_support_expressions','support_expression_products')}

def need(ok,label):
    if not ok:raise ValueError(label)

def digest(raw):return hashlib.sha256(raw).hexdigest()

def checked(item):
    raw=Path(item['path']).read_bytes()
    need(len(raw)==item['bytes'] and digest(raw)==item['sha256'],'frozen '+item['path'])
    return raw

def save(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def words(raw):
    need(len(raw)%4==0,'F32 words');values=[]
    for i in range(0,len(raw),4):
        u=int.from_bytes(raw[i:i+4],'little');e=(u>>23)&255;f=u&((1<<23)-1)
        need(e!=255,'finite F32')
        m=f if e==0 else (1<<23)+f;power=-149 if e==0 else e-150
        if u>>31:m=-m
        values.append(Fraction(m*(1<<max(power,0)),1<<max(-power,0)))
        COUNTS['F32_words_decoded']+=1
    return values

def upper_root(value):
    need(value>=0,'nonnegative square')
    n=value.numerator*(1<<120);q=(n+value.denominator-1)//value.denominator
    i=math.isqrt(q)
    if i*i<q:i+=1
    out=Fraction(i,1<<60)
    need(out*out>=value and (i==0 or Fraction(i-1,1<<60)**2<value),'least upward grid root')
    COUNTS['sqrt_envelopes']+=1
    return out

def expression(r1,r3,V,K,D):
    COUNTS['support_expression_products']+=4
    return r3*D+Fraction(5,4)*r1*K*(V+r3)

def run(p,out):
    raw={name:checked(item) for name,item in p['inputs'].items()}
    author_protocol=json.loads(raw['author_protocol']);actual=json.loads(raw['author_result'])
    requested=json.loads(raw['author_request']);claim=json.loads(raw['author_claim'])
    previous=json.loads(raw['previous_result']);before=json.loads(raw['reviewed_protocol'])
    need({k for k in set(before)|set(author_protocol) if before.get(k)!=author_protocol.get(k)}=={'review_complete'}
         and author_protocol['review_complete'] is True,'only admitted final flip')
    expected_sha=p['inputs']['author_protocol']['sha256']
    need(actual['protocol_sha256']==claim['protocol_sha256']==requested['protocol_sha256']==expected_sha,'complete key chain')
    need(author_protocol['source_sha256']==digest(raw['author_source'])
         and author_protocol['method']['sha256']==digest(raw['author_method']),'actual source and method')
    need(actual['key']==claim['key']==author_protocol['key']==requested['execution_key'],'same author key')
    need(len(actual['arms'])==2,'only two frozen arms')
    tool=json.loads(raw['author_tools'])['actual'];printed=json.loads(tool['output'])
    need(tool['exit_code']==0 and all(actual[k]==v for k,v in printed.items()),'original exec terminal matches result')
    need(actual['completed'] is True and actual['exit_code']==0 and actual['all_pins_unchanged'] is True,'complete actual result')
    need(actual['computed_margin_upper_uses_nominal_epsilon_0_and_tau_0'] is True
         and actual['epsilon_tau_zero_not_verified'] is True
         and actual['anchor_to_ideal_error_upper_bound'] is None
         and actual['candidate_native_margin_error_upper_bound'] is None,'conditional scope retained')
    a,b,base=words(raw['A3']),words(raw['B3']),words(raw['base3'])
    need(len(a)==len(base)==768 and len(b)==1,'parent dimensions')
    v=[];squares=[]
    for index in range(768):
        value=base[index]+b[0]*a[index];COUNTS['BA_products']+=1
        v.append(value);squares.append(value*value);COUNTS['coefficient_squares']+=1
    first4=sum(squares[:4],Fraction(0))
    need(str(first4)==actual['original_first4_norm2_exact']==previous['actual_parent_factor_diagnostics']['ideal_v_first4_norm2_exact'],'same original first4 norm')
    top=sorted(range(768),key=lambda i:(-abs(v[i]),i))[:4]
    need(top==[454,467,298,456],'checkpoint-only independent top4')
    budget=previous['nominal_budget']
    r1=upper_root(Fraction(budget['r1_squared_exact']));r3=upper_root(Fraction(budget['r3_squared_exact']))
    global2=Fraction(budget['global_squared_exact']);corners=[]
    for k in range(256):
        left=Fraction(k,256)*r3;right=Fraction(k+1,256)*r3
        need(left*left<=global2,'full interval coverage')
        corners.append((min(r1,upper_root(global2-left*left)),right))
    rows=previous['rows_detail'];need([row['index'] for row in rows]==list(range(32)),'all32 old rows')
    envelopes=[(upper_root(Fraction(row['D_squared_exact'])),upper_root(Fraction(row['K_squared_exact']))) for row in rows]
    reviewed=[]
    for arm_index,indices in enumerate((top,list(range(768)))):
        saved=actual['arms'][arm_index]
        need(len(saved['rows'])==32,'exact32 stored rows')
        need(saved['row_indices']==indices,'fixed support identity')
        square=sum((squares[i] for i in indices),Fraction(0));V=upper_root(square)
        need(saved['readout_support_norm2_exact']==str(square)
             and saved['readout_support_norm_upper_exact']==str(V)
             and saved['squared_coupling_ratio_vs_original_first4_exact']==str(square/first4),'exact support norm and ratio')
        excluded_global=[];excluded_layer=[];inconclusive=[]
        for row,(D,K),stored in zip(rows,envelopes,saved['rows']):
            margin=Fraction(row['saved_anchor_exact_margin'])
            per_layer=margin+expression(r1,r3,V,K,D);COUNTS['per_layer_support_expressions']+=1
            upper=margin+max(expression(a,b,V,K,D) for a,b in corners)
            COUNTS['global_support_expressions']+=256
            need(upper<=per_layer,'global envelope cannot exceed per-layer envelope')
            wrong=row['target']!=row['raw_prediction']
            need(stored['index']==row['index'] and stored['original_wrong']==wrong
                 and stored['per_layer_margin_upper_exact']==str(per_layer)
                 and stored['global_margin_upper_exact']==str(upper)
                 and stored['global_margin_upper_decimal']==float(upper),'independent exact row expression')
            ge=wrong and upper<0;le=wrong and per_layer<0
            need(stored['global_conditional_exclusion']==ge and stored['per_layer_conditional_exclusion']==le,'exclusion bits')
            if ge:excluded_global.append(row['index'])
            if le:excluded_layer.append(row['index'])
            if wrong and not ge:inconclusive.append(row['index'])
        need(saved['global_excluded_wrong_rows']==len(excluded_global)
             and saved['per_layer_excluded_wrong_rows']==len(excluded_layer)
             and saved['global_inconclusive_wrong_indices']==inconclusive,'aggregate exact counts')
        record={'arm':saved['name'],'global_excluded_indices':excluded_global,
                'per_layer_excluded_indices':excluded_layer,'global_inconclusive_indices':inconclusive,
                'support_indices':indices if arm_index==0 else 'all768',
                'readout_norm2_exact':str(square),'readout_norm_upper_exact':str(V)}
        save(out/('arm%02d.json'%arm_index),record);reviewed.append(record)
    need(COUNTS==actual['counts']==p['expected_reviewer_counts'],'exact bounded independent review cost categories')
    for item in p['inputs'].values():checked(item)
    return {'arms':reviewed,'input_pins_verified':len(p['inputs']),'author_actual_CPU_seconds':actual['own_CPU_seconds'],
            'universal_four_row_exclusions_under_same_conditions':reviewed[0]['global_excluded_indices'],
            'all_effective_matrix_exclusions_under_same_conditions':reviewed[1]['global_excluded_indices'],
            'generalization_proof':'For every |R|<=4, sum_R(v_j^2)<=sum_top4(v_j^2). The upward root and each nonnegative-coefficient support expression are monotone in V; taking the maximum over fixed corners preserves that order. Thus every top4 negative upper bound also excludes every four-row support. For any support R subset of768, V_R<=||v|| gives the all768 outer bound, which already relaxes rank.',
            'conditions':'Only fixed captured x/h/anchors and nominal real effective scorer.1/scorer.3 weight perturbations within the same per-layer/global balls; epsilon=tau=0 is unverified, ACT reference source-derived. Bias/upstream/state changes, larger budgets, rounded-merged native admission and arbitrary factor-rounding effects are outside this conclusion.',
            'native_profile_or_low_rank_candidate_feasibility_admitted':False}

def main():
    need(len(sys.argv)==2 and sys.flags.isolated==sys.flags.no_site==1,'isolated review SHA')
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();need(digest(raw)==sys.argv[1],'frozen review')
    p=json.loads(raw);checked(p['source'])
    out=ROOT/'execution_v1';out.mkdir(mode=0o700)
    save(out/'CLAIM.json',{'execution_key':p['execution_key'],'protocol_sha256':digest(raw)})
    resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    cpu,wall=time.process_time(),time.monotonic();failure=None;details={}
    try:details=run(p,out)
    except BaseException as error:failure={'error':repr(error),'traceback':traceback.format_exc()}
    result={'review_status':'PASS' if failure is None else 'FAILED_PRESERVED','failure':failure,**details,
            'counts':COUNTS,'source_sha256':p['source']['sha256'],'protocol_sha256':digest(raw),
            'author_key_replayed':False,'author_code_imported':False,'model_solver_training_native_candidates':0,
            'own_CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
    save(out/'RESULT.json',result)
    print(json.dumps({'review_status':result['review_status'],'failure':failure,'counts':COUNTS,
                     'own_CPU_seconds':result['own_CPU_seconds'],'result_sha256':digest((out/'RESULT.json').read_bytes())}))
    return 0 if failure is None else 1

if __name__=='__main__':raise SystemExit(main())
