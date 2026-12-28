"""Assemble only explicitly reviewed public files; root is the sole publisher."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
OUT = HERE/'publication_tree'
PREFIX = 'qualification/wsp_research_continuation_20261220_v92_6016'
CURRENT = 'qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
BASE = '0165888e00d3cd32848626a44a520ab24be93874'
TREE = 'dd10f9ba803ac5118b2b842be0f1873cdb50116e'
entries = []

def add(source, name, expected=None, canonical=False):
    source = Path(source)
    assert source.is_file() and not source.is_symlink(), source
    raw = source.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if expected:
        assert (len(raw),sha) == (expected['bytes'],expected['sha256']),source
    target = name if canonical else PREFIX+'/'+name
    assert not Path(target).is_absolute() and '..' not in Path(target).parts
    assert target not in {x['path'] for x in entries}
    dest = OUT/target
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb') as f: f.write(raw)
    entries.append({'path':target,'source':str(source),'bytes':len(raw),'sha256':sha,
        'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()})

OUT.mkdir(exist_ok=False)
q = ROOT/'root_wsp_v92_quantization'
root_names = [
    'RESULT_REPORT_ZH.md','METHOD_AND_PROTOCOL_ZH.md','solve_rn32_margin_v1.py',
    'evaluate_rn32_margin_v1.py','repair_common_v1.py','exact_f32_round.py',
    'frozen_precision_v91.py','guard_derivation_v1.py','GUARD_DERIVATION_ACTUAL.json',
    'SOURCE_FREEZE.json','posthoc_analysis_v1.py','render_retained_results_v1.py',
    'project_public_results_v1.py','PUBLIC_PROJECTION_BINDING.json',
    'ROOT_ARCHIVE_VALIDATION.json','SUMMARY.json','QUALITY_TABLE.md',
    'REPORT_RENDER_RECEIPT.json','FIGURE_FIRST_RENDER_RECEIPT.json',
    'solve_actual/RESULT.public.json','solve_actual/FINALIZATION.json',
    'evaluation_actual/RESULT.public.json','evaluation_actual/FINALIZATION.json',
    'posthoc_actual/RESULT.json','posthoc_actual/NDU_FRONTIERS.json',
    'posthoc_actual/PER_WORLD_COMPARISON.json',
]
for name in root_names: add(q/name,'quantization_repair/'+name)
for p in sorted((q/'figures').iterdir()): add(p,'quantization_repair/figures/'+p.name)
peer = ROOT/'neuron_fkeep_v85_recovery_v89/joint_q8_candidate_v94/peer_review_quantization_v92'
for p in sorted(peer.glob('*')):
    if p.is_file() and p.suffix in ('.json','.md'):add(p,'quantization_repair/peer_review/'+p.name)

wmap = ROOT/'wsp_E3_eight_subsets_v90/PUBLIC_ACTUAL_WHITELIST_V92.json'
for e in json.loads(wmap.read_text())['files']:
    target = e['repository_relative_path']
    assert target.startswith(PREFIX+'/')
    add(e['source'],target[len(PREFIX)+1:],e)
add(wmap,'public_maps/D8_PUBLIC_WHITELIST.json')
failmap = ROOT/'wsp_D8_desktop_fallback_v91/recovery_v3/PUBLIC_FAILURE_WHITELIST.json'
for e in json.loads(failmap.read_text())['files']:
    target = e['repository_relative_path'].split('/D8_environment_recovery_v3/',1)[1]
    add(e['source'],'D8_environment_recovery_v3/'+target,e)
add(failmap,'public_maps/D8_V3_FAILURE_WHITELIST.json')
hmap = ROOT/'root_wsp_v72/native_cohort3072_v76/hia_owned_bridge_v86_recovered/f64_target012_source_plan_v10/PUBLICATION_TARGET_MAP_V92.json'
for e in json.loads(hmap.read_text())['files']:
    add(e['source'],e['target_relative_to_v92_root'],e)
add(hmap,'public_maps/HIA_F64_PUBLIC_WHITELIST.json')
nmap = ROOT/'neuron_fkeep_v85_recovery_v89/joint_q8_candidate_v94/configured_host_successor_v95/public_closeout_v95/PUBLIC_WHITELIST.json'
for e in json.loads(nmap.read_text())['entries']:
    add(e['source_path'],e['repository_path'],e)
add(nmap,'public_maps/NEURON_V95_PUBLIC_WHITELIST.json')
n96 = ROOT/'neuron_v96_static_proposals'
for e in json.loads((n96/'PUBLIC_WHITELIST.json').read_text())['entries']:
    add(n96/e['path'],e['public_path'],{'bytes':e['size_bytes'],'sha256':e['sha256']})
add(n96/'PUBLIC_WHITELIST.json','public_maps/NEURON_V96_STATIC_WHITELIST.json')
add(HERE/'LATEST_PRIMARY_FINDINGS_ZH.md','literature/LATEST_PRIMARY_FINDINGS_ZH.md')
for p in sorted(HERE.glob('*ROOT_REVIEW.json')):add(p,'root_reviews/'+p.name)
for name in ('README.md','CANONICAL_UPDATE_BINDING.json'):
    add(HERE/'publication_document'/name,name)
add(HERE/'publication_document'/Path(CURRENT).name,CURRENT,canonical=True)
for name in ('assemble_publication.py','build_canonical_v92.py'):
    add(HERE/name,'publication_source/'+name)
manifest = {'schema':'hepta-wsp-publication-v92','base_commit':BASE,'base_tree':TREE,
    'public_repository':True,'private_original_archives_published':False,
    'file_count_excluding_this_manifest':len(entries),
    'bytes_excluding_this_manifest':sum(x['bytes'] for x in entries),
    'files':[{k:v for k,v in x.items() if k!='source'} for x in sorted(entries,key=lambda x:x['path'])],
    'scientific_rerun_by_assembly':False,'format_receipt_added_after_actual_command':True}
mp = HERE/'PUBLICATION_MANIFEST.json'
mp.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
add(mp,'PUBLICATION_MANIFEST.json')
(HERE/'PUBLICATION_MAP.private.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'files':len(entries),'bytes':sum(x['bytes'] for x in entries),
                  'manifest_sha256':hashlib.sha256(mp.read_bytes()).hexdigest()}))
