"""Read-only audit of three Rust sources, all validation phases and the full 368-test log."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import gzip,json,re,sys
METADATA={
    "LOG_MANIFEST.json": "f8ba218a951ec2560343541298173e04042c39217b2582c18525a172737c0560",
    "VALIDATION_RESULT.json": "189f181db8798761ce711a37780f001a866620464286277b7bb096aa19284200",
    "RESOURCE_OBSERVATION.json": "2af2ef80a2cfa177392e4ab80e1bc9fd4119c6c6ed392c1b92c180d13cb0e1f7",
    "FINAL_STATUS.json": "7e319382806f11438ce9092ec1f0237a1652e0c9ab13124bca1dbaf2198698ac",
    "COLLECTION.json": "fc674c033a6b1e4d1e65272be365eb9291a611362b8744691ad9f1d0da24f7b3",
    "README.md": "a92ad815282890fe1b0932850a179a7dde50cd3848041f7c829ee6c993da5145"
}
STATIC='066b68b1a45c3019e8b327712e8673c2a635902dd3b6224ab5427f03dc1e030f'
DOC='research/cell_system_review_20261229/continuation_7ecbb/rust_validation'
SRC='codex-rs/hepta-neuron/src/'
TYPED='cell_journal::tests::temporal::v2::mixed::update::'
NEG={TYPED+'inference_only_'+k+'_refuses_updates_before_dispatch_and_after_reopen' for k in ('mixed','v2')}
EXPECTED=NEG|{
    TYPED+'temporal_v2_update_proposals_preserve_fractional_durable_state',
    TYPED+'mixed_update_proposals_preserve_every_partition_and_reopen_without_adoption',
    TYPED+'role_bound_v2_update_proposals_preserve_seal_generation_and_durable_state',
    'cell_journal::tests::roles::all_17_bindings_commit_and_replay_distinct_requests_and_measurements',
    'cell_journal::tests::roles::only_the_named_family_role_combinations_and_exact_input_contracts_join',
    'cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state',
}
def check(q,s):
    if not q:raise ValueError(s)
def sha(b):return sha256(b).hexdigest()
def data(p):
    check(p.resolve()==p and p.is_file() and p.stat().st_size<1<<20,'source')
    return p.read_bytes()
def parse(before,after):
    fail=re.findall(r'^ *FAIL +\[ *([0-9.]+)s\] +\( *([0-9]+)/2\) +(\S+) +(\S+) *$',before,re.M)
    check(len(fail)==4 and fail[:2]==fail[2:] and {v[-1] for v in fail}==NEG
          and {v[1] for v in fail}=={'1','2'} and all(v[2]=='codex-hepta-neuron' for v in fail),'two failures and printed recap')
    check('Starting 2 tests across 7 binaries (366 tests skipped)' in before and
          '2 tests run: 0 passed, 2 failed, 366 skipped' in before and
          before.count('test result: FAILED. 0 passed; 1 failed')==2 and
          before.count('assertion failed: ')==2,'baseline disposition')
    blocks=before.split('assertion failed: ')[1:]
    for part in blocks:
        check(re.search(r'<Ok\(\s*<\s*NoUpdate,\s*>Err\(\s*>\s*InvalidInput,',part),'baseline difference')
    names=re.findall(r'^ *PASS +\[ *([0-9.]+)s\] +\( *([0-9]+)/368\) +(\S+) +(\S+) *$',after,re.M)
    check(len(names)==368 and len(set((run,test) for _,_,run,test in names))==368 and
          set(int(r[1]) for r in names)==set(range(1,369)),'PASS identifiers')
    check('Starting 368 tests across 7 binaries' in after and
          '368 tests run: 368 passed, 0 skipped' in after and
          not re.search(r'^ *(?:FAIL|SKIP|RETRY|TRY|ABORT|TIMEOUT) +',after,re.M),'execution')
    records=[dict(index=int(i),suite=run,name=test,reported_seconds=sec) for sec,i,run,test in names]
    counts=Counter(v['suite'] for v in records)
    check(len(counts)==6 and counts['codex-hepta-neuron']==349,'reported binary labels')
    important=[v for v in records if v['name'] in EXPECTED]
    check(len(important)==len(EXPECTED)==8 and all(v['suite']=='codex-hepta-neuron' for v in important),'required tests')
    return dict(discovered_binaries=7,pass_labels=dict(counts),test_rows=records,core_checks=important,
                baseline_regressions=sorted(NEG),baseline_distinct_failures=2,
                baseline_repeated_failure_labels=2,retries_observed=0)
def verify_source(code,table):
    s=code['cell_update.rs']
    start=s.index('pub fn propose_cell_update<')
    fn=s[start:]
    points=['definition.semantic_digest()?', 'owner.snapshot(&request.scope)?','before.definition_digest != definition_digest',
            'request.from_generation.get().checked_add(1)','before.source_frontier != request.source_frontier',
            'definition.native.role_seal().is_some_and','seal.role.capability_profile.update_mode == CellUpdateModeV1::InferenceOnly',
            'request.dataset_bytes > request.budget.maximum_dataset_bytes',
            'return Err(CellExecutionError::InvalidInput);','Digest32::of_bytes(&mask_bytes)',
            'learner.propose(request)?','let after = owner.snapshot(&request.scope)?',
            'after.writer_epoch != before.writer_epoch','candidate.executed_steps > request.budget.maximum_steps',
            'candidate.authority.grants_any()','Ok(outcome)']
    line=[fn.index(k) for k in points]
    check(line==sorted(line) and s.count('learner.propose(')==s.count('pub fn propose_cell_update<')==1,'entry order')
    check('if request.dataset_digest.is_zero()\n        || definition.native.role_seal()' in fn,'boolean guard')
    roles=code['cell_role.rs']
    families=re.findall(r'^    (\w+),$',roles.split('pub enum CellFamilyV1 {')[1].split('}')[0],re.M)
    cases=roles.split('self == match role {')[1].split('\n        }')[0].replace('{','').replace('}','')
    compact=' '.join(cases.split())
    catalog=[]
    for expr,rule in re.findall(r'((?:CellRoleV1::\w+ *(?:\| *)?)+)=> *(Self::\w+|return true)',compact):
        for value in re.findall(r'CellRoleV1::(\w+)',expr):
            for f in families if rule=='return true' else [rule[6:]]:catalog.append((f,value))
    fixed={(item['family'],r) for item in table['matrix'] for r in item['roles']}
    check(len(families)==7 and len(set(k for f,k in catalog))==11 and len(catalog)==17 and fixed==set(catalog),'role map')
    check([z for z in catalog if z[1]=='Communication']==[(f,'Communication') for f in families],'communication carriers')
    tests=code['cell_update_typed_journal_tests.rs']
    check(all('fn '+v.split('::')[-1]+'(' in tests for v in EXPECTED if v.startswith(TYPED)),'test names')
    return dict(generic_update_api=1,learner_invocations=1,role_bound_admission=True,unbound_mode_filter=False,
                gate_line=s[:start+line[6]].count('\n')+1,learner_line=s[:start+line[10]].count('\n')+1,
                predicted_pre_dispatch_errors_in_two_tests=8,all_mode_role_combinations_executed=False)
def run(root,static):
    base=root/DOC
    check(sha(data(static))==STATIC,'graph')
    table=json.loads(data(static))
    for name,h in METADATA.items():check(sha(data(base/name))==h,'metadata')
    read=lambda name:json.loads(data(base/(name+'.json')))
    result=read('VALIDATION_RESULT')
    collect=read('COLLECTION')
    state=read('FINAL_STATUS')
    env=read('RESOURCE_OBSERVATION')
    manifest=read('LOG_MANIFEST')
    check(state['job_id']==collect['job_id']==result['validation_job_id']==env['validation_job'],'joined runs')
    check(state['state']=='succeeded' and state['exit_code']==0 and not state['cancelled'] and not state['timed_out'] and
          state['output_complete'] and state['output_durable'] and state['terminal_publication_confirmed'],'state')
    check(collect['bundle_bytes']==32205 and collect['bundle_sha256']=='f4c0a1ca8f5b3031ff0740e237f43e3bdf030702a442489df78b3a75723d1037'
          and collect['single_binary_read_complete'] and collect['logs_sanitized'] and collect['all_delivered_sources_equal_local'],'collection claim')
    check(env['source_changes']==3 and env['toolchain']=='1.96.0' and env['test_completion_observed'],'environment')
    check(result['base_commit']==table['commits']['base'] and result['completed'] and result['tested_source_unchanged'] and
          result['baseline_regression_confirmed'] and not result['tests_after_fix_fmt'],'base')
    check(result['source_before']==result['source_after'],'source drift')
    code={}
    for name in ('cell_role.rs','cell_update.rs','cell_update_typed_journal_tests.rs'):
        actual=data(root/(SRC+name))
        check(sha(actual)==result['source_before'][SRC+name]==table['source_sha256']['main'][SRC+name],'source identity')
        code[name]=actual.decode()
    source=verify_source(code,table)
    steps=result['commands']
    check([x['phase'] for x in steps]==['clone','fetch_base','sparse','checkout','baseline_regression','tests','fix','fmt']
          and [x['exit_code'] for x in steps]==[0,0,0,0,100,0,0,0],'phase order')
    cmd=['just','test','-p','codex-hepta-neuron','--locked','--retries','0']
    check([x['argv'] for x in steps[4:]]==[cmd+['-E','test(inference_only_)'],cmd,
          ['just','fix','-p','codex-hepta-neuron','--locked'],['just','fmt']],'commands')
    check(set(manifest)=={f"{t['phase']}.{stream}.log.gz" for t in steps for stream in ('stdout','stderr')},'streams')
    changed=[]
    logs={}
    index=[]
    for entry,meta in sorted(manifest.items()):
        raw=data(base/entry)
        public=gzip.decompress(raw)
        check(len(public)==meta['public_bytes'] and sha(public)==meta['public_sha256'],'decompressed identity')
        if meta['raw_sha256']!=meta['public_sha256']:changed.append(entry)
        logs[entry]=public.decode()
        index.append(dict(name=entry,compressed_bytes=len(raw),public_bytes=len(public),
                          public_sha256=sha(public),raw_identical_per_manifest=meta['raw_sha256']==sha(public)))
    check(len(changed)==4 and all(not logs[k] for k in logs if '.stdout.' in k),'sanitization')
    before,after=(logs[k+'.stderr.log.gz'] for k in ('baseline_regression','tests'))
    check([s for s in after.splitlines() if s.strip().startswith('Summary [')]==result['test_summary_lines'],'summary')
    findings=parse(before,after)
    rows=findings.pop('test_rows')
    mutations=[(before.replace('NoUpdate','InvalidInput',1),after),(before,after.replace('PASS ','FAIL ',1)),
               (before,after.replace('  1/368','  2/368',1)),(before,after.replace('0 skipped','1 skipped',1)),
               (before,after+'\n RETRY 1\n'),(before,after.replace('only_the_named_family_role','unrelated',1))]
    refused=0
    for a,b in mutations:
        try:parse(a,b)
        except ValueError:refused+=1
        else:raise ValueError('mutation accepted')
    summary=dict(logs=index,altered_streams=changed,raw_unredacted_logs_independently_available=False,
        previous_commit=result['base_commit'],analysis_ref=table['commits']['main'],source=source,source_files=3,
        phases=[dict(phase=x['phase'],exit=x['exit_code'],seconds=x['wall_seconds']) for x in steps],
        fixes_after_tests=True,tests_after_fixes=False,mutation_refusals=refused,pass_count=len(rows),
        rows_sha256=sha((json.dumps(rows,indent=2,sort_keys=True)+'\n').encode()),qualification=False,
        executed_rust=False,**findings)
    return summary,rows
if __name__=='__main__':
    r,p=run(Path(sys.argv[1]).absolute(),Path(sys.argv[2]).absolute())
    print(json.dumps(p if sys.argv[3:]==['--rows'] else r,sort_keys=True,indent=2))
