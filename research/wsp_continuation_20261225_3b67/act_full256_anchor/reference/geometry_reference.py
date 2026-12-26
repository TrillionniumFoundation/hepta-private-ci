"""Exact ACT geometry from frozen arrays; no model, decoder, optimizer or candidate execution."""
from pathlib import Path, PurePosixPath
from fractions import Fraction as F
import argparse, ast, hashlib, io, json, math, os, resource, signal, stat
import struct, sys, time, traceback, zipfile

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def read(path,expected,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        a=os.fstat(stream.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size<=cap,'bounded source')
        raw=stream.read(cap+1);z=os.fstat(stream.fileno())
    need(all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable source')
    need(pin(raw)==expected,'source identity:'+str(path))
    return raw

def serialize(value):
    if type(value) is F:return dict(numerator=str(value.numerator),denominator=str(value.denominator))
    if isinstance(value,dict):return {k:serialize(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [serialize(v) for v in value]
    return value

def save(root,name,value):
    raw=(json.dumps(serialize(value),indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=16*2**20,'bounded exact output')
    with (root/name).open('xb') as stream:stream.write(raw)
    return pin(raw)

def dot(left,right):return sum((x*y for x,y in zip(left,right)),F())

def primitive(vector):
    denominator=math.lcm(*(x.denominator for x in vector))
    values=[int(x*denominator) for x in vector];common=math.gcd(*values)
    if not common:return values,F(1)
    return [x//common for x in values],F(common,denominator)

def exact_rank(vectors):
    rows=[primitive(v)[0] for v in vectors];origin=list(range(len(rows)))
    width=len(rows[0]) if rows else 64;rank=0;previous=1;pivots=[]
    for column in range(width):
        pivot=next((i for i in range(rank,len(rows)) if rows[i][column]),None)
        if pivot is None:continue
        rows[rank],rows[pivot]=rows[pivot],rows[rank]
        origin[rank],origin[pivot]=origin[pivot],origin[rank]
        value=rows[rank][column]
        pivots.append(dict(row=origin[rank],column=column,pivot=str(value)))
        for i in range(rank+1,len(rows)):
            multiplier=rows[i][column]
            for j in range(column+1,width):
                numerator=value*rows[i][j]-multiplier*rows[rank][j]
                need(numerator%previous==0,'exact Bareiss rank division')
                rows[i][j]=numerator//previous
            rows[i][column]=0
        previous=value;rank+=1
        if rank==len(rows):break
    need(all(not any(row) for row in rows[rank:]),'remaining rank rows zero')
    return dict(rank=rank,pivots=pivots,independent_rows=[x['row'] for x in pivots])

def projections(basis,vectors):
    r=len(basis);items=[primitive(v) for v in vectors];n=len(vectors)
    if not r:
        return [dict(coefficients=[],norm_squared=dot(v,v),row_norm_squared=F(),null_norm_squared=dot(v,v)) for v in vectors],dict(gram=[],determinant=1)
    gram=[[sum(x*y for x,y in zip(a,b)) for b in basis] for a in basis]
    rhs=[[sum(x*y for x,y in zip(row,item[0])) for item in items] for row in basis]
    matrix=[gram[i][:]+rhs[i][:] for i in range(r)];previous=1
    for k in range(r-1):
        pivot=matrix[k][k];need(pivot>0,'positive Gram principal minor')
        for i in range(k+1,r):
            factor=matrix[i][k]
            for j in range(k+1,r+n):
                numerator=pivot*matrix[i][j]-factor*matrix[k][j]
                need(numerator%previous==0,'exact Gram Bareiss division')
                matrix[i][j]=numerator//previous
            matrix[i][k]=0
        previous=pivot
    need(matrix[-1][r-1]>0,'positive Gram determinant')
    output=[]
    for column,(integer,scale) in enumerate(items):
        coefficient=[F()]*r
        for i in range(r-1,-1,-1):
            coefficient[i]=(F(matrix[i][r+column])-sum((matrix[i][j]*coefficient[j] for j in range(i+1,r)),F()))/matrix[i][i]
        need(all(sum((gram[i][j]*coefficient[j] for j in range(r)),F())==rhs[i][column] for i in range(r)),'independent exact Gram residual')
        row_norm=sum((rhs[i][column]*coefficient[i] for i in range(r)),F())*scale*scale
        norm=dot(vectors[column],vectors[column]);need(0<=row_norm<=norm,'projection Pythagoras bounds')
        output.append(dict(coefficients=[v*scale for v in coefficient],norm_squared=norm,row_norm_squared=row_norm,null_norm_squared=norm-row_norm))
    return output,dict(gram=gram,determinant=str(matrix[-1][r-1]),right_hand_sides=n,all_exact_residuals_zero=True)

def projection_vector(basis,record):
    return [sum((a*row[j] for a,row in zip(record['coefficients'],basis)),F()) for j in range(64)]

def log_bounds(value,terms=128):
    need(value>1,'log odds greater than one')
    z=(value-1)/(value+1);power=z;lower=F()
    for k in range(terms):
        lower+=2*power/(2*k+1);power*=z*z
    upper=lower+2*power/((2*terms+1)*(1-z*z))
    need(lower<upper,'strict logarithm enclosure')
    return lower,upper

def interval(center,width,threshold,temperature,target):
    lo,hi=center-width,center+width;tl,tu=threshold
    covered_lo=max(lo,-10*temperature);covered_hi=min(hi,10*temperature)
    act_excluded=covered_lo>covered_hi or covered_hi<tl
    out=dict(lower=lo,upper=hi,raw_ACT_impossible=hi<0,raw_ESCALATE_impossible=lo>=0,
        ideal_v2_ACT_excluded=act_excluded,ideal_v2_ACT_forced=lo>=tu and hi<=10*temperature,
        ideal_OOD_excluded=lo>=-10*temperature and hi<=10*temperature,
        ideal_OOD_forced=hi<-10*temperature or lo>10*temperature,
        ideal_ACT_threshold_deficit_lower=tl-hi,
        actual_softmax_global_error_contract_established=False)
    out['target_raw_excluded']=None if target is None else (out['raw_ACT_impossible'] if target==0 else out['raw_ESCALATE_impossible'])
    return out

def evaluate(protocol,here,output,result):
    sys.path.insert(0,str(here/'reference'))
    import bound,gate_bound,rounding_reference as rounding
    raw=read(Path(protocol['private_archive_path']),protocol['private_archive'],2**20)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(len(archive.namelist())==20,'frozen twenty-member archive')
        manifest=json.loads(archive.read('SOURCE_MANIFEST.json'))
        need(len(manifest['files'])==19,'complete source manifest')
        members={}
        for name,expected in manifest['files'].items():
            data=archive.read(name);need(pin(data)==expected,'archive member:'+name);members[name]=data
    noop_raw=members['results/RESULT.json'];need(pin(noop_raw)==protocol['noop_result'],'NOOP result identity')
    noop=json.loads(noop_raw)
    need(noop['status']=='passed' and noop['all_72_noop_word_equal'] and noop['parameter_words_unchanged'],'qualified unchanged NOOP')
    need(noop['counts']['head_returned']==72 and noop['counts']['full_encoder_calls']==0,'original component scope')
    arrays={name:members['results/'+name] for name in noop['artifacts']}
    for name,expected in noop['artifacts'].items():need(pin(arrays[name])==expected,'frozen array:'+name)
    wraw=arrays['BASE_ACT_WEIGHT.private.f32le'];araw=arrays['CHILD_A.private.f32le'];braw=arrays['CHILD_B.private.f32le']
    hraw=arrays['ACT256.private.f32le'];sraw=arrays['BASE_LOGITS.private.f32le'];zraw=arrays['REPLAY_LOGITS.private.f32le']
    w,a,b=map(bound.f32_words,(wraw,araw,braw))
    need(len(w)==512 and len(a)==64 and len(b)==2 and b[0]==-b[1] and b[0]!=0,'fixed antisymmetric nonzero B family')
    need(len(hraw)==72*256*4 and len(sraw)==len(zraw)==72*8,'fixed row extents')
    features=[bound.f32_words(hraw[i*1024:i*1024+256]) for i in range(72)]
    bases=[bound.f32_words(sraw[i*8:i*8+8]) for i in range(72)]
    saved=[bound.f32_words(zraw[i*8:i*8+8]) for i in range(72)]
    observations=noop['v2_observations'];need([x['index'] for x in observations]==list(range(72)),'original row axis')
    need(all('target' not in x for x in observations[:32]),'PRICE is not labeled ACT')
    need(sum(x['target']==0 for x in observations[32:])==sum(x['target']==1 for x in observations[32:])==20,'fixed ACT label balance')
    targets=[None]*32+[x['target'] for x in observations[32:]]
    raw_error_count=sum(x['raw_action']!=x['target'] for x in observations[32:])
    need(raw_error_count==20,'same exposed baseline errors')
    temperature=F.from_float(observations[32]['inference_report']['training_only_temperature'])
    need(temperature==F(protocol['temperature_numerator'],protocol['temperature_denominator']),'unchanged T')
    tree=ast.parse((here/'reference/model_historical.py').read_bytes())
    profile=ast.literal_eval(next(x.value for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PROFILE' for t in x.targets)))
    limit=F.from_float(profile['per_layer_relative_limit'])
    need(limit==F.from_float(.005) and profile['global_relative_limit']==.0025,'original gate constants')
    klass=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='TradingDecisionCell')
    gate_ast=ast.dump(next(x for x in klass.body if isinstance(x,ast.FunctionDef) and x.name=='norm_report'),include_attributes=False).encode()
    reconstructed=w[:]
    for row in range(2):
        for column in range(64):
            j=row*256+column;product=b[row]*a[column]
            reconstructed[j]=rounding.rnd(w[j]+rounding.rnd(product))
    need(rounding.ROUNDS==256,'exact current-reference primitive count')
    rraw=rounding.pack(reconstructed)
    beta2=dot(b,b);difference=b[0]-b[1]
    need(difference*difference/beta2==2,'antisymmetric margin isometry')
    old_v=[difference*x for x in a]
    references=[];deltas=[]
    for name,reference in [('historical_parent_base',w),('prospective_child_merged',reconstructed)]:
        displacement=[reference[i]-w[i] for i in range(512)]
        center_a=[sum((b[row]*displacement[row*256+j] for row in range(2)),F())/beta2 for j in range(64)]
        remainder=[displacement[i]-(b[i//256]*center_a[i%256] if i%256<64 else 0) for i in range(512)]
        residue=dot(remainder,remainder);denominator=dot(reference,reference);radius2=limit*limit*denominator
        center_v=[difference*x for x in center_a]
        references.append(dict(name=name,reference_squared=denominator,exact_layer_radius_squared=radius2,
            real_affine_center_A=center_a,real_affine_center_v=center_v,off_rank_one_residue_squared=residue,
            real_free_v_radius_squared=2*(radius2-residue),reference_to_base_squared=dot(displacement,displacement)))
        deltas.append([x-y for x,y in zip(old_v,center_v)])

    ranks=dict(PRICE32=exact_rank(features[:32]),ACT40=exact_rank(features[32:]),ALL72=exact_rank(features))
    basis=[primitive(features[i])[0] for i in ranks['PRICE32']['independent_rows']]
    projection,gram=projections(basis,features+deltas)
    need(all(x['null_norm_squared']==0 for x in projection[:32]),'all PRICE rows in exact row space')
    for j,reference in enumerate(references):
        required=projection_vector(basis,projection[72+j])
        protected_center=[x+y for x,y in zip(reference['real_affine_center_v'],required)]
        need(all(dot(h,[x-y for x,y in zip(protected_center,old_v)])==0 for h in features[:32]),'affine preservation constraint')
        reference['PRICE_required_parallel_squared']=projection[72+j]['row_norm_squared']
        reference['PRICE_protected_center_v']=protected_center
        reference['PRICE_free_null_radius_squared']=reference['real_free_v_radius_squared']-projection[72+j]['row_norm_squared']
        reference['real_family_empty']=reference['real_free_v_radius_squared']<0
        reference['real_PRICE_family_empty']=reference['PRICE_free_null_radius_squared']<0
    log5=log_bounds(F(5));threshold=tuple(temperature*x for x in log5)
    literal=F.from_float(5/6);literal_log=log_bounds(literal/(1-literal))
    literal_threshold=tuple(temperature*x for x in literal_log)
    need(literal>=F(5,6),'binary64 comparator at least the exact threshold')
    aliases=[]
    for i in range(32,72):
        for j in range(i+1,72):
            if targets[i]!=targets[j] and hraw[i*1024:i*1024+256]==hraw[j*1024:j*1024+256] and sraw[i*8:i*8+8]==sraw[j*8:j*8+8]:
                aliases.append(dict(left=i,right=j,features64=pin(hraw[i*1024:i*1024+256]),base_logits=pin(sraw[i*8:i*8+8]),opposite_targets=True))
    weight_block=wraw[:256]+wraw[1024:1280]
    cases=[]
    for reference in references:
        rows=[];machine_radius=bound.sqrt_upper(reference['exact_layer_radius_squared'])+bound.sqrt_upper(reference['reference_to_base_squared'])
        for i,(h,s,z,target) in enumerate(zip(features,bases,saved,targets)):
            base_gap=s[0]-s[1];saved_gap=z[0]-z[1];ideal_child_gap=base_gap+dot(h,old_v)
            item=dict(index=i,role='PRICE_KEEP' if i<32 else 'ACT_EXPOSED',target=target,
                base_gap=base_gap,saved_child_gap=saved_gap,ideal_child_gap=ideal_child_gap,
                observed_child_branch_change=saved_gap-base_gap,child_rounding_residual=saved_gap-ideal_child_gap,
                raw_boundary_distance=abs(saved_gap),saved_raw_action=0 if saved_gap>=0 else 1,
                ideal_v2_threshold_distance=[threshold[0]-saved_gap,threshold[1]-saved_gap],
                literal_v2_threshold_distance=[literal_threshold[0]-saved_gap,literal_threshold[1]-saved_gap],
                original_v2_probability=observations[i]['v2_ACT_probability'],
                original_v2_recommendation=observations[i]['recommendation'])
            need(item['saved_raw_action']==observations[i]['raw_action'],'saved raw classification identity')
            if not reference['real_family_empty']:
                center=base_gap+dot(h,reference['real_affine_center_v'])
                width=bound.sqrt_upper(reference['real_free_v_radius_squared']*projection[i]['norm_squared'])
                item['real_unprotected']=interval(center,width,threshold,temperature,target)
            if not reference['real_PRICE_family_empty']:
                center=base_gap+dot(h,reference['PRICE_protected_center_v'])
                width=bound.sqrt_upper(reference['PRICE_free_null_radius_squared']*projection[i]['null_norm_squared'])
                item['real_PRICE_ideal_preserved']=interval(center,width,threshold,temperature,target)
            machine=bound.margin_bound(weight_block=weight_block,features=hraw[i*1024:i*1024+256],
                base_logits=sraw[i*8:i*8+8],merged_radius=machine_radius,factor_b=braw)
            maximum=machine['margin_change_upper'];gamma=F(128)*bound.U/(1-128*bound.U)
            a_bound=machine['exact_rank_one_norm_upper']/max(map(abs,b))
            dot_bound=(1+gamma)*a_bound*sum(map(abs,h),F())+F(128)*bound.SIGMA/(1-128*bound.U)
            branch_bound=(1+bound.U)*max(map(abs,b))*dot_bound+bound.SIGMA
            final_bound=(1+bound.U)*(max(map(abs,s))+branch_bound)+bound.SIGMA
            machine['finite_branch_envelope_under_same_contract']=max(dot_bound,branch_bound,final_bound)<bound.FMAX/(1+bound.U)
            machine['finite_branch_absolute_bound']=final_bound
            machine['gap_interval']=interval(base_gap,maximum,threshold,temperature,target)
            machine['saved_child_margin_inside_outer_interval']=abs(saved_gap-base_gap)<=maximum
            f64_sub_error=F(1,1<<53)*(sum(map(abs,s),F())+2*maximum)+F(1,1<<1075)
            machine['F64_margin_subtraction_error_upper_under_RNE']=f64_sub_error
            machine['OOD_excluded_under_RNE64_subtraction']=abs(base_gap)+maximum+f64_sub_error<=10*temperature
            machine['PRICE_byte_constraints_solved']=False
            machine['original_F64_norm_gate_evaluated']=False
            item['conditional_F32_unprotected_superset']=machine
            rows.append(item)
        cases.append(dict(reference=reference,rows=rows,machine_total_base_radius_upper=machine_radius))

    exact_current=gate_bound.exact_candidate_norm(rraw,wraw,limit)
    exact_increment=gate_bound.exact_candidate_norm(rraw,rraw,limit)
    for case,check in zip(cases,(exact_current,exact_increment)):
        if check['exact_budget_pass']:
            need(all(row['conditional_F32_unprotected_superset']['saved_child_margin_inside_outer_interval'] for row in case['rows']),
                'saved child consistency with conditional interval')
    certificate=dict(schema='hepta.act64-exact-geometry-certificate.v1',source_inputs=protocol['private_archive'],
        noop_result=protocol['noop_result'],limit=limit,global_limit=F.from_float(profile['global_relative_limit']),
        gate_norm_report_AST=pin(gate_ast),gate_execution_count=0,
        reference_reconstruction=dict(method='256 exact RNE32 primitive emulations of rank-one product plus unique-column index_add',
            words=pin(rraw),original_backend_merge_executed=False,signed_zero_ignored_in_norm_geometry=True,
            current_parent_exact_norm_check=exact_current,current_child_exact_norm_check=exact_increment),
        temperature=temperature,log5_interval=log5,ideal_threshold_interval=threshold,
        comparator_binary64=literal,literal_threshold_interval=literal_threshold,log_series_terms=128,
        ranks=ranks,PRICE_primitive_basis=basis,gram=gram,projections=projection,
        deterministic_head_opposite_target_aliases=aliases,cases=cases,
        scope=dict(global_gate_omitted_only_for_superset_exclusion=True,original_F64_gate_not_replaced=True,
            exact_budget_is_additional_intersection=True,PRICE_ideal_constraints_not_machine_byte_constraints=True,
            actual_softmax_error_contract_established=False,model_or_policy_quality_improvement_claim=False,
            no_common_candidate_constructed=True,no_new_labels_or_holdout=True))
    summaries=[]
    for case in cases:
        arms={};act=case['rows'][32:]
        for key in ('real_unprotected','real_PRICE_ideal_preserved','conditional_F32_unprotected_superset'):
            available=[row for row in act if key in row]
            if not available:arms[key]=dict(real_family_empty=True);continue
            intervals=[row[key]['gap_interval'] if key.startswith('conditional_') else row[key] for row in available]
            arms[key]=dict(rows=len(available),raw_target_excluded=sum(x['target_raw_excluded'] for x in intervals),
                raw_current_errors=raw_error_count,current_error_targets_excluded=sum(x['target_raw_excluded'] for x,row in zip(intervals,available) if row['saved_raw_action']!=row['target']),
                ideal_v2_ACT_excluded=sum(x['ideal_v2_ACT_excluded'] for x in intervals),
                parent_correct_ACT_targets_excluded=sum(x['ideal_v2_ACT_excluded'] for x,row in zip(intervals,available) if row['target']==0),
                ideal_OOD_excluded=sum(x['ideal_OOD_excluded'] for x in intervals),
                lower_gap_min=float(min(x['lower'] for x in intervals)),upper_gap_max=float(max(x['upper'] for x in intervals)),
                minimum_ideal_v2_ACT_deficit=float(min(x['ideal_ACT_threshold_deficit_lower'] for x in intervals)),
                displayed_numbers_are_approximations=True,actual_decoder_global_guarantee=False)
        summaries.append(dict(reference=case['reference']['name'],arms=arms,
            exact_layer_radius_upper=float(bound.sqrt_upper(case['reference']['exact_layer_radius_squared'])),
            machine_total_base_radius_upper=float(case['machine_total_base_radius_upper']),
            all_72_finite_branch_envelopes=all(row['conditional_F32_unprotected_superset']['finite_branch_envelope_under_same_contract'] for row in case['rows'])))
    need(not any(name=='torch' or name.startswith('torch.') or name=='numpy' for name in sys.modules),'no model/numeric backend imported')
    certificate_pin=save(output,'CERTIFICATE.private.json',certificate)
    result.update(certificate=certificate_pin,ranks={k:v['rank'] for k,v in ranks.items()},
        PRICE_null_dimension=64-ranks['PRICE32']['rank'],ACT_rank_after_PRICE_projection=ranks['ALL72']['rank']-ranks['PRICE32']['rank'],
        opposite_target_identical_head_input_pairs=len(aliases),cases=summaries,
        temperature=float(temperature),ideal_ACT_threshold=[float(x) for x in threshold],
        saved_ACT40_raw_errors=raw_error_count,labels_already_exposed=True,new_labels=0,
        observed_branch_change_abs_max=float(max(abs(row['observed_child_branch_change']) for row in cases[0]['rows'])),
        original_norm_report_AST=pin(gate_ast),original_norm_report_calls=0,
        exact_current_parent_LAYER_budget_pass=exact_current['exact_budget_pass'],
        exact_current_child_LAYER_budget_pass=exact_increment['exact_budget_pass'],
        counts=dict(full_encoder=0,head_forward=0,decoder=0,backward=0,optimizer=0,LP=0,parameter_proposals=0,
            exact_rank_eliminations=3,exact_Gram_RHS=74,exact_RNE32_reference_operations=rounding.ROUNDS))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();here=Path(__file__).resolve().parent
    sys.dont_write_bytecode=True
    if hasattr(sys,'set_int_max_str_digits'):sys.set_int_max_str_digits(50000)
    os.umask(0o077)
    need(sys.flags.isolated and sys.flags.no_site,'use isolated standard-library-only interpreter')
    protocol_raw=args.protocol.read_bytes();need(len(protocol_raw)<=65536,'bounded protocol')
    protocol=json.loads(protocol_raw)
    need(protocol['schema']=='hepta.act64-exact-geometry-protocol.v1','protocol schema')
    for name,expected in protocol['source_files'].items():
        relative=PurePosixPath(name)
        need(not relative.is_absolute() and '..' not in relative.parts,'relative source name')
        read(here/name,expected,262144)
    args.output.mkdir(parents=False,exist_ok=False)
    started,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(90,91))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    allowed=sorted(os.sched_getaffinity(0));need(allowed,'one available CPU')
    os.sched_setaffinity(0,{allowed[0]})
    def expire(*_):raise TimeoutError('fixed exact geometry wall limit')
    signal.signal(signal.SIGALRM,expire);signal.alarm(110)
    def no_external_execution(event,arguments):
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.fork','os.forkpty','os.exec','os.posix_spawn'):
            raise RuntimeError('fixed no-network/no-child scientific execution')
    sys.addaudithook(no_external_execution)
    result=dict(schema='hepta.act64-exact-geometry-result.v1',status='running',
        protocol=pin(protocol_raw),source=protocol['source_files']['SOURCE.py'],
        operation_key=protocol['operation_key'],
        environment=dict(python=sys.version,executable=sys.executable,CPU_affinity=sorted(os.sched_getaffinity(0))),
        resources=dict(CPU_soft_seconds=90,CPU_hard_seconds=91,address_space_bytes=268435456,alarm_seconds=110),
        no_model_or_policy_improvement_claim=True)
    exit_code=0
    try:
        evaluate(protocol,here,args.output,result)
        result['status']='passed_exact_qualification_only'
    except BaseException as error:
        exit_code=1
        result.update(status='failed_preserved',error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc(),
            partial_RNE32_reference_operations=getattr(sys.modules.get('rounding_reference'),'ROUNDS',0))
    result['resource_observation']=dict(wall_seconds_before_result_write=time.monotonic()-started,
        CPU_seconds_before_result_write=time.process_time()-cpu,max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result_pin=save(args.output,'RESULT.json',result)
    signal.alarm(0)
    print(json.dumps(dict(status=result['status'],result=result_pin,wall_seconds_total=time.monotonic()-started,
        CPU_seconds_total=time.process_time()-cpu),sort_keys=True),flush=True)
    return exit_code

if __name__=='__main__':raise SystemExit(main())



