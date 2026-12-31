"""Read-only T7 source/archive checks and distribution-wide fixed algebra.

No T7 module is imported, no catalog/world generator is called, no model is
evaluated, and no native or cloud workload is admitted. Only this review JSON
is created. Archive members are inspected in memory and never extracted.
"""
import ast
import base64
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
from pathlib import Path,PurePosixPath
import resource
import tarfile
import time

ROOT=Path('/tmp/hepta-cell-222d/repo/research/cell_system_review_20261227/t7')
OUT=Path('/tmp/hepta-cell-222d-t7-preexecution-review.json')
EXPECTED_LOCK='ea21c37960d4b595e0fd6a12d4932763a63b022d72e11fe86e669d6019b38a86'
EXPECTED_ENTRY='00f48921842e6c535997f6786d850ddf4c2ac53b8e3da7dc8313dbe291def13c'
START_CPU=time.process_time();START_WALL=time.monotonic()
CHECKS=Counter()


def require(condition,label):
    CHECKS['assertions']+=1
    if not condition:raise AssertionError(label)


def sha(data):return hashlib.sha256(data).hexdigest()
def digest(path):return sha(path.read_bytes())
def read(path):return json.loads(path.read_text())


def literal_assignment(tree,name):
    matches=[node.value for node in tree.body if isinstance(node,ast.Assign)
             and any(isinstance(target,ast.Name) and target.id==name for target in node.targets)]
    require(len(matches)==1,'one top-level assignment for '+name)
    return ast.literal_eval(matches[0])


def scalar_bound(value):
    return {'exact_fraction':str(value),'float_approximation':float(value)}


def run():
    source_lock=(ROOT/'SOURCE_LOCK.json').read_bytes()
    require(sha(source_lock)==EXPECTED_LOCK,'final source lock identity')
    lock=json.loads(source_lock);protocol=read(ROOT/'PROTOCOL.json')
    source_identity={};canonical={};asts={}
    for name,expected in lock['files'].items():
        path=(ROOT/name).resolve()
        require(path.is_relative_to(ROOT.parent.resolve()),'locked source under review tree')
        data=path.read_bytes()
        require(sha(data)==expected,'locked source bytes '+name)
        key=path.relative_to(ROOT.parent.resolve()).as_posix()
        require(key not in canonical,'unique canonical archive source')
        canonical[key]=data;source_identity[name]={'bytes':len(data),'sha256':expected}
        if path.name.endswith('.py') or path.name.endswith('.py.in'):
            asts[key]=ast.parse(data,filename=str(path))
            CHECKS['source_AST_files']+=1
    require(len(canonical)==35,'final declared source file count')
    require(digest(ROOT.parent/'t6/SOURCE_LOCK.json')=='79094f62bc11e67bf3a850e6b1320bdd0a0e8508c6d87253caf3100fb2894010','reused T6 identity')
    require(digest(ROOT.parent/'t6/interval_model.py')=='37bc414fa13aff46a3dca256960263690948279f20e5f3111fd8cbfc6f3dcc20','unchanged acceptance arithmetic')
    require(digest(ROOT.parent/'t4/source/native_reference/program.elf')==protocol['native_image_sha256'],
            'reused native image identity; no image execution')

    entry_bytes=(ROOT/'cloud_entry_t7.py').read_bytes()
    require(sha(entry_bytes)==EXPECTED_ENTRY,'final cloud entry identity')
    entry=ast.parse(entry_bytes,filename='cloud_entry_t7.py')
    payload=base64.b64decode(literal_assignment(entry,'PAYLOAD'),validate=True)
    payload_sha=literal_assignment(entry,'PAYLOAD_SHA256')
    manifest_sha=literal_assignment(entry,'PAYLOAD_MANIFEST_SHA256')
    require(sha(payload)==payload_sha,'embedded payload digest')
    require(literal_assignment(entry,'LIMITS')==protocol['limits'],'cloud and protocol limits identical')
    bundle=read(ROOT/'CLOUD_BUNDLE.json')
    require(bundle['source_bytes']==len(entry_bytes) and bundle['source_sha256']==sha(entry_bytes),'bundle entry receipt')
    require(bundle['payload_bytes']==len(payload) and bundle['payload_sha256']==payload_sha,'bundle payload receipt')
    require(bundle['payload_manifest_sha256']==manifest_sha and bundle['source_lock_sha256']==EXPECTED_LOCK,'bundle manifest/lock receipt')
    require(bundle['new_worlds_generated']==0 and bundle['native_calls']==0,'builder disclosed no scientific execution')
    members={}
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(payload)),mode='r:') as archive:
        records=archive.getmembers()
        require(len(records)<=128 and sum(row.size for row in records)<=4*1048576,'bounded cloud source payload')
        for record in records:
            name=PurePosixPath(record.name)
            require(record.isfile() and not name.is_absolute() and '..' not in name.parts,'regular relative archive member')
            require(record.name not in members,'unique archive member')
            members[record.name]=archive.extractfile(record).read()
    require(len(members)==37==bundle['input_files'],'final payload count')
    manifest_bytes=members['PAYLOAD_MANIFEST.json']
    require(sha(manifest_bytes)==manifest_sha,'pinned payload manifest bytes')
    manifest=json.loads(manifest_bytes)
    require(set(members)==set(manifest['files'])|{'PAYLOAD_MANIFEST.json'},'complete manifest membership')
    canonical['t7/SOURCE_LOCK.json']=source_lock
    require(set(manifest['files'])==set(canonical),'payload includes precisely the final frozen source set plus its lock')
    for name,data in canonical.items():
        require(members[name]==data,'payload exact source '+name)
        require(manifest['files'][name]=={'bytes':len(data),'sha256':sha(data)},'manifest exact record '+name)
    require(manifest['T7_source_lock_sha256']==EXPECTED_LOCK,'manifest source-lock binding')
    template=(ROOT/'cloud_template.py.in').read_text()
    for key,value in {'__PAYLOAD_BASE64__':base64.b64encode(payload).decode(),
                      '__PAYLOAD_SHA256__':payload_sha,'__PAYLOAD_MANIFEST_SHA256__':manifest_sha}.items():
        require(template.count(key)==1,'template placeholder count')
        template=template.replace(key,value)
    require(template.encode()==entry_bytes,'generated entry equals exact template substitution')
    require(len(entry_bytes)<=262144,'current cloud entry profile size bound')
    require({'t7/run_interior_ndu.py','t7/rules.py','t7/interior_worlds.py','t6/run_monotone_ndu.py',
             't6/interval_model.py','t4/source/ndu_model.py','t4/source/native_journal.py',
             't4/source/native_updates.py','t4/source/native_reference/prepare.py',
             't4/source/native_reference/qualify_native.py','t4/source/native_reference/program.elf'}<=set(members),
            'complete fresh-child relative import/image layout')

    require(protocol['replicate_seeds']==list(range(277001,277025)),'predeclared new seed list')
    catalog=protocol['family_catalog_order']
    require(catalog['absolute_center_numerators']==[9,27,53] and catalog['signs']==[-1,1]
            and catalog['q_denominators']==[64,32] and catalog['gamma_binary64']==[-.125,-.15],
            'complete declared factors')
    count=1
    for key in ['absolute_center_numerators','signs','q_denominators','gamma_binary64']:count*=len(catalog[key])
    require(count==24,'complete Cartesian design count; no catalog generator called')
    require(protocol['methods']==['fixed_unconditional','fixed_monotone_gate','monotone_backtracking'],'three predeclared arms')
    require((protocol['training_worlds'],protocol['assessment_worlds'],protocol['horizon'])==(12,32,10),'finite-model dimensions')
    require(protocol['maximum_native_calls']==24*3*48*2==6912,'complete native maximum')
    require(protocol['max_candidate_proposals_per_fit']==48 and protocol['initial_parameters_q32']==[0,0],'per-fit cap and start')
    require(protocol['initial_step_q32']==protocol['delta_bound_q32']==(1<<32)//32 and protocol['minimum_step_q32']==1,'Q32 proposal bounds')
    require(protocol['parameter_bound_q32']==3865470566,'Q32 feasible set')
    rule=protocol['adaptive_acceptance']
    require(F(rule['armijo_fraction_numerator'],rule['armijo_fraction_denominator'])==F(1,4)
            and F(rule['strict_improvement_floor_decimal'])==F(1,10**12),'exact shared acceptance constants')
    require(protocol['training_seed_offset']!=protocol['assessment_seed_offset'],'separate predeclared jitter streams')

    # These are scalar distribution-wide algebraic bounds, not a generated world.
    beta=F.from_float(.6);gamma_abs=max(abs(F.from_float(x)) for x in catalog['gamma_binary64'])
    a_h=sum(beta**j for j in range(10))
    v_min=a_h/F(64);v_max=a_h/F(32);a_max=beta**10/F(32)
    box=F(protocol['parameter_bound_q32'],1<<32)
    m_max=F(53,128)+F(1,1024);d_max=box+m_max
    magnitude=F(11,100);derivative_bound=F(2,25)
    lower_gain=F(14,25);upper_gain=F(16,25)
    eps_t=F(1,1<<56);eps_r=F(1,1<<65)
    require(v_min-eps_t>F(1,32) and v_max+eps_t<derivative_bound,'rounded initial slope uniform bounds')
    require(v_max*d_max+eps_t<magnitude,'initial continuation value uniform bound')
    require(a_max*d_max+eps_r+beta*magnitude+gamma_abs*magnitude*magnitude<magnitude,'rounded value induction bound')
    require(lower_gain<beta-2*gamma_abs*magnitude and beta+2*gamma_abs*magnitude<upper_gain,'strict positive continuation factor bounds')
    require(a_max+eps_r+upper_gain*derivative_bound<derivative_bound,'derivative magnitude induction bound')
    require(a_max*(1+m_max)<F(3,10000),'reward magnitude supports once-rounding bound')
    require(v_max*(2+m_max)<F(1,5),'terminal magnitude supports once-rounding bound')
    require(all(F.from_float(g)<0 and 2*abs(F.from_float(g))>=F(1,4) for g in catalog['gamma_binary64']),
            'negative curvature coefficient floor over complete gamma factors')
    mu=F(1,4)*F(1,32)**2*lower_gain**9
    require(mu>F(1,10**6),'uniform strong concavity lower bound')
    value_error=eps_t+eps_r/(1-upper_gain)
    gradient_error=eps_t+(eps_r+F(3,10)*derivative_bound*value_error)/(1-upper_gain)
    root_error=gradient_error/F(1,10**6)
    require(gradient_error<F(149,10**19),'uniform gradient perturbation bound')
    require(root_error<F(149,10**13) and root_error<F(1,10**9),'root shift below predeclared safe band')
    separations=[]
    for magnitude_r in [9,27,53]:
        for sign in [-1,1]:
            center=F(magnitude_r*sign,128)
            scaled=center*32;left_grid=F(scaled.numerator//scaled.denominator,32)
            separation=min(center-left_grid,left_grid+F(1,32)-center)-F(1,1024)-F(1,10**9)
            require(separation==F(7,1024)-F(1,10**9)>0,'every declared center stays away from coarse grid')
            separations.append({'center':str(center),'lower':str(separation)})
    require(sum([F(1,4),F(3,4)])==1,'exact transition row normalization')
    require((F(3,4)-F(1,4))==F(1,2),'action plus next-state sign expectation')
    require((F(1,4)-F(3,4))==-F(1,2),'action minus next-state sign expectation')
    require((-beta**10)*a_h+beta**10*a_h==0,'analytic center derivative cancellation')

    # AST/source order checks complement the read-only manual control-flow review.
    runner=(ROOT/'run_interior_ndu.py').read_text();rules=(ROOT/'rules.py').read_text()
    require(runner.index('    validate(protocol)')<runner.index('training = {seed: worlds('),'validate before any training-world call')
    require(runner.index('save(output / "FIT_RESULTS.json", fits)')<runner.index('assessment = {seed: worlds('),'fit results precede assessment generation')
    require(runner.index('save(output / "NATIVE_RECEIPT.json", native.receipt())')<runner.index('assessment = {seed: worlds('),'native receipt precedes assessment generation')
    require(runner.index('os.fsync(completed.fileno())')<runner.index('fits.append(fitted)'),'completed fit durable before next-fit advancement')
    require('"FIT_RESULTS.jsonl"' in runner[runner.index('save(output / "PREASSESSMENT_BARRIER.json"'):],'durable fit stream included in barrier')
    require('elif acceptance["certified_acceptance"]:' in rules,'both gated arms share one acceptance predicate')
    require('if not take and arm == "fixed_monotone_gate":' in rules and 'unchanged_fixed_proposal_rejected' in rules,
            'fixed gate holds and stops on deterministic repetition')
    cloud=(ROOT/'cloud_template.py.in').read_text()
    require('verified_manifest = extract()' in cloud and 'for name, expected in verified_manifest["files"].items():' in cloud,
            'post-child file checks use original verified manifest')
    require('hashlib.sha256(manifest_path.read_bytes()).hexdigest() != PAYLOAD_MANIFEST_SHA256' in cloud,
            'manifest itself rechecked after child')
    require('path.exists() or path.is_symlink() for path in protected' in cloud and 'report_path.open("x")' in cloud
            and 'mode="x:gz"' in cloud,'mis-entry preserves existing paths and outputs')
    require('str(ROOT / "t7/run_interior_ndu.py")' in cloud and 'cwd=ROOT' in cloud,
            'cloud child script path and result directory agree')
    require('start_new_session=True' in cloud and 'os.killpg(child.pid, signal.SIGKILL)' in cloud,
            'bounded owned child process group')
    require('HEPTA_T7_LAUNCH_MODE' in cloud and 'owned-cloud-launcher' in cloud,'cloud label records launcher, not unverified physical provider')

    require(digest(ROOT/'SOURCE_LOCK.json')==EXPECTED_LOCK and digest(ROOT/'cloud_entry_t7.py')==EXPECTED_ENTRY,'candidate identity unchanged during review')
    for name,record in source_identity.items():require(digest(ROOT/name)==record['sha256'],'source unchanged during review '+name)
    return {'status':'passed_for_remote_freeze','scope':'Independent preexecution source, archive and fixed-algebra review; no T7 data or native execution',
            'source_lock_sha256':EXPECTED_LOCK,'cloud_entry_sha256':EXPECTED_ENTRY,'cloud_entry_bytes':len(entry_bytes),
            'source_files':source_identity,'locked_source_count':len(source_identity),'payload_members':len(members),
            'payload_sha256':payload_sha,'payload_manifest_sha256':manifest_sha,
            'payload_uncompressed_file_bytes':sum(len(x) for x in members.values()),'protocol_id':protocol['id'],
            'fixed_algebra':{'beta_exact':str(beta),'maximum_abs_center_plus_jitter':str(m_max),
                'initial_value_bound':scalar_bound(v_max*d_max+eps_t),
                'uniform_mu_lower':scalar_bound(mu),'gradient_perturbation_upper':scalar_bound(gradient_error),
                'root_shift_upper':scalar_bound(root_error),'coarse_grid_separations':separations,
                'catalog_generator_called':False,'world_generator_called':False},
            'resolved_findings':['completed-fit summaries now append/flush/fsync before the next fit',
                                 'cloud post-run identities use the original verified manifest and rehash the manifest itself',
                                 'cloud reentry refuses existing paths and creates reports/artifacts exclusively',
                                 'cloud launch-mode label is distinct from externally evidenced provider identity'],
            'math_scope':'Finite known tied one-dimensional constructed mechanism; primary adaptive versus same-gate fixed control; realized compute differs',
            'remaining_execution_gates':['GitHub freeze must precede any data generation','New owned Colab request and authoritative lifecycle evidence',
                                         'Check inner successful_child and complete RESULT, not only outer packaging/transport exit',
                                         'Independently verify all saved assessment signs and all native returns after the sole run'],
            'model_imports':0,'worlds_generated':0,'training_runs':0,'native_calls':0,'cloud_allocations':0,
            'checks':dict(CHECKS)}


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    result=run()
    result['review_cost']={'cpu_seconds':time.process_time()-START_CPU,'wall_seconds':time.monotonic()-START_WALL}
    result['reviewer_script_sha256']=digest(Path(__file__))
    with OUT.open('x') as stream:json.dump(result,stream,indent=2,sort_keys=True)
    print(json.dumps({key:result[key] for key in ['status','locked_source_count','payload_members','checks','review_cost','source_lock_sha256','cloud_entry_sha256']}))
