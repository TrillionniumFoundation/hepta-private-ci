"""Aggregate immutable diagnostic receipts only; no model, training or new evaluation."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def main():
    p=ROOT/'actual_verified/output/RESULT.json';raw=p.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='3d5791c5edbbe465b772639a14ddc4d8681a650fdb55dbb90cef35bddbaae435'
    d=json.loads(raw);checks=d['checks'];assert d['passed'] and all(x['passed'] for x in checks)
    def maximum(term):return max(x.get('max_abs_error',0) for x in checks if term in x['name'])
    result={'schema':'hepta.pocket4.six-forward-actual-summary.v1','original_result_sha256':hashlib.sha256(raw).hexdigest(),
      'status':d['status'],'passed':d['passed'],'counts':d['counts'],'checks_total':len(checks),'checks_passed':sum(x['passed'] for x in checks),
      'historical_inputs':2,'model_endpoint_invocations':6,'historical_raw_PRICE_max_abs_error':maximum('_raw_saved_ROCM'),
      'historical_calibrated_PRICE_max_abs_error':maximum('_calibrated_saved_ROCM'),'historical_ACT_max_abs_error':maximum('_ACT_saved_ROCM'),
      'unmerged_last_layer_exact_checks':sum('original_unmerged_' in x['name'] for x in checks),
      'cached_parent_equals_full_parent_exact_checks':sum('saved_cached_parent_path_vs_full_parent_exact' in x['name'] for x in checks),
      'frozen_marker_representation_exact_checks':sum('frozen_marker_representation_exact' in x['name'] for x in checks),
      'frozen_pooled_prefix_exact_checks':sum('frozen_pooled_prefix_exact' in x['name'] for x in checks),
      'elapsed_worker_wall_seconds':d['elapsed_wall_seconds'],'resource_usage':d['resource_usage'],'runtime':d['runtime'],
      'cgroup_enforcement':d['cgroup_enforcement'],'memory_preflight':d['memory_preflight'],
      'actual_activation_array_count':d['activation_file']['array_count'],'activation_file':d['activation_file'],
      'measurements':d['measurements'],'model_weight_edits':0,'optimizer_steps':0,'backward_calls':0,'broker_orders':0,
      'fresh_holdout':False,'promotion_authority':False,'quality_improvement_measured':False,
      'current_child_no_saved_reference_on_these_rows':True,
      'scientific_scope':'Historical input/checkpoint/representation reconstruction and original forward-contract verification; not fresh evaluation or an edit-quality comparison.',
      'remaining_boundary':'Parent original training dataset bytes and independent future evaluation remain unavailable; no action, model or trade promotion.'}
    (ROOT/'ACTUAL_SUMMARY.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['status','checks_total','checks_passed','historical_raw_PRICE_max_abs_error','historical_calibrated_PRICE_max_abs_error','historical_ACT_max_abs_error','actual_activation_array_count']},sort_keys=True))
if __name__=='__main__':main()
