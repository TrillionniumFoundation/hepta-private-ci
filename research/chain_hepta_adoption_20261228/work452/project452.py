"""Static, optional archive projection. No project import, model loading or subprocess."""
from pathlib import Path
from hashlib import sha1, sha256
from fnmatch import fnmatchcase
import json
import re

ROOT = Path(__file__).resolve().parent.parent
ARCHIVES = [359,364,379,388,396,420,431,443,452]
BASE = "research/cell_system_review_20261229/"
V = BASE + "validation/"
M = BASE + "moment_risk_v3/"
T = "research/ndu_portfolio_continuation_20261229/"
E = "experiments/multimodal_output_portfolio/"
W = ".github/workflows/hcsn-numerics.yml"
HEAD = "1f512e1bb72564a37a508e0dd18b3516ef8dc5ef"

def check(ok, tag):
    if not ok:
        raise ValueError(tag)

def source(i,p):
    return ROOT / ("local%d" % i) / p

def raw(p,i=452):
    return source(i,p).read_bytes()

def read(p,i=452):
    return json.loads(raw(p,i))

def sha(b):
    return sha256(b).hexdigest()

def blob(b):
    return sha1(b'blob %d\0'%len(b)+b).hexdigest()

def matches(b,x):
    return len(b)==x['bytes'] and sha(b)==x['sha256']

def indexed(i):
    entries=read("index.json",i)
    a={x['path']:x for x in entries}
    check(len(a)==len(entries),'unique paths')
    return a

def pinned(p,h):
    b=(ROOT/p).read_bytes()
    check(sha(b)==h,p)
    return json.loads(b)

def rowmap(rows):
    v={row['path']:row for row in rows}
    check(len(v)==len(rows),'distinct rows')
    return v

def project():
    head=indexed(452)
    prev=indexed(443)
    check(sha(raw('index.json'))=='312625180c7902a0c166f4793bedfc951cd45506a662f91e89a1317b3a8c14ab','index')
    check(sha(raw('index.json',443))=='5b6bd0a34834c29f8bb44aa7c8dbafc02559334b2a7810bc829c4a189caea1ba','previous index')
    check(not set(prev)&set(head),'no overwritten paths of P445')
    paths=list(head)
    unique={}
    delta=[]
    patterns=re.findall(r"^      - '([^']+)'$",raw(W,443).decode().split('  workflow_dispatch:')[0],re.M)
    check(len(patterns)==14,'simple CI filters')
    for p,r in head.items():
        b=raw(p)
        check((blob(b),len(b))==(r['sha'],r['size']),p)
        cat='main' if p.startswith(T) else 'validation' if p.startswith(V) else 'v3' if p.startswith(M) else 'api'
        check(cat!='api' or p.startswith(E),'new family')
        hit=any(fnmatchcase(p,s) for s in patterns)
        delta.append([cat,len(b),unique.setdefault(r['sha'],len(unique)),hit])
    d={'head':HEAD,'index':sha(raw('index.json')),'delta':delta}
    # Count paths separately from distinct object bytes. Keep opaque row IDs.
    mf=read(T+'MAIN_AUDIT_PUBLICATION_MANIFEST.json')
    for p,r in mf['files'].items():
        check(matches(raw(T+p),r),p)
    snap=read(T+'MAIN_SOURCE_SNAPSHOT_489409ae.json')
    scope=read(T+'MAIN_IMPLEMENTATION_AUDIT_SCOPE_489409ae.json')
    diff=read(T+'MAIN_DELTA_TO_489409ae.json')
    check(mf['source_ref']==snap['ref']==scope['ref']==diff['observed_main'],'snapshot identity')
    sn=rowmap(snap['files'])
    rs=rowmap(scope['fully_read_changed_rust'])
    oth=rowmap(scope['other_deep_reads'])
    check(not rs.keys()&oth.keys() and all(sn[k]==r for k,r in (rs|oth).items()),'deep subset')
    outside=rowmap(diff['outside_current_research'])
    exc=rowmap(diff['excluded_current_research'])
    check(sn.keys()<=outside.keys() and not outside.keys()&exc.keys(),'path domains')
    check({p for p in outside|exc if p.endswith('.rs')}==rs.keys(),'Rust scope')
    cites=re.findall(r'/blob/([a-f0-9]{40})/([^)]+)',raw(T+'MAIN_IMPLEMENTATION_AUDIT_489409ae_ZH.md').decode())
    check(all(ref==snap['ref'] for ref,p in cites),'fixed citation')
    check(len(cites)==len(set(cites)),'unique citations')
    missing=[p for ref,p in cites if p not in sn]
    check(missing==['codex-rs/hepta-agentd/src/research_joint_portfolio.rs'] and missing[0] not in outside|exc,'scope of cited adapter')
    d['citations']={'count':len(cites),'deep_matches':sum(p in rs or p in oth for ref,p in cites),'not_listed':[p.split('/')[-1] for p in missing]}
    ids,rows,drifts={},[],{}
    for p,r in (outside|exc).items():
        sources={i:blob(raw(p,i)) for i in ARCHIVES if source(i,p).is_file()}
        hit=[i for i,h in sources.items() if h==r['new_blob']]
        check(hit,p)
        b=raw(p,hit[-1])
        tag=p.split('/')[0]
        if p in rs:
            tag='test' if p.endswith('_tests.rs') else 'impl'
        check(tag!='codex-rs','unclassified')
        last=max(sources)
        change=(sources[last]!=r['new_blob'])
        if change:
            drifts[p.split('/')[-1]]=[len(rows),r['new_blob'],sources[last]]
        if p in sn:
            check(matches(b,sn[p]) and len(b.splitlines())==sn[p]['lines'] and blob(b)==sn[p]['git_blob'],p)
        old=(r['old_blob'] in sources.values()) if r['status']=='M' else None
        check((r['status']=='A')==(r['old_blob']=='0'*40),'old blob presence')
        rows.append([int(p in exc),tag,ids.setdefault(blob(b),len(ids)),old,2 if p in rs or p in oth else int(p in sn),int(change),len(b) if p in sn else 0,len(b.splitlines()) if p in sn else 0])
    pins=[]
    for p,r in diff['fixed_hcsn_dependencies'].items():
        check(r['unchanged'] and blob(raw(p,359))==r['old_blob']==r['new_blob'],p)
        pins.append(r['new_blob'])
    fmt=read(V+'FINAL_FIX_FORMAT_OBSERVATION.json')
    typed=[]
    for p,h in fmt['typed_update_final_sources_verified'].items():
        check(sha(raw(p,420))==h,p)
        typed.append([p.split('/')[-1],sn.get(p,{}).get('sha256'),h])
    d['scope']={'ref':snap['ref'],'base':diff['base_hcsn_commit'],'publication_members':len(mf['files']),
        'rows':rows,'drift':drifts,'pin_blobs':pins,'typed':typed,
        'format':[fmt['exit_code'],fmt['rust_paths_before'],fmt['rust_paths_after'],fmt['rust_set_before_sha256']==fmt['rust_set_after_sha256'],len(fmt['changed_paths']),fmt['rust_tests_run']],
        'new_runs':[diff['scientific_executions'],scope['new_test_execution_claim']],
        'claim':[scope[k] for k in ('immutable_snapshot_file_count','fully_read_changed_rust_file_count','fully_read_changed_rust_lines','fully_read_changed_rust_bytes')]}
    # Verify path sets, report identities, and the frozen V3 run.
    groups={}
    batches={}
    for k in ['MOMENT_RISK_V2','ASSESSMENT_SUMMARY_V2','CI_INPUT_V2','MOMENT_RISK_V3']:
        v=read(V+'GIT_DELIVERY_'+k+'.json')
        i=452 if k.endswith('V3') else 443
        refs=head if i==452 else prev
        stages=[x['paths'] for x in v['commits']]
        members=[p for stage in stages for p in stage]
        check(len(set(members))==len(members),'unique stage paths')
        for p in members:
            b=raw(p,i)
            check(blob(b)==refs[p]['sha'] and len(b)==refs[p]['size'],p)
        if 'frozen_paths' in v:
            check(set(members)==rowmap(v['frozen_paths']).keys(),k)
            check(v['readback']==dict(observed_main=v['commit'],verified_files=len(members),commits=len(stages)),k)
            for r in v['frozen_paths']:
                b=raw(r['path'],i)
                check(matches(b,r) and blob(b)==r['sha'],r['path'])
        else:
            check(v['readback_head']==v['final_commit'] and v['all_19_file_blobs_verified'],k)
        stagesize=[len(x) for x in stages]
        groups[k]={'base':v.get('base',v.get('expected_base')),'final':v.get('commit',v.get('final_commit')),
                   'stages':stagesize,'unique_blobs':len({refs[p]['sha'] for p in members})}
        batches[k]=set(members)
    d['deliveries']=groups
    d['prior_union']=len(set.union(*(batches[k] for k in batches if k.endswith('V2'))))
    ci=BASE+'ci_input_v2/'
    files=read(ci+'EVIDENCE_MANIFEST.json',443)['entries']
    normalized={ci+p if ci+p in prev else ci+p+'.gz' for p in files}
    freeze=read(ci+'SOURCE_FREEZE.json',443)
    for p,v in freeze['owned_source'].items():
        check(matches(raw(p,443),v),p)
    previous_set=normalized|set(freeze['owned_source'])|{ci+'EVIDENCE_MANIFEST.json',ci+'PACKAGING.json'}
    check(batches['CI_INPUT_V2']==previous_set|{ci+'PACKAGING.md'},'expanded evidence scope')
    d['extra_packaging_record']=len(batches['CI_INPUT_V2']-previous_set)
    d['earlier_ci_freeze']=freeze['base_main']
    p2=BASE+'moment_risk_v2/SOURCE_MANIFEST.json'
    p3=M+'SOURCE_MANIFEST.json'
    m2=read(p2,443)
    m3=read(p3)
    for name,m,p,i in [('MOMENT_RISK_V2',m2,p2,443),('MOMENT_RISK_V3',m3,p3,452)]:
        for r in m['entries']:
            check(matches(raw(r['path'],i),r),r['path'])
        extra=batches[name]-set(rowmap(m['entries']))
        check(extra==({p} if i==443 else {p,V+'MOMENT_RISK_V3_REVIEW.md'}),name)
        check(set(rowmap(m['entries']))<=batches[name],name)
    report=raw(V+'MOMENT_RISK_V2_REVIEW.md')
    check(sha(report[:20371])==m3['static_review_prefix_sha256'],'review prefix')
    d['review_prefix_bytes']=[20371,len(report)]
    protocol=read(M+'PRE_RUN_PROTOCOL.json')
    check(protocol['v2_manifest_sha256']==sha(raw(p2,443))==m3['v2_baseline']['manifest_sha256'],'V2 manifest')
    check(protocol['v2_source_sha256']==sha(raw(E+'moment_ndu_risk_20261229/moment_risk_v2.py',443))==m3['v2_baseline']['source_sha256'],'V2 origin')
    check(protocol['v2_commit']==groups['MOMENT_RISK_V2']['final']==m3['v2_baseline']['publication_commit'],'V2 commit')
    q=M+'unit_v3_run1/'
    run=read(q+'EXECUTION.json')
    for p,r in run['sources_before_execution'].items():
        check(matches(raw(p),r) and raw(p)==raw(q+'sources/'+p),p)
    for p,r in run['streams'].items():
        check(matches(raw(q+p),r),p)
    out=read(q+'stdout.log')
    log=raw(q+'stderr.log').decode()
    keys=re.findall(r'^(test_\w+) .* \.\.\. ok$',log,re.M)
    tests=raw(E+'moment_ndu_risk_20261229/moment_risk_v3_tests.py').decode()
    check(sorted(keys)==sorted(re.findall(r'^    def (test_\w+)\(',tests,re.M)) and log.endswith('\nOK\n'),'methods')
    ex=m3['execution']
    check(ex['unit_methods']==out['methods']==len(set(keys)) and ex['saved_high_precision_observations']==len(out['observations']),'method count')
    check(out['all_passed'] and ex['all_passed'] and not any(out[k] or ex[k] for k in ('failures','errors','skipped')),'suite')
    d['run']={'entry_counts':[len(m2['entries']),len(m3['entries'])],
      'frozen':[len(run['sources_before_execution']),len(run['streams']),run['v2_frozen_files']],
      'exit':[run['exit_code'],run['timed_out'],run['sources_unchanged_after_execution'],run['v2_frozen_bytes_unchanged_after_execution']],
      'reruns':[ex['old_128_case_suite_rerun'],ex['old_v2_unit_suite_rerun']],
      'prior':[m2['execution']['unit_methods_passed'],m2['execution']['compatibility_cases_passed']],
      'local_cpu':[run['elapsed_seconds'],float(re.search(r'Ran \d+ tests in ([\d.]+)s',log)[1])],
      'methods':len(keys),'digits':[protocol['precision_decimal_digits'],out['high_precision_digits']],
      'ulp_threshold':protocol['reference']['selected_case_root_error_ulps_maximum']}
    fields=['mean','variance','reward','dt','rho','curvature','beta']
    pair={}
    for key in ('large_coefficients','sqrt_cancellation'):
        j=read(M+'v2_counterexamples/'+key+'.json')
        check(j['source_sha256']==protocol['v2_source_sha256'] and j['source_manifest_sha256']==protocol['v2_manifest_sha256'] and j['numerical_inputs_executed']==1,'V2 identity')
        pair[tuple(j['input'][k] for k in fields)]=[j['v2_result']['value'],j['reference']['root'],j['error_in_reference_binary64_ulps']]
    d['cases']=[]
    for item in out['observations']:
        args=tuple(item['input'][k] for k in fields)
        r=item['result']
        check(r['working_precision_decimal_digits']==d['run']['digits'][0],'precision')
        d['cases'].append([args,r['value'],item['reference_root'],item['root_error_ulps'],r['implicit_residual'],pair.get(args)])
    enc=read(V+'ENCODER_ABSTRACTION_REVIEW.json')
    for p,r in enc['file_identities'].items():
        check(matches(raw(E+'encoder_abstraction_20261229/'+p,431),r),p)
    check(enc['original_receipt']==read(E+'encoder_abstraction_20261229/RUN_RECEIPT_LOCAL_V1.json',431),'same archival run')
    d['encoder']=[len(enc['file_identities']),enc['finite_models'],enc['scientific_executions_in_this_review'],enc['training_steps_in_this_review']]
    # Static carry-over, not re-execution.
    old=pinned('work436/results436.json','3329c30955eabb9ff1c19232c34e0c0dcf5088aae2cd6825070e924a3ec2163d')['ci']
    earlier=pinned('work445/results445.json','fe33109fdc3a9c4af3fe42fd5518e210f70558d5cd18b800684e9c0aec255402')
    first=pinned('work445/inputs445.json','a7bb4530663c05d8b8a4bce36bed1b8eab345403e1929b299864e50a9929ed79')
    follow=read(V+'EIGHT_MODULE_CI_FOLLOWUP.json')
    check(sha(raw(W,431))==old['workflow'] and follow['head_sha']==old['commit'] and follow['conclusion']=='success' and follow['status']=='completed','fixed CI')
    rec,=[x for x in old['archives'] if x['run']==follow['run_id']]
    d['ci']={'previous_run':[rec['run'],follow['head_sha'],rec['passed'],rec['sections']],
        'workflow_sha256':[sn[W]['sha256'],old['workflow'],sha(raw(W,443))],
        'later_local_only':[earlier['head'],earlier['ci']['tests'],earlier['ci']['selection'],earlier['ci']['registered']],
        'earlier_review_paths':earlier['indexed_objects']}
    candidate=pinned('work446/results446.json','6b41bf731fc2383e0f8f92f59425b0acd97440dbd3ac7e82229b8a9d4139f222')
    test=candidate['test_path']
    check(candidate['commit']==earlier['head'] and test in freeze['owned_source'],'same local original')
    pair=candidate['observations']['one_unmaterialized_blob']
    d['p446']={'test_blob_from_delivery':blob(raw(test,443)),'candidate':candidate['candidate']['blob'],
        'local_counts':[[pair[x]['passed'],pair[x]['checks']] for x in ('original','candidate')],
        'hosted_cause_confirmed':candidate['hosted_cause_confirmed'],
        'hosted_candidate_verified':candidate['hosted_candidate_verified'],
        'numeric_executed':candidate['numerical_qualification_executed']}
    a=read(BASE+'assessment_summary_v2/SOURCE_MANIFEST.json',443)['execution']
    check(a['combined_triggered_passed']==earlier['actor']['overall_post_at_target'] and a['untriggered']==earlier['actor']['unchanged_within_trigger'],'prior controller')
    d['prior_actor']=[a['heldout_triggered_passed'],a['known_triggered_passed'],a['untriggered'],earlier['actor']['seeds_pass_raw']]
    d['prior_overlap']=first['moment']['boundary'][:2]
    print(json.dumps(d,sort_keys=True,separators=(',',':')))

if __name__=='__main__':
    project()
