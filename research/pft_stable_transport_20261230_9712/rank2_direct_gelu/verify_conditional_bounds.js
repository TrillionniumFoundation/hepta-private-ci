"use strict";
function verify() {
 const n=770616n,d=2097152000n;
 const probability=(factor)=>({numerator:901n*(d-factor*n),denominator:901n*(d-factor*n)+99n*d});
 const p=probability(1n),conservative=probability(2n);
 const checks=[
 {id:"l1_l2_dimension_bound",passed:28n*28n>=768n},
 {id:"exact_coarse_error_numerator",passed:66n*28n*417n===n&&1000n*(2n**21n)===d},
 {id:"density_bound_integer_step",passed:3n**15n<2n**25n},
 {id:"positive_geometric_domains",passed:0n<n&&2n*n<d},
 {id:"shared_error_width_probability_above_point9",passed:10n*p.numerator>9n*p.denominator},
 {id:"conservative_double_error_above_point9",passed:10n*conservative.numerator>9n*conservative.denominator},
 {id:"error_below_log_lower_bound",passed:n*448n<5n*d}];
 return {schema:"hepta.rank2.conditional_exact_bounds.v1",checks,
 passed:checks.filter(x=>x.passed).length,total:checks.length,all_passed:checks.every(x=>x.passed),
 assumptions:{scale_at_most:"66",selected_width_at_most:"768",head_l2_at_most:"417/1000",positive_preactivation_floor:"11/2",ideal_target_probability:"901/1000"},
 error_upper:{numerator:n.toString(),denominator:d.toString()},
 shared_interval_probability_lower:{numerator:p.numerator.toString(),denominator:p.denominator.toString()},
 conservative_probability_lower:{numerator:conservative.numerator.toString(),denominator:conservative.denominator.toString()},
 decimal_displays_not_outward_rounded:{error:Number(n)/Number(d),shared_probability:Number(p.numerator)/Number(p.denominator),conservative_probability:Number(conservative.numerator)/Number(conservative.denominator)},
 raw_array_payload_example:{body_dense_f32_bytes:764*768*4,body_factors_f64_bytes:2*(768+764)*8,selected_rows_i64_bytes:764*8,full_head_f32_bytes:768*4,metadata_base_snapshot_transport_verification_costs_included:false},
 actual_candidate_constructed:false,native_model_forwards:0,distributed_runs:0,
 scope:"Conditional ideal-real rank-two theorem arithmetic; no stored or native candidate qualification"};
}
if(typeof module!=="undefined")module.exports={verify};
