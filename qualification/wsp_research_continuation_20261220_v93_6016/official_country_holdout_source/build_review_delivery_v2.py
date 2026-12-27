"""One-time indexing only. Never downloads, evaluates, or reruns the data audit."""
from pathlib import Path
import hashlib
import json
import os
import re

ROOT = Path(__file__).resolve().parent
PREFIX = 'qualification/wsp_research_continuation_20261220_v92_6016/official_country_holdout_source'


def pin(path):
    b = path.read_bytes()
    return {'path': str(path.relative_to(ROOT)), 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def save(name, obj):
    with (ROOT / name).open('x') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def main():
    old = ROOT.parent / 'wsp_icl_ablation_v3/analysis/SwiGLU_Three_Slice_Exact_Interactions_ZH.md'
    oldb = old.read_bytes()
    assert len(oldb) == 7059 and hashlib.sha256(oldb).hexdigest() == '1d57f919cca55c112baf131c210264856e9a02471264d2427b0752b55af13840'
    d8 = ROOT.parent / 'wsp_E3_eight_subsets_v90/public_actual_v92/COMPACT_ACTUAL_RESULT.json'
    d8b = d8.read_bytes()
    assert hashlib.sha256(d8b).hexdigest() == '68edb63c08dc3c1db0c7bf09300cbfcb0b2e04a720ad3a9beec529d5a38d21d3'
    public_names = [
      'REVIEW_README_ZH.md', 'OFFICIAL_SOURCE_ENTITY_EXCLUSION_REPORT_ZH.md',
      'SWIGLU_FIXED_INPUT_BOOLEAN_BRIDGE_ZH.md', 'COMPACT_RESULT.json',
      'fetch_public_batch.py', 'fetch_primary_batch_v2.py', 'analyze_official_source.py',
      'MANUAL_ENTITY_CROSSWALK_REVIEW.json', 'DATA_QUALITY_REVIEW_POLICY.json',
      'DATA_AUDIT_SOURCE_FREEZE.json', 'DATA_AUDIT_EXECUTION_INTENT.json',
      'DATA_AUDIT_EXECUTION_RESPONSE.json', 'DATA_AUDIT_TOOL_RESPONSE.json',
      'DATA_AUDIT_TOOL_FINAL.json', 'ALIAS_JOIN_SUPPLEMENT.json',
      'ALIAS_JOIN_SUPPLEMENT_SOURCE.py', 'ALIAS_JOIN_SUPPLEMENT_RETENTION.json',
      'REQUEST_LINEAGE.json', 'INITIAL_PUBLIC_GET_REQUEST.json',
      'analysis_v1/SOURCE_IDENTITIES.json', 'analysis_v1/TRANSPORT_RECEIPT_PROJECTION.json',
      'build_review_delivery_v2.py']
    public_names += [p.name for p in ROOT.glob('*_REQUESTS*.json') if not p.name.endswith('_RESULT.json')]
    public_names = sorted(set(public_names))
    files = []
    for name in public_names:
        p = ROOT / name
        item = pin(p)
        text = p.read_text()
        patterns = (r'(?:ARRAffinity|session_token|api_key)=[A-Za-z0-9_-]{12,}', r'Authorization: Bearer\s+[A-Za-z0-9._-]+', r'/home/[a-zA-Z_][a-zA-Z0-9_.-]*/')
        assert not any(re.search(pattern, text) for pattern in patterns)
        files.append({'source': str(p), 'destination': name, 'repository_relative_path': PREFIX + '/' + name,
          'bytes': item['bytes'], 'sha256': item['sha256']})
    save('PUBLICATION_WHITELIST.json', {'schema':'official-source-and-static-proof-public-whitelist-v1',
      'git_repository':'hepta-private-ci','git_publisher':'root','proposed_repository_prefix':PREFIX,
      'mapping_status':'Proposed; root may choose the next increment prefix without changing payload bytes.',
      'file_count':len(files),'total_files':len(files),'total_bytes':sum(x['bytes'] for x in files),'files':files,
      'private_exclusions':['raw/ complete third-party originals','BROWSER_PRIMARY_VIEWS.json complete retrieved text','unfiltered GET response headers','analysis_v1/AUTHOR160_ENTITY_CROSSWALK.json','analysis_v1/NEW35_ENTITY_AND_CAPITAL_BINDINGS.json','analysis_v1/NEW35_FULL_ALIAS_RECORDS.private.json','analysis_v1/CONDITIONAL_34_AND_FIRST32_PROPOSAL.json','analysis_v1/RESULT.json full structured source audit'],
      'public_summary_not_full_original_data':True,'no_duplicate_public_tree_created':True,
      'new_scientific_or_data_audit_reruns_in_packaging':0})
    exclude={'PRIVATE_EVIDENCE_INDEX.json','READY_FOR_ROOT_REVIEW.json'}
    evidence=[pin(p) for p in sorted(ROOT.rglob('*')) if p.is_file() and p.name not in exclude and '__pycache__' not in p.parts]
    save('PRIVATE_EVIDENCE_INDEX.json',{'schema':'official-source-review-exact-files-v1','files':evidence,
      'file_count':len(evidence),'total_bytes':sum(x['bytes'] for x in evidence),'index_excludes_itself_and_ready_to_avoid_circular_hashes':True,
      'library_status':'No new Library call; known quota failure preserved. Full files remain in workspace; no duplicate ZIP created.',
      'previous_reference_inputs':[{'path':str(old),'bytes':len(oldb),'sha256':hashlib.sha256(oldb).hexdigest()}, {'path':str(d8),'bytes':len(d8b),'sha256':hashlib.sha256(d8b).hexdigest()}]})
    entry_names=['REVIEW_README_ZH.md','OFFICIAL_SOURCE_ENTITY_EXCLUSION_REPORT_ZH.md','SWIGLU_FIXED_INPUT_BOOLEAN_BRIDGE_ZH.md','COMPACT_RESULT.json','analyze_official_source.py','DATA_AUDIT_SOURCE_FREEZE.json','analysis_v1/RESULT.json','analysis_v1/AUTHOR160_ENTITY_CROSSWALK.json','analysis_v1/NEW35_ENTITY_AND_CAPITAL_BINDINGS.json','analysis_v1/NEW35_FULL_ALIAS_RECORDS.private.json','analysis_v1/CONDITIONAL_34_AND_FIRST32_PROPOSAL.json','PUBLICATION_WHITELIST.json','PRIVATE_EVIDENCE_INDEX.json']
    save('READY_FOR_ROOT_REVIEW.json',{'schema':'official-country-source-and-swiglu-bridge-ready-v1',
      'status':'Source research and static proof completed; no executable new test approved or launched.',
      'entry_files':[pin(ROOT/n) for n in entry_names],
      'findings':{'new_entities_after_full_author160':35,'conservative_unamended_pool':30,'explicit_data_amendment_proposal_pool':34,'conditional_m49_first32_preview':32,'raw_alias_records':257,'cross_parent_name_id_collisions':0,'structural_checks_passed':2192,'data_audit_failures':0},
      'open_conditions':['Dataset-specific reuse status is not an assumed CC license','Complete exposure/endpoint pins remain root-owned','Conditional label amendments are not silently substituted into raw source','Tokenizer admission and new scientific source/plan not executed'],
      'new_target_editor_candidate_DAG_backward_calls':0,'C_quality_read':False,'original_D8_public82_untouched':True,
      'full_private_evidence_bytes':sum(x['bytes'] for x in evidence),'public_files':len(files),'public_bytes':sum(x['bytes'] for x in files)})
    print(json.dumps({'ready':pin(ROOT/'READY_FOR_ROOT_REVIEW.json'),'public_files':len(files),'public_bytes':sum(x['bytes'] for x in files),'evidence_files':len(evidence),'evidence_bytes':sum(x['bytes'] for x in evidence)},ensure_ascii=False))


if __name__ == '__main__':
    main()
