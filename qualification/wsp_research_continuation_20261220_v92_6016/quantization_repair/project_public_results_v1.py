"""Explicit public projections; never republishes private checkpoints or states."""
from pathlib import Path
import hashlib
import json

B = Path(__file__).resolve().parent
sources = {
    'solve': ('54347f7bba436dd07616dd7c5b786dfc31c32d32a7b315fb1e5593e2c1401e04', [
        'schema','completed','eligible','classification','termination_reason','parent_center',
        'storage','target','counts','constant_safety_comparisons','safety_comparisons',
        'constraints_never_deleted','guarded_scan_passed','minimum_norm_optimality_proved',
        'endpoint','solver_CPU_seconds','solver_wall_seconds','whole_process_CPU_seconds',
        'CPU_seconds','wall_seconds','peak_rss_kib','io_counts','new_worlds',
        'neural_gradient_steps','confirmation_worlds_read','production_writes',
        'all_observed_inputs_unchanged']),
    'evaluation': ('6607110bbf714987fd85b20c8e0aa851a0f612ecd1a45c9a1c69825c13494c36', [
        'schema','completed','eligible','classification','scope','actual_gate','quality_by_law',
        'counts','comparison_display','candidate_model_binding','solve_result_binding',
        'whole_process_CPU_seconds','CPU_seconds','wall_seconds','peak_rss_kib','io_counts',
        'new_worlds','neural_gradient_steps','solver_calls','confirmation_worlds_read',
        'independent_confirmation','information_matched_Adam_comparison',
        'production_adoption','production_writes','all_observed_inputs_unchanged']),
}
bindings = []
for stage, (expected, keys) in sources.items():
    p = B/(stage+'_actual')/'RESULT.json'
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    original = json.loads(raw)
    assert all(k in original for k in keys)
    projection = {'schema':'wsp-v92-original-result-public-projection-v1',
                  'original':{'bytes':len(raw),'sha256':expected},
                  'is_complete_original_file':False,
                  'selected_original_fields':{k:original[k] for k in keys},
                  'excluded':'private input path ledger, state-comparison identifiers, complete checkpoints and raw state/weight arrays'}
    q = p.with_name('RESULT.public.json')
    q.write_text(json.dumps(projection,ensure_ascii=False,indent=2)+'\n')
    bindings.append({'path':str(q.relative_to(B)),'bytes':len(q.read_bytes()),
                     'sha256':hashlib.sha256(q.read_bytes()).hexdigest(),
                     'original_bytes':len(raw),'original_sha256':expected,'selected_fields':keys})
binding = {'schema':'wsp-v92-explicit-public-projection-binding-v1',
           'repository':'TrillionniumFoundation/hepta-private-ci','repository_public_verified':True,
           'projections':bindings,
           'private_archive':{'filename':'COMPLETE_ORIGINALS.private.tar.gz','bytes':4220764,
             'sha256':'7068969e01ff5ac940b7253d2bb2f3b29e16fe79cfc8c82fa7aaa853b842ca1d',
             'original_files':221,'original_bytes':8763340,'complete_member_bytes_verified':True,
             'published_to_public_GitHub':False},
           'source_requires_private_pinned_inputs_for_full_rerun':True,
           'new_scientific_calls':0}
(B/'PUBLIC_PROJECTION_BINDING.json').write_text(json.dumps(binding,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'projections':len(bindings),'new_science':0}))
