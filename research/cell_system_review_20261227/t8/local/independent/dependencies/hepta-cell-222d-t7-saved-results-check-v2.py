#!/usr/bin/env python3
"""Independent, bounded, read-only verification of the single saved T7 run.

Only standard-library modules are imported. No study fit, generator, evaluator,
native image, RNG, cloud API, or archived code is imported or executed. The
verifier writes a new --output and reads the original archive in memory.
"""
import argparse
import ast
import base64
from collections import Counter
from decimal import Context,Decimal as D,ROUND_FLOOR,ROUND_CEILING
from fractions import Fraction as F
import gzip
import hashlib
import io
from itertools import product
import json
import math
from pathlib import Path,PurePosixPath
import resource
import signal
import statistics
import struct
import sys
import tarfile
import time

sys.dont_write_bytecode=True
PIN_COMMIT='d03960646fbb1b00f2a7a54b13c453dc74e1c603'
PIN_LOCK='ea21c37960d4b595e0fd6a12d4932763a63b022d72e11fe86e669d6019b38a86'
PIN_ENTRY='00f48921842e6c535997f6786d850ddf4c2ac53b8e3da7dc8313dbe291def13c'
PIN_IMAGE='89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099'
SEEDS=tuple(range(277001,277025))
ARMS=('fixed_unconditional','fixed_monotone_gate','monotone_backtracking')
DOMAIN='constructed_interior_families'
S=1<<32;B=3865470566;STEP=S//32
I64_MIN=-(1<<63);I64_MAX=(1<<63)-1
LIMITS={'cpu_seconds':180,'wall_seconds':300,'internal_cpu_stop_seconds':165,
        'internal_wall_stop_seconds':280,'unique_model_world_evaluations':11000,
        'archive_members':64,'compressed_artifact_bytes':67108864,
        'decoded_artifact_bytes':134217728,'individual_artifact_member_bytes':33554432}
TAU=F(1,10**12);DIAGNOSTIC_TOLERANCE=F(1,50*10**12)
LO=Context(prec=80,rounding=ROUND_FLOOR)
HI=Context(prec=80,rounding=ROUND_CEILING)
ZERO=(D(0),D(0));ONE=(D(1),D(1))
START_CPU=time.process_time();START_WALL=time.monotonic()
COUNTS=Counter();ANOMALIES=[];CONTEXT='initialization'


class ReviewFailure(Exception):pass


def check(condition,message,*,fatal=True):
    COUNTS['assertions']+=1
    if condition:return True
    ANOMALIES.append({'context':CONTEXT,'message':message})
    if fatal:raise ReviewFailure(message)
    return False


def set_context(value):
    global CONTEXT
    CONTEXT=value


def sha(data):return hashlib.sha256(data).hexdigest()
def file_sha(path):return sha(Path(path).read_bytes())
def encoded(interval):return [str(x) for x in interval]


def elapsed():return time.process_time()-START_CPU,time.monotonic()-START_WALL


def budget():
    cpu,wall=elapsed()
    check(cpu<LIMITS['internal_cpu_stop_seconds'] and wall<LIMITS['internal_wall_stop_seconds'],
          'Independent review time reserve reached')


def jread(data):
    def reject(value):raise ReviewFailure('Nonfinite JSON constant '+value)
    return json.loads(data,parse_constant=reject)


def lines(data):
    check(not data or data.endswith(b'\n'),'Retained journal/JSONL lacks a final newline')
    return [jread(row) for row in data.splitlines()]


def exact(value):
    result=D.from_float(value) if isinstance(value,float) else D(value)
    check(result.is_finite(),'Finite interval input required')
    return result


def point(value):
    value=exact(value);return value,value


def rat(value):
    value=F(value)
    return LO.divide(D(value.numerator),D(value.denominator)),HI.divide(D(value.numerator),D(value.denominator))


def add(a,b):return LO.add(a[0],b[0]),HI.add(a[1],b[1])
def sub(a,b):return LO.subtract(a[0],b[1]),HI.subtract(a[1],b[0])


def mul(a,b):
    pairs=[(x,y) for x in a for y in b]
    return min(LO.multiply(x,y) for x,y in pairs),max(HI.multiply(x,y) for x,y in pairs)


def divide(a,n):return LO.divide(a[0],D(n)),HI.divide(a[1],D(n))


def total(values):
    answer=ZERO
    for value in values:answer=add(answer,value)
    return answer


def dconst(value):return point(value),ZERO,ZERO
def dadd(a,b):return tuple(add(a[k],b[k]) for k in range(3))


def dmul(a,b):
    return (mul(a[0],b[0]),add(mul(a[1],b[0]),mul(a[0],b[1])),
            add(mul(a[2],b[0]),mul(a[0],b[2])))


def floats_equal(a,b):
    return isinstance(a,(int,float)) and isinstance(b,(int,float)) and struct.pack('>d',float(a))==struct.pack('>d',float(b))


def same_float(a,b,message):check(floats_equal(a,b),message,fatal=False)


def as_interval(values):
    check(isinstance(values,(list,tuple)) and len(values)==2,'Expected two interval endpoints')
    pair=tuple(exact(x) for x in values)
    check(pair[0]<=pair[1],'Interval endpoints ordered')
    return pair


def enclosed(saved,fresh,message):
    lo,hi=as_interval(saved)
    check(lo<=fresh[0]<=fresh[1]<=hi,message,fatal=False)
    COUNTS['independent_interval_enclosures']+=1


def diagnostic(saved,fresh,message):
    check(isinstance(saved,(float,int)) and math.isfinite(saved),message+' finite')
    value=F.from_float(float(saved))
    check(F(fresh[0])-DIAGNOSTIC_TOLERANCE<=value<=F(fresh[1])+DIAGNOSTIC_TOLERANCE,
          message+' within predeclared diagnostic tolerance',fatal=False)
    COUNTS['saved_float_diagnostics']+=1


def sign(interval):
    if interval[0]>0:return 'positive'
    if interval[1]<0:return 'negative'
    if interval==ZERO:return 'zero'
    return 'unresolved'


def diff(a,b,same_state=False):return ZERO if same_state else sub(a,b)


def fixed_arithmetic_checks():
    for t in [F(-1,2),F(0),F(1,4)]:
        # Independent multivariate dual arithmetic: f(x,y)=x*y+x*x at x=t,y=1/2.
        x=(rat(t),ONE,ZERO);y=(rat(F(1,2)),ZERO,ONE)
        out=dadd(dmul(x,y),dmul(x,x))
        truths=[t/2+t*t,F(1,2)+2*t,t]
        for interval,truth in zip(out,truths):check(F(interval[0])<=truth<=F(interval[1]),'Fixed dual arithmetic contains exact value')
    return {'cases':3,'scalar_enclosures':9,'new_study_worlds':0}


def read_tar(data):
    check(len(data)<=LIMITS['compressed_artifact_bytes'],'Compressed archive cap')
    with gzip.GzipFile(fileobj=io.BytesIO(data),mode='rb') as stream:
        raw=stream.read(LIMITS['decoded_artifact_bytes']+1)
    check(len(raw)<=LIMITS['decoded_artifact_bytes'],'Decoded archive cap')
    members={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
        records=archive.getmembers()
        check(len(records)<=LIMITS['archive_members'],'Archive member cap')
        for record in records:
            name=PurePosixPath(record.name)
            check(record.isfile() and not name.is_absolute() and '..' not in name.parts,'Regular relative archive member')
            check(record.name not in members,'Unique archive path')
            check(0<=record.size<=LIMITS['individual_artifact_member_bytes'],'Individual member cap')
            content=archive.extractfile(record).read()
            check(len(content)==record.size,'Member length matches header')
            members[record.name]=content
    return members


def literal(tree,name):
    matches=[node.value for node in tree.body if isinstance(node,ast.Assign)
             and any(isinstance(target,ast.Name) and target.id==name for target in node.targets)]
    check(len(matches)==1,'Unique embedded constant '+name)
    return ast.literal_eval(matches[0])


def verify_source(repo,artifact,mode):
    set_context('source, frozen cloud entry and actual '+mode+' archive identities')
    root=repo.resolve()/'research/cell_system_review_20261227/t7'
    lock_bytes=(root/'SOURCE_LOCK.json').read_bytes();lock=jread(lock_bytes)
    check(sha(lock_bytes)==PIN_LOCK and len(lock['files'])==35,'Pinned final 35-source lock')
    identities={};canonical={}
    for name,expected in lock['files'].items():
        path=(root/name).resolve()
        check(path.is_relative_to(root.parent.resolve()),'Source remains under the supplied review tree')
        data=path.read_bytes();check(sha(data)==expected,'Locked source '+name)
        identities[str(path)]=expected
        canonical[path.relative_to(root.parent.resolve()).as_posix()]=data
    entry=(root/'cloud_entry_t7.py').read_bytes();check(sha(entry)==PIN_ENTRY,'Pinned cloud entry')
    tree=ast.parse(entry)
    payload=base64.b64decode(literal(tree,'PAYLOAD'),validate=True)
    check(sha(payload)==literal(tree,'PAYLOAD_SHA256'),'Embedded payload identity')
    payload_members=read_tar(payload)
    manifest_bytes=payload_members['PAYLOAD_MANIFEST.json']
    check(sha(manifest_bytes)==literal(tree,'PAYLOAD_MANIFEST_SHA256'),'Embedded payload manifest identity')
    manifest=jread(manifest_bytes)
    canonical['t7/SOURCE_LOCK.json']=lock_bytes
    check(set(manifest['files'])==set(canonical),'Complete frozen source set in embedded manifest')
    check(set(payload_members)==set(canonical)|{'PAYLOAD_MANIFEST.json'},'Complete embedded archive membership')
    for name,content in canonical.items():
        check(payload_members[name]==content,'Embedded source bytes '+name)
        check(manifest['files'][name]=={'bytes':len(content),'sha256':sha(content)},'Embedded source record '+name)
    protocol=jread((root/'PROTOCOL.json').read_bytes())
    check(literal(tree,'LIMITS')==protocol['limits'],'Entry/protocol resource bounds')
    files=read_tar(artifact)
    output_manifest=jread(files['OUTPUT_MANIFEST.json'])
    check(set(files)==set(output_manifest)|{'OUTPUT_MANIFEST.json'},'Output archive membership')
    for name,record in output_manifest.items():
        check(record=={'bytes':len(files[name]),'sha256':sha(files[name])},'Output member identity '+name)
    check(files['t7/SOURCE_LOCK.json']==lock_bytes,'Archived frozen source lock matches pinned source')
    check(files['t7/PROTOCOL.json']==(root/'PROTOCOL.json').read_bytes(),'Archived frozen protocol bytes match')
    if mode=='owned-cloud':
        check(files['PAYLOAD_MANIFEST.json']==manifest_bytes,'Executed payload manifest matches frozen entry')
        execution=jread(files['CLOUD_EXECUTION.json'])
        check(execution['payload_sha256']==sha(payload) and execution['payload_manifest_sha256']==sha(manifest_bytes),
              'Inner cloud execution source bindings')
        check(execution['source_lock_sha256']==PIN_LOCK and execution['source_verification_completed'] is True,
              'Source verification completed before execution')
        check(execution['changed_payload_files']==[],'No frozen payload changed')
        check(execution['child_started'] is True,'Cloud child was started')
        expected_metadata={'CLOUD_EXECUTION.json','t7-child.stdout','t7-child.stderr','PAYLOAD_MANIFEST.json',
                           't7/SOURCE_LOCK.json','t7/PROTOCOL.json','OUTPUT_MANIFEST.json'}
        expected_label='owned-cloud-launcher'
    else:
        check(mode=='local-bounded','Declared supported local execution mode')
        execution_plan=jread(files['EXECUTION_PLAN.json']);execution=jread(files['EXECUTION.json'])
        expected_plan_fields={'protocol','freeze_commit_supplied_by_root','source_lock_sha256','execution_environment',
                              'started_unix','limits','outer_execution_timeout_seconds','retry','protocol_change_allowed'}
        check(set(execution_plan)==expected_plan_fields,'Original local runner plan fields')
        for key,value in execution_plan.items():
            exact_float_fields_equal(execution[key],value,'Original execution report preserves plan field '+key)
        check(execution['freeze_commit_supplied_by_root']==PIN_COMMIT and execution['source_lock_sha256']==PIN_LOCK
              and execution['protocol']==protocol['id'],'Local runner freeze identity')
        check(execution['execution_environment']=='local Linux bounded research child','Truthful local environment declaration')
        check(execution['retry'] is False and execution['protocol_change_allowed'] is False,'One unchanged local attempt')
        check(execution['outer_execution_timeout_seconds']==protocol['outer_execution_timeout_seconds'],
              'Local runner declared outer timeout')
        check(execution['result_exists'] is True and execution['changed_sources_after_execution']==[]
              and execution['protocol_modified_after_start'] is False,'Local source/result completion checks')
        expected_metadata={'EXECUTION_PLAN.json','EXECUTION.json','child.stdout','child.stderr',
                           't7/SOURCE_LOCK.json','t7/PROTOCOL.json','OUTPUT_MANIFEST.json'}
        expected_label='direct-local-process'
    check(execution['limits']==protocol['limits'],'Actual launcher limits')
    check(execution['successful_child'] is True and execution['exit_code']==0 and execution['timeout'] is False,
          'Scientific child completed successfully')
    required={'CHILD_ENVIRONMENT.json','INTERVAL_CHECKS.json','TRAINING_INPUTS.json','FIT_RESULTS.json',
              'FIT_RESULTS.jsonl','NATIVE_CALLS.jsonl','NATIVE_RECEIPT.json','CANDIDATE_CURVES.jsonl',
              'PREASSESSMENT_BARRIER.json','ASSESSMENT_INPUTS.json','RESULT.json'}
    check({name for name in files if name.startswith('results/')}=={'results/'+name for name in required},
          'All expected scientific output files retained')
    check(set(files)==expected_metadata|{'results/'+name for name in required},'Exact truthful output membership for execution mode')
    env=jread(files['results/CHILD_ENVIRONMENT.json'])
    check(env['launch_mode_label']==expected_label,'Actual child label agrees with declared execution mode')
    for key,value in {'RLIMIT_CORE':0,'RLIMIT_CPU':240,'RLIMIT_AS':1073741824,'RLIMIT_FSIZE':33554432}.items():
        check(env['limits'][key]==[value,value],'Child actual limit '+key)
    interval_checks=jread(files['results/INTERVAL_CHECKS.json'])
    check(interval_checks['all_contain_exact'] is True and len(interval_checks['cases'])==27,'Frozen fixed-check execution report')
    check(interval_checks['native_calls']==0 and interval_checks['new_family_data_generated'] is False,'Fixed checks precede data/native')
    check(protocol['replicate_seeds']==list(SEEDS) and protocol['methods']==list(ARMS),'Complete frozen design')
    check(protocol['maximum_native_calls']==6912 and protocol['max_candidate_proposals_per_fit']==48,'Native/proposal caps')
    return root,protocol,files,execution,identities,{'source_lock_sha256':PIN_LOCK,'cloud_entry_sha256':PIN_ENTRY,
            'embedded_payload_sha256':sha(payload),'payload_manifest_sha256':sha(manifest_bytes),
            'archive_sha256':sha(artifact),'archive_bytes':len(artifact),'source_files_verified':35,
            'frozen_embedded_payload_members_verified':len(payload_members),'output_members_verified':len(files),
            'execution_mode':mode,'cloud_entry_executed':mode=='owned-cloud',
            'local_source_copies_are_packaging_additions':mode=='local-bounded'}


class Model:
    def __init__(self):
        self.world_cache={};self.mean_cache={};self.registered={}

    def register(self,domain,seed,worlds):
        records=[]
        for world in worlds:
            def hx(value):return float(value).hex()
            key=(tuple(tuple(map(hx,row)) for row in world['reward']),
                 tuple(tuple(tuple(map(hx,row)) for row in state) for state in world['transition']),
                 tuple(map(hx,world['terminal'])),tuple(map(hx,world['initial'])),hx(world['beta']),hx(world['gamma']))
            records.append((key,world))
        self.registered[(domain,seed)]=records

    def world(self,key,world,raw):
        cache_key=(key,tuple(raw))
        if cache_key in self.world_cache:
            COUNTS['model_world_cache_hits']+=1
            return self.world_cache[cache_key]
        budget()
        check(len(self.world_cache)<LIMITS['unique_model_world_evaluations'],'Unique model/world evaluation cap')
        probabilities=[]
        for state in range(2):
            p0=rat(F(S-raw[state],2*S));p1=rat(F(S+raw[state],2*S))
            gradient0=[ZERO,ZERO];gradient1=[ZERO,ZERO]
            gradient0[state]=rat(F(-1,2));gradient1[state]=rat(F(1,2))
            probabilities.append([(p0,*gradient0),(p1,*gradient1)])
        rewards=[];branches=[]
        for state in range(2):
            reward=(ZERO,ZERO,ZERO);branch=[]
            for action in range(2):
                reward=dadd(reward,dmul(probabilities[state][action],dconst(world['reward'][state][action])))
                for nxt in range(2):
                    branch.append((nxt,dmul(probabilities[state][action],dconst(world['transition'][state][action][nxt]))))
            rewards.append(reward);branches.append(branch)
        values=[dconst(x) for x in world['terminal']]
        beta=dconst(world['beta']);gamma=dconst(world['gamma'])
        for _ in range(10):
            following=[]
            for state in range(2):
                z=(ZERO,ZERO,ZERO)
                for nxt,weight in branches[state]:z=dadd(z,dmul(weight,values[nxt]))
                following.append(dadd(rewards[state],dadd(dmul(beta,z),dmul(gamma,dmul(z,z)))))
            values=following
        result=(ZERO,ZERO,ZERO)
        for state in range(2):result=dadd(result,dmul(dconst(world['initial'][state]),values[state]))
        check(all(x.is_finite() for interval in result for x in interval),'Finite independent model enclosures')
        self.world_cache[cache_key]=result
        return result

    def mean(self,domain,seed,raw):
        check(len(raw)==2 and all(type(x) is int and -B<=x<=B for x in raw) and raw[0]==raw[1],
              'Saved policy is an exact feasible tied Q32 state')
        key=(domain,seed,tuple(raw))
        if key in self.mean_cache:
            COUNTS['dataset_state_cache_hits']+=1
            return self.mean_cache[key]
        records=self.registered[(domain,seed)]
        rows=[self.world(identity,world,raw) for identity,world in records]
        result=tuple(divide(total(row[j] for row in rows),len(rows)) for j in range(3))
        self.mean_cache[key]=result
        COUNTS['logical_world_references_for_distinct_dataset_states']+=len(rows)
        if len(self.mean_cache)%128==0:
            cpu,wall=elapsed()
            print(json.dumps({'dataset_states':len(self.mean_cache),'unique_model_world_evaluations':len(self.world_cache),
                              'cpu_seconds':cpu,'wall_seconds':wall}),flush=True)
        return result


def compare_bits(actual,expected,label):
    if isinstance(expected,list):
        check(isinstance(actual,list) and len(actual)==len(expected),label+' shape')
        for index,(a,b) in enumerate(zip(actual,expected)):compare_bits(a,b,label+'/'+str(index))
    else:
        check(type(actual) is float and floats_equal(actual,expected),label+' exact binary64 coefficient')


def verify_worlds(protocol,files,model):
    set_context('saved training and assessment coefficient construction')
    training=jread(files['results/TRAINING_INPUTS.json'])
    assessment=jread(files['results/ASSESSMENT_INPUTS.json'])
    check(training['unconditional_catalog_generation'] is True,'Unconditional catalog declaration')
    factors=list(product([9,27,53],[-1,1],[64,32],[-.125,-.15]))
    specifications={seed:{'center_numerator':magnitude*sgn,'center_denominator':128,
                          'q_denominator':qden,'gamma':gamma}
                    for seed,(magnitude,sgn,qden,gamma) in zip(SEEDS,factors)}
    expected_keys={str(seed) for seed in SEEDS}
    check(set(training['families'])==set(training['worlds'])==set(assessment)==expected_keys,'Complete 24-family data sets')
    beta=F.from_float(.6);rho=F(1,2);horizon=10
    a_h=sum(beta**j for j in range(horizon))
    summaries=[]
    for seed,spec in specifications.items():
        check(training['families'][str(seed)]==spec,'Declared complete catalog mapping for '+str(seed))
        q=F(1,spec['q_denominator']);v=a_h*q;a=-(beta**horizon)*q
        center=F(spec['center_numerator'],128)
        counts={}
        for domain,worlds,n in [('training',training['worlds'][str(seed)],12),('assessment',assessment[str(seed)],32)]:
            set_context(f'{domain} input construction family {seed}')
            check(len(worlds)==n,'Exact saved world count')
            jitters=Counter()
            for index,world in enumerate(worlds):
                check(set(world)=={'reward','transition','terminal','initial','beta','gamma','construction'},'Saved world fields')
                meta=world['construction']
                check(set(meta)=={'world_index','jitter_numerator','m_exact','q_exact','coefficient_rounding'},'Construction metadata fields')
                jitter=meta['jitter_numerator']
                check(type(jitter) is int and jitter in {-1,0,1},'Saved jitter belongs to the declared support')
                check(meta['world_index']==index,'Saved world ordering')
                m=center+F(jitter,1024)
                check(meta['m_exact']==str(m) and meta['q_exact']==str(q),'Exact saved coefficient metadata')
                check(meta['coefficient_rounding']=='exact Fraction then one binary64 round','One-rounding declaration')
                reward=[float(a*(-1-m)),float(a*(1-m))]
                transition=[[float(F(3,4)),float(F(1,4))],[float(F(1,4)),float(F(3,4))]]
                expected={'reward':[reward[:],reward[:]],'transition':[[row[:] for row in transition] for _ in range(2)],
                          'terminal':[float(-v/rho-v*m),float(v/rho-v*m)],'initial':[.5,.5],
                          'beta':float(beta),'gamma':spec['gamma']}
                for key,value in expected.items():compare_bits(world[key],value,key)
                jitters[jitter]+=1;COUNTS['saved_worlds_coefficient_verified']+=1
            counts[domain]={str(k):jitters[k] for k in [-1,0,1]}
            model.register(domain,seed,worlds)
        summaries.append({'seed':seed,'catalog':spec,'saved_jitter_counts':counts})
    return specifications,summaries


def integer_qmul(a,b):
    check(type(a) is int and type(b) is int and I64_MIN<=a<=I64_MAX and I64_MIN<=b<=I64_MAX,'Native signed-i64 input')
    full=a*b;magnitude=abs(full)//S
    value=-magnitude if full<0 else magnitude
    check(I64_MIN<=value<=I64_MAX,'Native signed-Q32 result does not overflow')
    return value


def integer_delta(arguments):
    check(len(arguments)==6 and all(type(x) is int and I64_MIN<=x<=I64_MAX for x in arguments),'Six native arguments')
    eligibility,modulator,rate,scale,lower,upper=arguments
    check(lower<=upper,'Native clamp bounds ordered')
    value=integer_qmul(integer_qmul(integer_qmul(eligibility,modulator),rate),scale)
    return min(upper,max(lower,value))


def verify_native(files):
    set_context('complete native intent/return journal and independent integer oracle')
    raw=files['results/NATIVE_CALLS.jsonl'];events=lines(raw)
    receipt=jread(files['results/NATIVE_RECEIPT.json'])
    n=receipt['calls'];check(type(n) is int and 0<=n<=6912,'Actual native calls within frozen cap')
    check(len(events)==2*n,'Exactly one durable intent and one validated return per native call')
    check(receipt['image_sha256']==PIN_IMAGE and receipt['mismatches']==0,'Native image and no claimed mismatches')
    check(receipt['production_owner_or_adoption_authority'] is False,'No production authority claim')
    journal=receipt['journal']
    check(journal['intent_sequences']==journal['validated_return_sequences']==n and journal['all_intents_completed'] is True,
          'All native intents completed; no unknown call counted as zero')
    check(journal['bytes']==len(raw) and journal['sha256']==sha(raw),'Journal complete-byte identity')
    trace=hashlib.sha256();calls={};last_clock=None
    for index in range(n):
        intent,returned=events[2*index:2*index+2];sequence=index+1
        check(intent['phase']=='intent' and returned['phase']=='returned','Native event ordering')
        check(intent['sequence']==returned['sequence']==sequence,'Contiguous native sequence')
        for event in [intent,returned]:
            clock=event['monotonic_ns']
            check(type(clock) is int and (last_clock is None or clock>=last_clock),'Monotonic native event timestamps')
            last_clock=clock
        arguments=intent['arguments'];value=integer_delta(arguments)
        check(intent['expected']==returned['value']==value,'Native expected and returned value equal independent integer oracle')
        gradient=intent['input_gradient']
        check(type(gradient) is float and math.isfinite(gradient) and abs(gradient)<=12,'Finite bounded native input gradient')
        check(arguments[0]==round(gradient*S),'Native input quantization')
        check(arguments[1]==-S and arguments[3]==S and arguments[4:]==[-STEP,STEP],'Frozen native modulator/scale/clamp')
        check(1<=arguments[2]<=STEP,'Native per-candidate step in declared range')
        trace.update((json.dumps([arguments,value],separators=(',',':'))+'\n').encode())
        calls[sequence]={'arguments':arguments,'input_gradient':gradient,'value':value}
        COUNTS['native_integer_calls_checked']+=1
    check(trace.hexdigest()==receipt['trace_sha256'],'Complete native trace identity')
    return receipt,calls


def down64(value):
    check(math.isfinite(value),'Finite binary64 acceptance arithmetic')
    answer=math.nextafter(value,-math.inf);check(math.isfinite(answer),'Finite lower acceptance endpoint');return answer


def up64(value):
    check(math.isfinite(value),'Finite binary64 acceptance arithmetic')
    answer=math.nextafter(value,math.inf);check(math.isfinite(answer),'Finite upper acceptance endpoint');return answer


def add64(a,b):return [down64(a[0]+b[0]),up64(a[1]+b[1])]
def sub64(a,b):return [down64(a[0]-b[1]),up64(a[1]-b[0])]


def mul64(a,b):
    products=[x*y for x in a for y in b]
    check(all(math.isfinite(x) for x in products),'Finite acceptance products')
    return [down64(min(products)),up64(max(products))]


def rational64(value):
    value=F(value);nearest=float(value);represented=F.from_float(nearest)
    return [down64(nearest) if represented>value else nearest,up64(nearest) if represented<value else nearest]


def acceptance64(current,candidate,raw,proposed):
    delta=(proposed[0]-raw[0])/S
    directional=mul64(current['tied_derivative'],[delta,delta])
    improvement=sub64(candidate['utility'],current['utility'])
    upper=max(0.0,directional[1])
    threshold=add64(mul64(rational64(F(1,4)),[upper,upper]),rational64(TAU))
    return {'directional_derivative_interval':directional,'training_improvement_interval':improvement,
            'armijo_plus_floor_interval':threshold,
            'certified_acceptance':directional[0]>0 and improvement[0]>=threshold[1]}


def verify_saved_bound(saved,fresh,label):
    check(set(saved)=={'utility','tied_derivative'},label+' fields')
    enclosed(saved['utility'],fresh[0],label+' utility encloses independent value')
    enclosed(saved['tied_derivative'],add(fresh[1],fresh[2]),label+' derivative encloses independent tied sensitivity')


def exact_float_fields_equal(actual,expected,label):
    if isinstance(expected,dict):
        check(isinstance(actual,dict) and set(actual)==set(expected),label+' fields')
        for key,value in expected.items():exact_float_fields_equal(actual[key],value,label+'/'+key)
    elif isinstance(expected,(list,tuple)):
        check(isinstance(actual,(list,tuple)) and len(actual)==len(expected),label+' length')
        for index,(a,b) in enumerate(zip(actual,expected)):exact_float_fields_equal(a,b,label+'/'+str(index))
    elif isinstance(expected,bool):check(actual is expected,label+' boolean',fatal=False)
    elif isinstance(expected,float):same_float(actual,expected,label+' binary64 operation')
    else:check(actual==expected,label+' value',fatal=False)


def finite_vector(value,length,label):
    check(isinstance(value,list) and len(value)==length and
          all(type(x) is float and math.isfinite(x) for x in value),label)


def verify_fits(protocol,files,model,native,calls):
    set_context('fit append-only records, barrier, and complete curve ordering')
    fits=jread(files['results/FIT_RESULTS.json'])
    append_records=lines(files['results/FIT_RESULTS.jsonl'])
    check(fits==append_records and len(fits)==72,'All 72 completed-fit records preserved identically in JSONL and final JSON')
    expected_order=[]
    for index,seed in enumerate(SEEDS):
        offset=index%3
        expected_order.extend((seed,arm) for arm in ARMS[offset:]+ARMS[:offset])
    check([(row['seed'],row['arm']) for row in fits]==expected_order,'Declared rotated execution order without missing fits')
    barrier=jread(files['results/PREASSESSMENT_BARRIER.json'])
    expected_names={'FIT_RESULTS.json','FIT_RESULTS.jsonl','NATIVE_RECEIPT.json','TRAINING_INPUTS.json',
                    'CANDIDATE_CURVES.jsonl','NATIVE_CALLS.jsonl'}
    check(barrier['completed_fits']==barrier['expected_fits']==72 and barrier['assessment_generated'] is False,
          'Saved preassessment barrier records every completed fit')
    check(set(barrier['files'])==expected_names,'Preassessment barrier file set')
    for name in expected_names:check(barrier['files'][name]==sha(files['results/'+name]),'Preassessment identity '+name)
    curves=lines(files['results/CANDIDATE_CURVES.jsonl'])
    check(len(curves)<=3456,'Complete curves within 72*48 candidate cap')
    position=0;next_sequence=1;by_key={};curve_groups={};reports=[];independent_candidate_trace=[]
    for fit in fits:
        seed,arm=fit['seed'],fit['arm'];set_context(f'fit {seed} {arm}')
        check(fit['domain']==DOMAIN,'Declared training domain')
        n=fit['candidate_proposals'];check(type(n) is int and 0<=n<=48,'Candidate budget per fit')
        history=curves[position:position+n];position+=n
        check(len(history)==n and all((row['seed'],row['arm'],row['domain'])==(seed,arm,DOMAIN) for row in history),
              'Candidate journal belongs to the next complete fit')
        raw=[0,0];step=STEP;accepted_history=[(0,0)];seen={(0,0)};derived=Counter()
        exact_gain_signs=Counter();computed_zero_report=None
        current=model.mean('training',seed,raw)
        initial_fresh=current;current_bound=fit['initial_interval'];current_float=fit['initial_training_ndu']
        verify_saved_bound(current_bound,current,'Initial saved interval')
        diagnostic(current_float,current[0],'Initial training objective')
        terminal=None
        for index,row in enumerate(history,1):
            set_context(f'candidate {seed} {arm} {index}')
            check(terminal is None,'No candidate after a deterministic stopping condition')
            check(row['candidate_index']==index,'Contiguous within-fit candidate index')
            check(row['step_q32']==step and 1<=step<=STEP,'Declared current step')
            check(row['parameters_q32']==raw,'Candidate starts from the retained accepted state')
            exact_float_fields_equal(row['current_interval'],current_bound,'Current bound remains attached to retained state')
            verify_saved_bound(row['current_interval'],current,'Current training interval')
            gradient=row['raw_gradient'];reference=row['reference_gradient'];direction=row['normalized_direction']
            finite_vector(gradient,2,'Finite shared raw gradient');finite_vector(reference,2,'Finite reference gradient')
            finite_vector(direction,2,'Finite normalized direction')
            check(gradient[0]==gradient[1],'Exactly shared gradient coordinates')
            scale=max(map(abs,gradient));check(scale>0,'Recorded proposal has a nonzero computed gradient')
            same_float(row['normalization_scale'],scale,'Normalization follows averaging')
            expected_direction=[x/scale for x in gradient]
            exact_float_fields_equal(direction,expected_direction,'Max-absolute normalized shared gradient')
            check(direction[0]==direction[1] and abs(direction[0])==1.0,'Shared normalization produces equal unit coordinates')
            tied_gradient=add(current[1],current[2]);shared=divide(tied_gradient,2)
            for j in range(2):
                diagnostic(gradient[j],shared,'Shared gradient compared with independent tied sensitivity')
                diagnostic(reference[j],current[j+1],'Reference partial sensitivity')
            wrapper=[-x for x in direction]
            exact_float_fields_equal(row['native_wrapper_input'],wrapper,'Native wrapper gradient sign')
            check(row['native_sequence_start']==next_sequence and row['native_sequence_end']==next_sequence+1,
                  'Exactly two consecutive native scalar calls assigned to candidate')
            deltas=[]
            for j in range(2):
                call=calls[next_sequence+j]
                expected_arguments=[round(wrapper[j]*S),-S,step,S,-STEP,STEP]
                check(call['arguments']==expected_arguments,'Native arguments match the candidate, coordinate and step')
                same_float(call['input_gradient'],wrapper[j],'Journal gradient matches candidate wrapper')
                deltas.append(call['value'])
            next_sequence+=2
            check(row['native_delta_q32']==deltas and max(map(abs,deltas))==step,'Returned tied update magnitude')
            proposed=[max(-B,min(B,raw[j]+deltas[j])) for j in range(2)]
            check(row['candidate_parameters_q32']==proposed and proposed[0]==proposed[1],'Exact Q32 projection')
            candidate=model.mean('training',seed,proposed)
            verify_saved_bound(row['candidate_interval'],candidate,'Candidate training interval')
            diagnostic(row['training_before'],current[0],'Logged training-before objective')
            diagnostic(row['training_candidate'],candidate[0],'Logged candidate objective')
            check(abs(row['training_before']-current_float)<=1e-12,'Retained-state score agrees with current diagnostics',fatal=False)
            observed=row['training_candidate']-row['training_before']
            same_float(row['observed_candidate_change'],observed,'Observed candidate difference uses saved float objectives')
            directional_dot=sum(direction[j]*reference[j] for j in range(2))
            actual_dot=sum(reference[j]*(proposed[j]-raw[j])/S for j in range(2))
            same_float(row['gradient_dot_reference'],directional_dot,'Reference dot normalized direction')
            same_float(row['reference_dot_actual_candidate'],actual_dot,'Reference dot actual projected update')
            computed=acceptance64(current_bound,row['candidate_interval'],raw,proposed)
            exact_float_fields_equal(row['acceptance'],computed,'Identical outward binary64 gate arithmetic')
            zero_actual=proposed==raw
            take=not zero_actual and (arm=='fixed_unconditional' or computed['certified_acceptance'])
            reason=('zero_actual_update_stop' if zero_actual else 'fixed_nonzero_proposal_accepted'
                    if arm=='fixed_unconditional' else 'certified_armijo_plus_floor'
                    if take else 'armijo_or_floor_not_certified')
            check(row['accepted'] is take and row['decision_reason']==reason,'Arm decision matches its frozen gate')
            next_step=max(1,step//2) if arm=='monotone_backtracking' and not take and not zero_actual else step
            check(row['next_step_q32']==next_step,'Rejection halves adaptive step permanently; acceptance does not reset it')
            expected_next=proposed if take else raw
            check(row['next_parameters_q32']==expected_next,'Accepted or retained next Q32 state')
            same_float(row['accepted_state_change'],observed if take else 0.0,'Rejected proposal does not change accepted score')
            true_gain=diff(candidate[0],current[0],zero_actual)
            true_direction=mul(tied_gradient,rat(F(proposed[0]-raw[0],S)))
            true_threshold=F(1,4)*max(F(0),F(true_direction[1]))+TAU
            rigorous_gate=F(true_direction[0])>0 and F(true_gain[0])>=true_threshold
            if computed['certified_acceptance']:
                check(rigorous_gate,'Every saved passing gate independently satisfies positive derivative and exact Armijo plus floor',fatal=False)
                COUNTS['independent_passing_gate_checks']+=1
            if take and arm!='fixed_unconditional':
                check(rigorous_gate,'Every gated accepted move independently satisfies the exact acceptance inequalities',fatal=False)
                COUNTS['independent_gated_accepted_checks']+=1
            gain_sign=sign(true_gain);exact_gain_signs[gain_sign]+=1
            derived['gradient_wrong_directions']+=directional_dot<0
            derived['adverse_first_order_candidates']+=actual_dot<0
            derived['candidate_objective_decreases']+=observed<-1e-12
            derived['zero_actual_updates']+=zero_actual
            if take:
                derived['accepted_proposals']+=1
                derived['accepted_objective_decreases']+=observed<-1e-12
                derived['certified_accepted_steps']+=computed['certified_acceptance']
                derived['repeated_accepted_states']+=tuple(proposed) in seen
                if len(accepted_history)>=2:
                    derived['accepted_two_cycles']+=tuple(proposed)==accepted_history[-2] and tuple(proposed)!=accepted_history[-1]
                seen.add(tuple(proposed));accepted_history.append(tuple(proposed))
                raw=proposed;current=candidate;current_float=row['training_candidate'];current_bound=row['candidate_interval']
            else:derived['rejected_proposals']+=1
            if zero_actual:terminal='zero_actual_update'
            elif not take and arm=='fixed_monotone_gate':terminal='unchanged_fixed_proposal_rejected'
            elif not take and arm=='monotone_backtracking' and step==1:terminal='minimum_step_rejected'
            if terminal is None:step=next_step
            independent_candidate_trace.append({'seed':seed,'arm':arm,'candidate_index':index,'accepted':take,
                'independent_gain':encoded(true_gain),'independent_directional_derivative':encoded(true_direction),
                'independent_required_gain_upper_exact':str(true_threshold),
                'independent_gate_sufficient':rigorous_gate,'gain_sign':gain_sign})
            COUNTS['candidate_decisions_checked']+=1
        set_context(f'fit endpoint {seed} {arm}')
        if terminal is None:
            if n==48:terminal='candidate_budget_exhausted'
            else:
                terminal='computed_zero_shared_gradient'
                derivative=add(current[1],current[2])
                check(F(derivative[0])-2*DIAGNOSTIC_TOLERANCE<=0<=F(derivative[1])+2*DIAGNOSTIC_TOLERANCE,
                      'Computed-zero halt is consistent with the independently bounded derivative at diagnostic tolerance',fatal=False)
                computed_zero_report={'independent_tied_derivative':encoded(derivative),
                    'exact_stationarity_proved':derivative==ZERO,
                    'limitation':'No candidate row is emitted for the final computed-zero diagnostic. Its exact float intermediate is not independently observable.'}
        check(fit['stop_reason']==terminal,'Stop classification follows complete retained candidate path')
        derived.update({'candidate_proposals':n,'unused_candidate_budget':48-n,'native_calls':2*n})
        fields=['candidate_proposals','accepted_proposals','rejected_proposals','unused_candidate_budget','native_calls',
                'zero_actual_updates','candidate_objective_decreases','accepted_objective_decreases','certified_accepted_steps',
                'gradient_wrong_directions','adverse_first_order_candidates','repeated_accepted_states','accepted_two_cycles']
        for field in fields:check(fit[field]==derived[field],'Exact complete fit counter '+field)
        check(derived['accepted_proposals']+derived['rejected_proposals']==n,'Every proposed candidate charged once')
        if arm!='fixed_unconditional':
            check(derived['accepted_objective_decreases']==derived['repeated_accepted_states']==derived['accepted_two_cycles']==0,
                  'Gated accepted trajectory has no saved decrease, repetition or two-cycle')
        check(fit['parameters_q32']==raw and fit['final_step_q32']==step,'Final state and step')
        exact_float_fields_equal(fit['parameters'],[x/S for x in raw],'Final exact Q32 coordinates rendered as binary64')
        exact_float_fields_equal(fit['final_interval'],current_bound,'Final interval belongs to the last accepted state')
        verify_saved_bound(fit['final_interval'],current,'Final independently recomputed interval')
        diagnostic(fit['final_training_ndu'],current[0],'Final training objective')
        same_float(fit['final_training_ndu'],current_float,'Final deterministic score reproduces last accepted score')
        same_float(fit['observed_training_gain'],fit['final_training_ndu']-fit['initial_training_ndu'],'Reported training gain')
        exact_float_fields_equal(fit['final_training_gain_interval'],sub64(current_bound['utility'],fit['initial_interval']['utility']),
                                 'Reported outward final gain')
        enclosed(fit['final_training_gain_interval'],diff(current[0],initial_fresh[0],raw==[0,0]),'Final gain encloses independent value')
        batches=n+(terminal=='computed_zero_shared_gradient')
        logical={'gradient_world_evaluations':12*batches,'reference_world_evaluations':12*batches,
                 'candidate_world_scores':12*n,'interval_world_evaluations':12*(1+n),
                 'initial_and_final_world_scores':24,'native_scalar_calls':2*n,'horizon':10}
        check(fit['logical_counts']==logical,'All accepted, rejected, stopped and initial/final evaluation costs counted')
        for clock in ['cpu','wall']:
            value=fit['training_'+clock+'_seconds_including_all_diagnostics']
            check(type(value) is float and math.isfinite(value) and value>=0,'Finite nonnegative per-fit clock')
        reports.append({'seed':seed,'arm':arm,'counts':{field:derived[field] for field in fields},
                        'logical_counts':logical,'stop_reason':terminal,'final_parameters_q32':raw,
                        'final_step_q32':step,'independent_final_utility':encoded(current[0]),
                        'independent_final_tied_derivative':encoded(add(current[1],current[2])),
                        'independent_candidate_gain_sign_counts':dict(exact_gain_signs),
                        'computed_zero_stop_observability':computed_zero_report})
        by_key[(seed,arm)]=fit;curve_groups[(seed,arm)]=history
    check(position==len(curves),'No ignored, duplicated or trailing candidate curves')
    check(next_sequence==native['calls']+1 and set(calls)==set(range(1,next_sequence)),
          'All native calls are accounted for exactly once by candidate coordinates')
    check(sum(fit['native_calls'] for fit in fits)==native['calls'],'Actual complete fit/native call total')
    return fits,by_key,curve_groups,reports,independent_candidate_trace


def reported_contrast(gaps):
    return {'mean':statistics.mean(gaps),'worst':min(gaps),'wins':sum(x>0 for x in gaps),
            'losses':sum(x<0 for x in gaps),'ties':sum(x==0 for x in gaps)}


def verify_results(protocol,files,execution,model,specifications,fits,by_key,groups,native):
    set_context('all assessment families and primary/secondary comparisons')
    result=jread(files['results/RESULT.json'])
    check(result['schema']=='hepta.cell.ndu-T7-results.v1' and result['protocol']==protocol['id']
          and result['scope']==protocol['scope'],'Result schema and declared scope')
    check(result['native']==native and result['maximum_native_calls']==6912,'Result native accounting matches full journal')
    check(result['additional_assessment_world_scores']==24*32*4,'All assessment scores charged after fitting')
    check(result['all_fits_completed_before_assessment_generation'] is True and result['independent_data_custody'] is False
          and result['true_model_known'] is True,'Data-order evidence and known-model limitations retained')
    for name,value in protocol['production_claims'].items():check(result[name]==value,'Production scope '+name)
    rows=result['families'];check([row['seed'] for row in rows]==list(SEEDS),'Every assessment family retained in declared order')
    reports=[];assessment_counts={arm:Counter() for arm in ARMS};contrast_counts={arm:Counter() for arm in ARMS[:2]}
    training_comparisons=Counter();unresolved=[];activated_count=qualified_count=0
    for row in rows:
        seed=row['seed'];set_context(f'assessment and primary comparison family {seed}')
        check(row['catalog']==specifications[seed] and set(row['arms'])==set(ARMS),'Assessment catalog and all three arms')
        initial=model.mean('assessment',seed,[0,0])[0]
        diagnostic(row['initial_assessment_ndu'],initial,'Initial assessment objective')
        values={};states={};arm_reports={}
        for arm in ARMS:
            state=by_key[(seed,arm)]['parameters_q32'];states[arm]=state
            value=model.mean('assessment',seed,state)[0];values[arm]=value
            gain=diff(value,initial,state==[0,0]);classification=sign(gain)
            assessment_counts[arm][classification]+=1
            reported=row['arms'][arm]
            diagnostic(reported['assessment_ndu'],value,'Saved assessment objective '+arm)
            same_float(reported['assessment_gain'],reported['assessment_ndu']-row['initial_assessment_ndu'],
                       'Saved assessment gain subtraction '+arm)
            diagnostic(reported['assessment_gain'],gain,'Saved assessment gain '+arm)
            if classification=='positive':check(reported['assessment_gain']>0,'Reported assessment sign positive',fatal=False)
            elif classification=='negative':check(reported['assessment_gain']<0,'Reported assessment sign negative',fatal=False)
            elif classification=='zero':check(reported['assessment_gain']==0,'Identical-state exact assessment tie',fatal=False)
            else:unresolved.append({'seed':seed,'comparison':arm+' minus initial','interval':encoded(gain)})
            arm_reports[arm]={'parameters_q32':state,'utility_interval':encoded(value),
                             'gain_interval':encoded(gain),'gain_sign':classification,
                             'reported_gain':reported['assessment_gain']}
        adaptive=by_key[(seed,'monotone_backtracking')];fixed=by_key[(seed,'fixed_monotone_gate')]
        exact_float_fields_equal(row['adaptive_minus_fixed_gate_training_interval'],
                sub64(adaptive['final_interval']['utility'],fixed['final_interval']['utility']),
                'Primary reported outward training difference')
        adaptive_train=model.mean('training',seed,states['monotone_backtracking'])[0]
        fixed_train=model.mean('training',seed,states['fixed_monotone_gate'])[0]
        training_difference=diff(adaptive_train,fixed_train,states['monotone_backtracking']==states['fixed_monotone_gate'])
        enclosed(row['adaptive_minus_fixed_gate_training_interval'],training_difference,'Independent primary training difference')
        training_sign=sign(training_difference);training_comparisons[training_sign]+=1
        adaptive_history=groups[(seed,'monotone_backtracking')]
        first_reject=next((candidate for candidate in adaptive_history if not candidate['accepted']),None)
        activated=first_reject is not None and any(candidate['accepted'] and
                    candidate['candidate_index']>first_reject['candidate_index'] and
                    candidate['step_q32']<first_reject['step_q32'] for candidate in adaptive_history)
        qualified=activated and row['adaptive_minus_fixed_gate_training_interval'][0]>0
        check(row['adaptation_activated'] is activated and row['mechanism_qualified'] is qualified,
              'Activation and qualification follow predeclared complete adaptive path')
        if qualified:check(training_sign=='positive','Qualified mechanism has independently strict positive primary training difference',fatal=False)
        if training_sign=='unresolved':unresolved.append({'seed':seed,'comparison':'adaptive minus fixed gate training','interval':encoded(training_difference)})
        activated_count+=activated;qualified_count+=qualified
        contrasts={}
        for control in ARMS[:2]:
            gap=diff(values['monotone_backtracking'],values[control],states['monotone_backtracking']==states[control])
            classification=sign(gap);contrast_counts[control][classification]+=1
            observed=row['arms']['monotone_backtracking']['assessment_ndu']-row['arms'][control]['assessment_ndu']
            diagnostic(observed,gap,'Reported adaptive-minus-control assessment difference '+control)
            if classification=='positive':check(observed>0,'Reported contrast sign positive',fatal=False)
            elif classification=='negative':check(observed<0,'Reported contrast sign negative',fatal=False)
            elif classification=='zero':check(observed==0,'Exact same-state control tie',fatal=False)
            else:unresolved.append({'seed':seed,'comparison':'adaptive minus '+control+' assessment','interval':encoded(gap)})
            contrasts[control]={'interval':encoded(gap),'sign':classification,'reported_float_difference':observed}
        reports.append({'seed':seed,'catalog':specifications[seed],'initial_assessment_interval':encoded(initial),
                        'arms':arm_reports,'adaptive_minus_control_assessment':contrasts,
                        'adaptive_minus_fixed_gate_training_interval':encoded(training_difference),
                        'primary_training_sign':training_sign,'adaptation_activated':activated,'mechanism_qualified':qualified})
    set_context('aggregate arm counters, timings and complete assessment statistics')
    check(result['adaptation_activated_families']==activated_count and result['mechanism_qualified_families']==qualified_count,
          'Complete family activation and mechanism totals')
    count_fields=['candidate_proposals','accepted_proposals','rejected_proposals','unused_candidate_budget','native_calls',
                  'zero_actual_updates','candidate_objective_decreases','accepted_objective_decreases','certified_accepted_steps',
                  'repeated_accepted_states','accepted_two_cycles']
    check(set(result['arms'])==set(ARMS),'All arm summaries retained')
    arm_derived={}
    for arm in ARMS:
        selected=[fit for fit in fits if fit['arm']==arm]
        expected={field:sum(fit[field] for fit in selected) for field in count_fields}
        expected['stop_reasons']=dict(sorted(Counter(fit['stop_reason'] for fit in selected).items()))
        expected['logical_counts']={field:sum(fit['logical_counts'][field] for fit in selected)
                                   for field in selected[0]['logical_counts'] if field!='horizon'}
        for clock in ['cpu','wall']:
            key='training_'+clock+'_seconds_including_all_diagnostics'
            expected[key]=sum(fit[key] for fit in selected)
        gains=[row['arms'][arm]['assessment_gain'] for row in rows]
        expected.update({'mean_assessment_ndu':statistics.mean(row['arms'][arm]['assessment_ndu'] for row in rows),
                         'mean_assessment_gain':statistics.mean(gains),'worst_assessment_gain':min(gains),
                         'improved_families':sum(x>0 for x in gains),'worsened_families':sum(x<0 for x in gains),
                         'equal_families':sum(x==0 for x in gains)})
        exact_float_fields_equal(result['arms'][arm],expected,'Complete arm summary '+arm)
        arm_derived[arm]={**expected,'independent_assessment_gain_sign_counts':dict(assessment_counts[arm])}
    check(set(result['adaptive_minus_control_assessment'])==set(ARMS[:2]),'Both predeclared control contrasts')
    for control in ARMS[:2]:
        gaps=[row['arms']['monotone_backtracking']['assessment_ndu']-row['arms'][control]['assessment_ndu'] for row in rows]
        exact_float_fields_equal(result['adaptive_minus_control_assessment'][control],reported_contrast(gaps),
                                 'All-family reported contrast '+control)
    for clock in ['cpu','wall']:
        child=result['total_child_'+clock+'_seconds']
        fitted=sum(row['training_'+clock+'_seconds_including_all_diagnostics'] for row in fits)
        check(type(child) is float and math.isfinite(child) and child>=fitted,'Child clock includes complete per-fit scope '+clock)
        outer=execution['child_cpu_seconds' if clock=='cpu' else 'wall_seconds']
        check(child<=outer+0.01,'Child reported clock within launcher observation '+clock,fatal=False)
        check(outer<=protocol['limits']['child_'+clock+'_seconds']+5.0,'Successful attempt within declared resource bound '+clock,fatal=False)
    return {'all_families':reports,'arms':arm_derived,'primary_training_sign_counts':dict(training_comparisons),
            'independent_assessment_contrast_sign_counts':{arm:dict(counts) for arm,counts in contrast_counts.items()},
            'reported_assessment_contrasts':result['adaptive_minus_control_assessment'],
            'adaptation_activated_families':activated_count,'mechanism_qualified_families':qualified_count,
            'unresolved_signs':unresolved,'reported_total_child_cpu_seconds':result['total_child_cpu_seconds'],
            'reported_total_child_wall_seconds':result['total_child_wall_seconds']}


def verify_provider(path,artifact,mode):
    if mode=='local-bounded':
        check(path is None,'A local execution must not carry an owned-cloud execution receipt')
        return {'status':'local_execution_records_verified','provider':'local',
                'physical_provider_verified':False,'lifecycle_verified':False,
                'colab_execution_claim':False,'kaggle_execution_claim':False,
                'scope':'Original frozen run_bounded records and child limits were checked; no cloud allocation or release claim.'}
    if path is None:
        return {'status':'not_supplied','physical_provider_verified':False,'lifecycle_verified':False,
                'scope':'Child label and scientific source identity do not establish physical provider or release.'}
    set_context('public owned-router lifecycle projection')
    receipt=jread(path.read_bytes())
    check(receipt['provider']=='colab' and receipt['state']=='COLLECTED','Collected Colab provider record')
    check(receipt['source_commit']==PIN_COMMIT and receipt['source_sha256']==PIN_ENTRY,'Provider frozen-source identity')
    check(receipt['request_id']!='cell222d-t4v2-sunfo-20261227','Fresh request distinct from previous T4 run')
    outcome=receipt['outcome']
    check(outcome['compute_succeeded'] is True and outcome['provider_terminal_state']=='succeeded'
          and outcome['accelerator_requested']=='cpu','Colab CPU outcome')
    check(receipt['missing_expected_artifacts']==[],'No expected provider artifact omitted')
    for action in ['allocate','bind','submit_local','run','release']:
        check(receipt['effects'][action]['status']=='confirmed','Confirmed provider effect '+action)
    lifecycle=receipt['lifecycle'];allocate=lifecycle['allocate'];bind=lifecycle['bind'];run=lifecycle['run'];release=lifecycle['release']
    check(allocate['phase']=='runtime_ready' and allocate['owned_runtime'] is True and allocate['owned_kernel'] is False,
          'Fresh owned runtime allocation')
    check(allocate['runtime_submit_attempts']==1 and allocate['kernel_submit_attempts']==0,'Single runtime allocation attempt')
    check(bind['phase']=='bound' and bind['owned_runtime'] is True and bind['owned_kernel'] is True,
          'Owned runtime/kernel binding')
    check(bind['runtime_submit_attempts']==bind['kernel_submit_attempts']==1,'Single runtime and kernel allocation')
    for stage in [allocate,bind]:check(stage['actual_spec']['accelerator']=='NONE','Actual CPU allocation')
    check(run['state']=='succeeded' and run['cloud_execution_stopped'] is True and run['code_sha256']==PIN_ENTRY
          and run['submit_attempts']==1 and run['error_code'] is None,'Single frozen cloud execution completed')
    check(release['phase']=='released' and release['owned_runtime'] is True and release['owned_kernel'] is True,
          'Owned runtime and kernel released')
    check(release['runtime_submit_attempts']==release['kernel_submit_attempts']==release['release_submit_attempts']==1,
          'Single allocation and release effects')
    artifact_record=receipt['artifact_manifest']['hepta_t7_artifacts.tar.gz']
    check(artifact_record['sha256']==sha(artifact) and artifact_record['size']==len(artifact),
          'Retrieved original artifact matches router-collected bytes')
    return {'status':'passed','physical_provider_verified':True,'lifecycle_verified':True,'provider':'colab',
            'request_id':receipt['request_id'],'source_commit':receipt['source_commit'],'source_sha256':receipt['source_sha256'],
            'projection_sha256':file_sha(path),'artifact_manifest_identity':artifact_record,
            'runtime_submissions':1,'kernel_submissions':1,'run_submissions':1,'release_submissions':1,
            'scope':'Verification of the saved public lifecycle projection, not a new provider query.'}


def limit_handler(signum,frame):
    raise ReviewFailure('Independent verifier reached signal budget '+str(signum))


def install_limits():
    signal.signal(signal.SIGALRM,limit_handler)
    signal.signal(signal.SIGXCPU,limit_handler)
    signal.alarm(LIMITS['wall_seconds']-5)
    soft,hard=resource.getrlimit(resource.RLIMIT_CPU)
    proposed_hard=LIMITS['cpu_seconds'] if hard==resource.RLIM_INFINITY else min(hard,LIMITS['cpu_seconds'])
    proposed_soft=proposed_hard-5
    if soft!=resource.RLIM_INFINITY:proposed_soft=min(soft,proposed_soft)
    resource.setrlimit(resource.RLIMIT_CPU,(proposed_soft,proposed_hard))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',required=True,type=Path)
    parser.add_argument('--artifact',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--cloud-receipt',type=Path)
    parser.add_argument('--execution-mode',choices=['owned-cloud','local-bounded'],default='owned-cloud')
    parser.add_argument('--plan',type=Path,default=Path(__file__).with_name('hepta-cell-222d-t7-saved-results-verifier-plan-local.json'))
    args=parser.parse_args()
    check(not args.output.exists() and not args.output.is_symlink(),'Output path must be new; never overwrite evidence')
    check(not args.output.resolve().is_relative_to(args.repo.resolve()),'Write review output separately from the frozen checkout')
    check(args.output.parent.is_dir(),'Review output parent already exists')
    self_bytes=Path(__file__).read_bytes();plan_bytes=args.plan.read_bytes();plan=jread(plan_bytes)
    check(plan['source_lock_sha256']==PIN_LOCK and plan['cloud_entry_sha256']==PIN_ENTRY
          and plan['remote_freeze_commit']==PIN_COMMIT and plan['limits']==LIMITS,'Predeclared source identity and independent budget')
    check(args.execution_mode in plan['accepted_execution_modes'] and plan['numeric_and_cost_checks_changed'] is False,
          'Pre-result supplemental execution mode without a numerical or budget change')
    check(args.execution_mode!='local-bounded' or args.cloud_receipt is None,'Local mode has no cloud receipt')
    artifact_size=args.artifact.stat().st_size
    check(artifact_size<=LIMITS['compressed_artifact_bytes'],'Original saved artifact size cap before read')
    inputs={str(args.artifact.resolve()):file_sha(args.artifact),str(args.plan.resolve()):sha(plan_bytes),
            str(Path(__file__).resolve()):sha(self_bytes)}
    if args.cloud_receipt is not None:inputs[str(args.cloud_receipt.resolve())]=file_sha(args.cloud_receipt)
    result={'schema':'hepta.t7.independent-saved-result-review.v1','status':'incomplete',
            'checker_sha256':sha(self_bytes),'plan_sha256':sha(plan_bytes),'remote_freeze_commit':PIN_COMMIT,
            'source_lock_sha256':PIN_LOCK,'cloud_entry_sha256':PIN_ENTRY,
            'execution_mode':args.execution_mode,
            'read_only_scope':{'study_module_imports':0,'native_calls':0,'training_runs':0,'new_worlds':0,
                               'new_random_draws':0,'cloud_calls':0,'archive_files_extracted':0},
            'limits':LIMITS,'decimal_precision':80,
            'diagnostic_tolerance_exact':str(DIAGNOSTIC_TOLERANCE),
            'scope_limitations':['Saved coefficient construction is checked from saved jitter values; no independent RNG replay.',
                                'Saved barrier and frozen control flow support fit-before-assessment order; no independent data custody.',
                                'Native receipts and integer returns are verified; no new native execution or production agent adoption.',
                                'Scientific evidence is confined to the frozen finite known model and declared three-arm catalog.'],
            'original_inputs':inputs}
    model=Model();failure=None;install_limits()
    try:
        check((sys.float_info.radix,sys.float_info.mant_dig,sys.float_info.max_exp,sys.float_info.rounds)==(2,53,1024,1),
              'Binary64 nearest-mode environment for exact saved-float operation checks')
        result['fixed_arithmetic_checks']=fixed_arithmetic_checks()
        artifact=args.artifact.read_bytes()
        root,protocol,files,execution,source_identities,source_report=verify_source(args.repo,artifact,args.execution_mode)
        inputs.update(source_identities)
        inputs[str((root/'SOURCE_LOCK.json').resolve())]=PIN_LOCK
        inputs[str((root/'cloud_entry_t7.py').resolve())]=PIN_ENTRY
        result['source_and_artifact']=source_report
        result['execution_record']=execution
        specifications,world_summary=verify_worlds(protocol,files,model)
        result['saved_input_construction']=world_summary
        native,calls=verify_native(files)
        result['native']={'calls_checked':len(calls),'integer_oracle_mismatches':0,
                          'trace_sha256':native['trace_sha256'],'journal_sha256':native['journal']['sha256']}
        fits,by_key,groups,fit_reports,candidate_trace=verify_fits(protocol,files,model,native,calls)
        result['fits']=fit_reports;result['candidate_independent_checks']=candidate_trace
        result['all_outcomes']=verify_results(protocol,files,execution,model,specifications,fits,by_key,groups,native)
        result['provider_lifecycle']=verify_provider(args.cloud_receipt,artifact,args.execution_mode)
        set_context('final input integrity and budget')
        for path,expected in inputs.items():check(file_sha(path)==expected,'Read-only input unchanged '+path)
        budget()
        result['inputs_unchanged']=True
        result['scientific_checks_passed']=not ANOMALIES
        result['status']=('failed' if ANOMALIES else 'passed_local_bounded' if args.execution_mode=='local-bounded'
                          else 'passed' if args.cloud_receipt is not None else 'passed_scientific_checks_provider_unverified')
    except BaseException as exc:
        failure={'exception_type':type(exc).__name__,'message':str(exc),'context':CONTEXT}
        result['status']='failed';result['scientific_checks_passed']=False
        result['failure']=failure
    finally:
        signal.alarm(0)
        cpu,wall=elapsed()
        result['actual_cost']={'cpu_seconds':cpu,'wall_seconds':wall,'unique_model_world_evaluations':len(model.world_cache),
                               'unique_dataset_states':len(model.mean_cache),'separate_from_study_budget':True}
        result['counts']=dict(COUNTS);result['anomalies']=ANOMALIES
        result['completion_context']=CONTEXT
        with args.output.open('x') as stream:
            json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False)
            stream.write('\n')
        print(json.dumps({'status':result['status'],'output':str(args.output),'cost':result['actual_cost'],
                          'assertions':COUNTS['assertions'],'anomalies':len(ANOMALIES),'failure':failure}),flush=True)
    return 0 if result['scientific_checks_passed'] else 2


if __name__=='__main__':
    sys.exit(main())

