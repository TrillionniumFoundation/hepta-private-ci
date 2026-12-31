"""All-kappa ideal gain bound from two sealed public aggregate audits only."""
import hashlib,json,pathlib,resource,time
from fractions import Fraction as F
B=pathlib.Path('/dev/shm/pft971240-global-20261231');ROOT=pathlib.Path(__file__).resolve().parent
INPUTS={
 'uniform':('uniform_actual_v1/audit/UNIFORM_STORAGE_PUBLIC_RESULTS.json',81543,'9921cd4933d1c6078b28798e2eb15994d4d54f5f84fd6657098ecc00e55ff75f'),
 'kappa':('kappa_actual_v1/audit/KAPPA_DOMINATION_PUBLIC_RESULTS.json',57942,'4232482833d6dce91fc0ba373821d9e0798f4a561cdec231e4bcaf0bcb3fe20d')}
WORK=dict(file_reads=0,file_bytes_read=0,rational_checks=0,rational_operations_attempted=0,
          rational_operations_completed=0,max_canonical_fraction_bits=0)
def checked(q):
    if type(q) is not F:raise TypeError('exact Fraction required')
    bits=max(abs(q.numerator).bit_length(),q.denominator.bit_length())
    WORK['max_canonical_fraction_bits']=max(WORK['max_canonical_fraction_bits'],bits)
    if bits>4096:raise ValueError('4096-bit exact aggregate cap exceeded')
    WORK['rational_checks']+=1
    return q
def parse(r):return checked(F(int(r['numerator_hex'],16),int(r['denominator_hex'],16)))
def arithmetic(op,x,y):
    WORK['rational_operations_attempted']+=1
    q=x*y if op=='mul' else x-y
    checked(q);WORK['rational_operations_completed']+=1
    return q
def record(q,places=36):
    checked(q);scale=10**places;n=q.numerator*scale;d=q.denominator
    low=n//d;high=-((-n)//d)
    def dec(v):
        sign='-' if v<0 else '';v=abs(v)
        return sign+str(v//scale)+'.'+str(v%scale).zfill(places)
    return dict(numerator_hex=hex(q.numerator),denominator_hex=hex(q.denominator),decimal_lower=dec(low),decimal_upper=dec(high))
def load(role):
    name,size,sha=INPUTS[role];data=(B/name).read_bytes()
    WORK['file_reads']+=1;WORK['file_bytes_read']+=len(data)
    if len(data)!=size or hashlib.sha256(data).hexdigest()!=sha:raise ValueError('sealed aggregate identity changed: '+role)
    return json.loads(data)

def require(condition, message):
    if not condition:raise ValueError(message)

def source_identities():
    records={}
    for name,path in {'calculation':pathlib.Path(__file__), 'theory':ROOT/'THEORY_ZH.md',
      'independent_review':B/'convex_joint_peer_v1/AGGREGATE_KAPPA_GAIN_BOUND_V1_ZH.md'}.items():
        data=path.read_bytes()
        records[name]={'filename':path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    return records

def main():
    start=time.perf_counter();cpu=time.process_time()
    before=source_identities();u=load('uniform');k=load('kappa')
    require(u['schema']=='hepta.uniform-storage.public-result.v1','uniform schema')
    require(k['schema']=='hepta.kappa-domination.public-result.v1','kappa schema')
    require(u['status']=='bounded_frozen_storage_family','uniform not completed')
    require(k['status']=='domination_violated','different actual kappa outcome')
    for doc in (u,k):
        require(doc['source_request_bindings_unchanged'] is True,'source identity failed')
        require(doc['audit_calls_attempted']==doc['audit_calls_completed']==1,'audit call count')
        require(doc['file_audit']['completed'] is True and doc['file_audit']['status']=='completed','file audit incomplete')
        require(doc['file_audit']['post_binding_completed'] is True,'post-binding incomplete')
        require(doc['file_audit']['finite_pipeline_candidate_evidence_bound'] is True,'candidate evidence missing')
    ua,ka=u['file_audit'],k['file_audit'];uo,ko=ua['output'],ka['output']
    for key in ('parent_id','artifact_sha256','inherited_provenance_bindings'):
        require(ua[key]==ka[key],'cross-audit mismatch: '+key)
    require(len(ua['artifact_sha256'])==10 and ua['inherited_provenance_bindings']==90,'provenance coverage changed')
    require(ka['exact_cross_gram_and_head_square_recomputed'] is True,'exact geometry not verified')
    require(ua['original_base_selected_norms_not_effective_head'] is True,'parent norm semantics not bound')
    scope=ko['scope']
    require(scope['full_positive_domain_covered'] is True and scope['has_positive_u'] is True,'domain incomplete')
    require(parse(scope['left'])==0 and parse(scope['right'])==1,'wrong domain endpoints')
    require(parse(uo['squared_norms']['w'])==parse(ko['c']),'effective head norm mismatch')
    old=parse(uo['ideal_global_lower']);g=parse(uo['squared_norms']['v'])
    require(old==parse(ka['old_selector_ideal_lower']),'old ideal lower mismatch')
    s=parse(ko['global_minimum_slack']);counts=ko['work'];count=counts['violating_columns']
    require(type(count) is int and count==201,'unexpected violating-column count')
    require(counts['input_columns']==counts['columns_completed']==764,'incomplete columns')
    require(counts['dominated_columns']==563 and count+counts['dominated_columns']==764,'column partition inconsistent')
    require(g>0 and s<0 and old>=0 and ko['gvv_zero_energy_independent'] is False,'invalid positive-direction premise')
    require(ko['all_energy_lines_dominated'] is False and ko['minimal_selector_is_joint_optimal_on_domain'] is False,'old selector flag changed')
    require(ka['old_ideal_lower_transferred_to_all_feasible_kappa'] is False and ka['all_kappa_ideal_lower'] is None,'original invalid transfer flag changed')
    deficit=arithmetic('sub',F(0),s)
    gain=arithmetic('mul',arithmetic('mul',g,F(count)),arithmetic('mul',deficit,deficit))
    lower=max(F(0),arithmetic('sub',old,gain))
    result={
      'schema':'hepta.all-kappa-ideal.aggregate-gain-bound.v1','status':'completed',
      'inputs':{role:{'filename':pathlib.Path(spec[0]).name,'bytes':spec[1],'sha256':spec[2]} for role,spec in INPUTS.items()},
      'parent_id':ua['parent_id'],'artifact_sha256':ua['artifact_sha256'],
      'inherited_provenance_bindings':ua['inherited_provenance_bindings'],
      'dimensions':uo['dimensions'],'squared_norms':uo['squared_norms'],
      'candidate_energy':uo['candidate_energy'],'candidate_u':uo['candidate_u'],
      'scope':scope,'ideal_lower_scope':'all_feasible_kappa',
      'formula':'L_all = max(0, L_h - g * V * max(0,-s)^2)',
      'g':record(g),'s':record(s),'V':count,'dominated_columns':counts['dominated_columns'],
      'total_columns':counts['columns_completed'],'L_h':record(old),
      'maximum_deficit':record(deficit),'gain_upper':record(gain),'L_all':record(lower),
      'original_domination_passed':False,'original_unmodified_lower_transfer_valid':False,
      'additive_corrected_full_positive_domain_lower_valid':True,
      'requires_sealed_same_geometry_audits_and_gain_theorem':True,
      'finite_pipeline_candidate_evidence_inherited':True,
      'new_candidates':0,'NPZ_reads':0,'model_forwards':0,'optimizer_calls':0,'packet_decodes':0,
      'whole_model_optimality_claimed':False,'all_F32_parameter_optimality_claimed':False,
      'source_before':before}
    for role in INPUTS:load(role)
    after=source_identities();require(after==before,'calculation/theory/review source changed')
    result['source_after']=after;result['source_and_input_identities_unchanged']=True
    result['work']=dict(WORK)
    result['source_identity_reads']={'files':6,'bytes':2*sum(x['bytes'] for x in before.values())}
    result['internal_cost']={'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
      'peak_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      'scope':'calculation body including sealed aggregate/source reads; excludes interpreter startup and output serialization',
      'physical_IO_bytes':None}
    destination=ROOT/'ACTUAL_GAIN_BOUND_PUBLIC.json'
    with destination.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({'status':result['status'],'gain_upper':result['gain_upper'],
      'L_all':result['L_all'],'work':result['work'],'internal_cost':result['internal_cost']}))

if __name__=='__main__':main()
