"""Inspect an already returned native run; do not rerun binary or qualification."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zipfile

ROOT = Path('/workspace/scratch/27970ba03330')
REPO = ROOT/'hepta-private-ci'
TASK = REPO/'research/pft_boundary_solver_20261214/stats_only_import'
RUN = ROOT/'runtime-audit/native-sdd-conformance-20261214/attempt1'
EX = RUN/'extracted'
OUT = Path(__file__).resolve().parent/'NATIVE_ACTUAL_REVIEW.json'
Q = 1 << 24


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def packed_text(value):
    raw = value.encode()
    return struct.pack('>Q',len(raw))+raw


def head_sha(head):
    data = b'hepta.neuron.cell-head.v1'+packed_text(head['cell_id'])
    data += struct.pack('>Q',head['generation'])+bytes.fromhex(head['encoder_digest'])
    data += struct.pack('>QQq',head['input_width'],head['action_width'],head['abstain_threshold_q24'])
    for values in [head['weights_q24'],head['bias_q24']]:
        data += struct.pack('>Q',len(values))+b''.join(struct.pack('>q',x) for x in values)
    return sha(data)


def format_view(source):
    """Review aid, not a general Rust parser or semantics prover."""
    imports = []
    def import_replace(match):
        statement = re.sub(r'\s+','',match.group(1))
        if '{' in statement:
            prefix, group = statement.split('{',1)
            imports.extend(prefix+item for item in group.rstrip('}').split(',') if item)
        else:
            imports.append(statement)
        return ''
    source = re.sub(r'(?m)^\s*use\s+([^;]+);',import_replace,source)
    # The sole added test closure block is a single expression, no semicolon.
    source = re.sub(r'(let check_ids = \|ids\|)\s*\{\s*(HeadSddMomentsV1::from_declared_moments\([\s\S]*?\))\s*\};',r'\1 \2;',source)
    tokens = re.findall(r'//[^\n]*|/\*[\s\S]*?\*/|b?"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z_0-9]*|[0-9][0-9A-Za-z_]*|::|->|=>|\.\.=|\.\.|==|!=|<=|>=|&&|\|\||<<|>>|\+=|-=|[^\s]',source)
    tokens = [t for t in tokens if not t.startswith('//') and not t.startswith('/*')]
    tokens = [t for i,t in enumerate(tokens) if not (t==',' and i+1<len(tokens) and tokens[i+1] in {')',']','}'})]
    return sorted(imports), tokens


manifest = read(RUN/'validation_bundle_manifest.json')
archive = (RUN/'validation_bundle.zip').read_bytes()
checks = {'archive_identity':len(archive)==manifest['archive']['bytes'] and sha(archive)==manifest['archive']['sha256']}
expected_names = [info['path'] for info in manifest['files']]
with zipfile.ZipFile(RUN/'validation_bundle.zip') as package:
    checks['exact_zip_member_set'] = len(package.namelist())==len(set(package.namelist()))==len(expected_names)==51 and set(package.namelist())==set(expected_names)
    checks['all_zip_members_hash_bytes_extracted'] = all(
        len(package.read(info['path']))==info['bytes'] and sha(package.read(info['path']))==info['sha256']
        and package.read(info['path'])==(EX/info['path']).read_bytes() for info in manifest['files'])
run = read(EX/'RUN_MANIFEST.json')
sources = read(EX/'SOURCE_MANIFEST.json')
commit = run['commit']
checks['commit_identity'] = commit==sources['commit']==manifest['run']['commit']=='25cd3427e015c2a751617d6f6501c55cc375f951'
source_checks = {}
for name,info in sources['sources'].items():
    raw = subprocess.run(['git','show',commit+':'+name],cwd=REPO,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout
    source_checks[name] = len(raw)==info['bytes'] and sha(raw)==info['sha256']
checks['all_executed_source_manifest_equals_git_commit'] = all(source_checks.values())
checks['no_source_dirty_at_build'] = sources['clean'] and sources['native_source_manifest_checked']
checks['run_stage_summary'] = (run['failure'] is None and run['all_stages_exit_zero'] and run['conformance_passed']
    and all(stage['returncode']==0 and stage['timed_out'] is False for stage in run['stages']))
testlog = (EX/'test.stderr.txt').read_text()
checks['full_crate_summary_raw_log'] = re.search(r'334 tests run: 334 passed, 0 skipped',testlog) is not None
checks['seven_new_tests_observed'] = len(re.findall(r'PASS[^\n]*head_sdd_moments::tests::',testlog))==7

report = read(EX/'conformance-results/results.json')
actual = read(EX/'conformance-results/baseline.stdout.json')
request_raw = (TASK/'fixture/native_input.json').read_bytes()
request = json.loads(request_raw)
expected = read(TASK/'fixture/expected.json')
old = read(TASK/'inputs/old_native_baseline.json')
first = read(Path(__file__).resolve().parent/'FROZEN_INPUT_REVIEW.json')
checks['pre_execution_independent_readback_passed'] = first['passed'] and first['request']['sha256']==sha(request_raw)
checks['checker_frozen_identity'] = report['source_sha256']==sha((EX/'frozen-sources/stats_conformance.py').read_bytes())==first['source_sha256']
checks['three_fixture_input_and_output_identity'] = all(
    item['input_sha256']==sha((TASK/'fixture'/filename).read_bytes())
    and item['stdout_sha256']==sha((EX/'conformance-results'/(name+'.stdout.json')).read_bytes())
    and item['stderr_sha256']==sha((EX/'conformance-results'/(name+'.stderr.txt')).read_bytes())
    for name,filename in [('baseline','native_input.json'),('bad_asymmetric','bad_asymmetric_input.json'),('bad_sdd','bad_sdd_input.json')]
    for item in [report['runs'][name]])
checks['three_actual_exit_codes'] = [report['runs'][name]['returncode'] for name in ['baseline','bad_asymmetric','bad_sdd']]==[0,1,1]
checks['two_exact_rejection_messages'] = ((EX/'conformance-results/bad_asymmetric.stderr.txt').read_bytes()==b'Error: AsymmetricGram\n'
    and (EX/'conformance-results/bad_sdd.stderr.txt').read_bytes()==b'Error: NotDiagonallyDominant\n')
checks['request_binding'] = actual['request_sha256']==sha(request_raw)==expected['request_sha256']
checks['actual_packet_provenance'] = actual['provenance']==request['provenance']==old['provenance']
checks['merged_all_numeric_and_identity_fields'] = all(actual[key]==expected[key] for key in [
    'gram_q48_decimal','rhs_q48_decimal','contract_digest','prior_digest','objective_digest','statistics_digest','shards','minimum_diagonal_margin_q48_decimal']) and actual['sample_count']==768
checks['actual_candidate_equal_full_previous_native'] = actual['candidate']==old['candidate']==expected['expected_candidate']
checks['actual_candidate_digest_recomputed'] = head_sha(actual['candidate'])==actual['candidate']['head_digest']==report['validation']['candidate_head_digest']
checks['source_head_identity'] = actual['source_head_digest']==expected['head_prior']['head_digest']
checks['domain_distinct'] = actual['statistics_digest']!=old['statistics_digest']
checks['no_install_action_or_consumer'] = actual['head_installed'] is False and actual['action_execution_allowed'] is False and report['validation']['consumer_executed_in_this_run'] is False

g = [int(x) for x in actual['gram_q48_decimal']]
t = [int(x) for x in actual['rhs_q48_decimal']]
prior = expected['head_prior']
head = actual['candidate']
exact = [[Fraction(x) for x in row] for row in expected['exact_weights']]
diagonal = 768*request['config']['regularization_q24']*Q
computed = []
delta = 0
for action_index,action in enumerate(request['contract']['action_ids']):
    p = head['weights_q24'][8*action_index:8*(action_index+1)]+[head['bias_q24'][action_index]]
    p0 = prior['weights_q24'][8*action_index:8*(action_index+1)]+[prior['bias_q24'][action_index]]
    residual = [sum(g[9*i+j]*p[j] for j in range(9))+diagonal*(p[i]-p0[i])-Q*t[9*action_index+i] for i in range(9)]
    largest = max(map(abs,residual))
    bound = (9*largest+diagonal-1)//diagonal
    error_squared = sum((Fraction(p[i])-Q*exact[i][action_index])**2 for i in range(9))
    exact_zero = all(sum(g[9*i+j]*Q*exact[j][action_index] for j in range(9))+diagonal*(Q*exact[i][action_index]-p0[i])-Q*t[9*action_index+i]==0 for i in range(9))
    computed.append({'action':action,'normal_residual_q72':str(largest),'integer_error_upper_q24':bound,
        'exact_word_error_squared':str(error_squared),'within_bound':error_squared<=bound*bound,'exact_normal_equations_zero':exact_zero})
    delta += sum((x-y)**2 for x,y in zip(p,p0))
checks['independent_all_action_exact_residual_bound_error'] = computed==report['validation']['action_errors'] and all(item['within_bound'] and item['exact_normal_equations_zero'] for item in computed)
checks['max_residual_and_bound'] = (actual['maximum_normal_residual_q72_decimal']==str(max(int(item['normal_residual_q72']) for item in computed))
    and actual['per_action_error_upper_q24_decimal']==str(max(item['integer_error_upper_q24'] for item in computed)))
checks['delta_exact_and_fixed_budgets'] = delta==int(actual['delta_squared_q48_decimal'])<=4*Q*Q and max(item['integer_error_upper_q24'] for item in computed)<=256
checks['reported_27_checks_passed'] = report['passed'] and report['failure'] is None and len(report['validation']['checks'])==27 and all(report['validation']['checks'].values())
checks['binary_report_identity_consistent'] = report['binary_sha256']==run['binary']['sha256']==run['conformance_binary_sha256']==read(EX/'BINARY_COMPATIBILITY.json')['sha256']

stages = read(EX/'SOURCE_STAGE_ATTESTATION.json')
format_review = []
for info in stages['source_stages']:
    frozen_name = info['path'].replace('/','__')+'.txt'
    pre = (EX/'frozen-sources'/frozen_name).read_bytes()
    post = (EX/'post-format-sources'/frozen_name).read_bytes()
    item = {'path':info['path'],'pre_sha256':sha(pre),'post_sha256':sha(post),
        'source_stage_hashes_match':sha(pre)==info['pre_format_sha256'] and sha(post)==info['post_format_sha256'] and len(post)==info['post_format_bytes'],
        'review_assist_tokens_and_imports_equal':format_view(pre.decode())==format_view(post.decode())}
    format_review.append(item)
checks['all_format_stage_hash_and_review_assist'] = all(item['source_stage_hashes_match'] and item['review_assist_tokens_and_imports_equal'] for item in format_review)
checks['fmt_not_presented_as_executed'] = stages['tests_repeated_after_fix_fmt'] is False and run['tests_repeated_after_fix_fmt'] is False
with tempfile.TemporaryDirectory(prefix='sdd-format-readback-') as directory:
    directory = Path(directory)
    for info in stages['source_stages']:
        path = directory/info['path']
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes((EX/'frozen-sources'/(info['path'].replace('/','__')+'.txt')).read_bytes())
    applied = subprocess.run(['git','apply',str(EX/'fix-fmt.patch')],cwd=directory,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    checks['format_patch_maps_pre_to_returned_post_bytes'] = applied.returncode==0 and all(
        (directory/info['path']).read_bytes()==(EX/'post-format-sources'/(info['path'].replace('/','__')+'.txt')).read_bytes()
        for info in stages['source_stages'])

result = {'schema':'hepta.stats-only.independent-native-readback.v1','passed':all(checks.values()),'checks':checks,
    'commit':commit,'archive':{'bytes':len(archive),'sha256':sha(archive),'members':51},
    'source_manifest_entries_checked_against_git':len(source_checks),'source_manifest_checks':source_checks,
    'source_manifest_sha256':sha((EX/'SOURCE_MANIFEST.json').read_bytes()),
    'frozen_input_review_sha256':sha((Path(__file__).resolve().parent/'FROZEN_INPUT_REVIEW.json').read_bytes()),
    'binary_report':run['binary'],'binary_bytes_locally_rehashed':False,
    'baseline_stdout':{'bytes':len((EX/'conformance-results/baseline.stdout.json').read_bytes()),'sha256':sha((EX/'conformance-results/baseline.stdout.json').read_bytes())},
    'native_result_sha256':sha((EX/'conformance-results/results.json').read_bytes()),
    'candidate_head_digest':head['head_digest'],'statistics_digest':actual['statistics_digest'],
    'action_errors':computed,'delta_squared_q48':str(delta),
    'format_review':format_review,'format_review_limit':'Manual patch inspection plus a limited token/import comparison: whitespace/comments, optional trailing commas, import splitting/order, and the one inspected single-expression test closure block. Not a general Rust equivalence proof.',
    'fix_fmt_patch':{'bytes':len((EX/'fix-fmt.patch').read_bytes()),'sha256':sha((EX/'fix-fmt.patch').read_bytes())},
    'stages':[{'name':s['stage'],'elapsed_seconds':s['elapsed_seconds'],'returncode':s['returncode']} for s in run['stages']],
    'checker_elapsed_s':report['elapsed_s'],'checker_timing_scope':'Three subprocess calls, file reads, exact output checks and binary hashing; excludes initial output mkdir and final results write/print. Not single native solve latency or network end-to-end training time.',
    'native_rerun_by_reviewer':False,'consumer_rerun_by_reviewer':False,'row_generation':False,
    'scope':'Readback of already returned native execution and exact equations only; no provenance-truth, privacy, deployed encoder, or full-LLM training claim.'}
with OUT.open('x') as handle:
    json.dump(result,handle,indent=2,ensure_ascii=False)
    handle.write('\n')
print(json.dumps({'passed':result['passed'],'checks':len(checks),'failures':[k for k,v in checks.items() if not v],'output':str(OUT)},ensure_ascii=False))
if not result['passed']:
    raise SystemExit(1)
