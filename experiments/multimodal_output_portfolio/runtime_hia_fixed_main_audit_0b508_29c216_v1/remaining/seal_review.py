"""Create-only metadata seal for the completed read-only fixed-main review."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'runtime_hia_latest_hia_main_f62e010_v1'

def identity(path):
    raw=path.read_bytes()
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def relative_pin(path):
    obj=identity(path);obj['path']=str(path.relative_to(ROOT));return obj

def write(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    p=ROOT/name
    with p.open('xb')as f:f.write(raw)
    return relative_pin(p)

readback=json.loads((ROOT/'READBACK_118.json').read_text())
evidence=json.loads((ROOT/'saved_readback_v1/RESULT.json').read_text())
joins=json.loads((ROOT/'metadata_readback_v2/RESULT.json').read_text())
prior=json.loads((OLD/'FINAL_REVIEW.json').read_text())
assert evidence['passed'] is True and joins['passed'] is True
entries=[]
for row in readback['entries']:
    path=row['path'];suffix=Path(path).suffix
    if suffix=='.py':method='Full source/test semantic review; saved AST only; no module import or test execution.'
    elif suffix=='.md':method='Full prose/formula and stated evidence-boundary review.'
    elif suffix=='.json':method='Full strict JSON decode/traversal; source/identity/outcome fields reviewed; selected saved-value joins independently checked.'
    elif suffix in ('.zip','.npz'):method='Full original bytes, every archive member CRC/EOF/SHA; nested NPY/JSON decoded; selected saved arrays and aggregates independently checked.'
    elif suffix=='.npy':method='Complete bounded NPY header and raw payload decode; dtype/shape/finite values, content identity and manifest routing checked.'
    elif suffix=='.patch':method='Full unified diff read against previously read numerical/reporting source boundary.'
    elif suffix=='.svg':method='Complete UTF-8/XML parse; all chart text and source-data purpose reviewed; no new plot execution.'
    else:method='Complete original UTF-8 log read; historical run evidence only.'
    entries.append(dict(repository_path=path,local='canonical/'+path,bytes=row['bytes'],sha256=row['sha256'],
                        git_blob_sha=row['blob_sha'],original_tool='fetch/F%03d.tool.json'%row['id'],
                        changed_in_pair=True,read_method=method))
readlist=write('READ_LIST.json',dict(schema='runtime-hia.fixed-main-remaining-read-list.v1',
          base=joins['coverage']['base'],fixed_main=joins['coverage']['head'],body_count=118,
          body_bytes=3694248,all_current_delta_bodies_now_read=True,all_repository_bodies_read=False,
          latest_live_HEAD_claim=False,previous_immutable_read_list=identity(OLD/'READ_LIST.json'),entries=entries))
scope=write('UNREAD_SCOPE.json',dict(schema='runtime-hia.fixed-main-remaining-scope.v1',
          changed_paths_unread_in_fixed_pair=[],changed_paths_unread_count=0,
          complete_repository_claim=False,live_runtime_claim=False,
          external_or_unchanged_items_not_fullread=[
              'Unchanged main bodies outside the nine explicitly read dependencies.',
              'foundation_20261227/compact.py, model.py and program.py bodies; original pins only in this two-report closure.',
              'Full other-branch/cross-repository sources and results mentioned in BRANCH_FOLLOWUP_INVENTORY; 300-path historical comparison cap remains.',
              'Large direct-event and old-grid parameter chunks retained on author hosts.',
              'Three direct-event full forward numerical_outputs.npz files.',
              'Session baseline/prefix/resumed NPZ and snapshot NPZ original bytes.',
              'Reporting-v2 smoke and injected-failure raw NPZ original bytes.',
              'Old three-scale Cell-task full scenario NPZ files; complete budget five-arm 80-NPZ archive IS read.',
              'Old 56-trajectory per-scale physical evaluation arrays not included in fixed Git delta.',
              'Current HIA live manifest, host state, installed toolchains and CI execution.'
          ],reviewer_peer=dict(repo_audit_budget_peer='NOT_PERFORMED; sibling had parent-priority work',
                               inherited_prior_reports_unchanged=True)))
findings=[
 dict(id='F01',classification='finite-saved-task-improvement-with-negative-cases',
      statement='New budget candidate mean is 0.168090669640927 versus zero 0.1689762863303112; four wins/twelve losses and positive median difference retained.',
      evidence='saved_readback_v1/RESULT.json'),
 dict(id='F02',classification='old-negative-results-preserved',
      statement='All three old-grid Cell cohorts have zero lower mean cost than every active arm; successful execution is not a quality adoption gate.',
      evidence='metadata_readback_v2/RESULT.json'),
 dict(id='F03',classification='source-contract-scope',
      statement='Budget controller is a stored-F32 known-plant constant-command surrogate with causal public inputs, not a solved general NDU portfolio controller.',
      evidence='canonical/tools/hcsn/foundation_20261227/budget_controller.py'),
 dict(id='F04',classification='verified-local-rule-evidence',
      statement='Sparse original1974 samples/1846 exact unaffected rows/60 parameters+9routing buffers are read back; rule targets are supplied programmer rules, not learned semantic knowledge.',
      evidence='saved_readback_v1/RESULT.json'),
 dict(id='F05',classification='historical-version-identity',
      statement='v1/v1.1/v1.2 continuation evidence and ten rejection/output fields bind their distinct source contracts; underlying session NPZ not retrieved.',
      evidence='metadata_readback_v2/RESULT.json'),
 dict(id='F06',classification='future-complete-retention-gap',
      statement='Cell/budget/sparse returns can precede persistence/assertion failure; recording-v2 dense-qualifier tests do not repair these other modules.',
      evidence='canonical/tools/hcsn/foundation_20261227/budget_task.py'),
 dict(id='F07',classification='future-byte-equality-interface-gap',
      statement='Historical head install labels based on np.array_equal are not general raw-bit equality for signed zero; saved unaffected rows independently match raw bytes.',
      evidence='metadata_readback_v2/RESULT.json'),
 dict(id='F08',classification='integration-not-complete',
      statement='No changed production codex-rs path or admitted768/S400-to32 projection/full NDU reverse/Cell owner/HIA floating graph port occurs in this fixed delta.',
      evidence=str(OLD/'INTEGRATION_MAP.json'))
]
write('FINDINGS.json',findings)
report=write('FINAL_REVIEW.json',dict(schema='runtime-hia.fixed-main-complete-delta-review.v1',
    status='COMPLETE_FOR_FIXED_176_PATH_DELTA_WITH_EXPLICIT_EXTERNAL_LIMITS',
    coverage=joins['coverage'],prior_immutable_handoff=identity(OLD/'HANDOFF.json'),
    new_read_list=readlist,unread_scope=scope,report=relative_pin(ROOT/'REVIEW_ZH.md'),
    saved_evidence=dict(result=relative_pin(ROOT/'saved_readback_v1/RESULT.json'),checks=15697,
                        metadata_joins=relative_pin(ROOT/'metadata_readback_v2/RESULT.json'),metadata_checks=569,
                        total_completed_check_items=16266,scientific_experiments_added=0,
                        archives=92,archive_members=1019,NPY_arrays=919,JSON_documents_including_members=74,
                        fully_decoded_numeric_or_boolean_words=556750,fully_decoded_all_elements=568930,
                        budget_trajectories=80,budget_saved_steps=5120),
    source_scope=dict(new_python_AST_only=21,static_test_definitions=62,source_test_protocol_files=23,
                      new_markdown_fullreads=8,all_37_python_across_two_reports_AST_only=True,
                      prior_six_actual_Rust_sources_read_no_compile=True),
    history_preserved=['First auditor v1 SyntaxError before any audit operation; v2 missing-parenthesis-only correction.',
                       'Metadata reader v1 exception after350 passing checks from version-label/path mismatch; v2 explicit recorded path map.',
                       'All original scientific success, negative outcome, injected failure and version/source identities unchanged.',
                       'Original prior67 report and prior118-unread snapshot preserved; closure recorded only here.'],
    findings=findings,Git_writes=0,H_calls=0,candidate_imports=0,native_model_or_CI_calls=0,
    current_main_CI_pass_claim=False,production_integration_completed_claim=False,
    frozen_CPU28_or_N7_modified=False,cryptanalysis_performed=False))
members=[]
for p in sorted(ROOT.rglob('*')):
    if p.is_file() and p.name not in ('DELIVERY_INDEX.json','HANDOFF.json') and '__pycache__' not in p.parts:
        members.append(relative_pin(p))
index=write('DELIVERY_INDEX.json',dict(schema='runtime-hia.main-remaining-delivery-index.v1',
     files=members,members=len(members),bytes=sum(x['bytes']for x in members),
     excludes=['No pycache','Index and handoff self-excluded from member set'],
     original_files_preserved=True,new_remote_operations='Pinned GitHub file reads only'))
handoff=write('HANDOFF.json',dict(schema='runtime-hia.main-remaining-handoff.v1',
      fixed_main=joins['coverage']['head'],base=joins['coverage']['base'],status='COMPLETE_FIXED_DELTA_REVIEW',
      main_report=relative_pin(ROOT/'REVIEW_ZH.md'),final_review=report,delivery_index=index,
      complete_body_coverage=relative_pin(ROOT/'metadata_readback_v2/COMPLETE_BODY_COVERAGE.json'),
      current_batch={'bodies':118,'bytes':3694248},combined={'changed_bodies':176,'total_bodies':185,'bytes':5189309},
      saved_checks={'main':15697,'metadata':569,'total':16266},
      original_scope='Only fixed pair176changed bodies fully closed, not all repository/latestmain/CI.',
      key_results=['80 original budget traces/5120 steps complete; mean improves slightly vs zero but4wins12losses.',
                   'All three original grid-model Cell tasks retain zero-action superior mean.',
                   'Sparse1974 samples/1846 exact unchanged rows and actual small checkpoint arrays fully decoded.',
                   'Session and dense-head metadata joins close; external fullmodel/forward/sessionNPZ limits explicit.',
                   'No automatic CPU28/N7, fullreverse, productionowner or floatingHIA integration.'],
      H_calls=0,Git_writes=0,candidate_imports=0,model_native_Rust_CI_calls=0,
      original_evidence_modified=False))
print(json.dumps(dict(handoff=handoff,index=index,report=report),sort_keys=True))
