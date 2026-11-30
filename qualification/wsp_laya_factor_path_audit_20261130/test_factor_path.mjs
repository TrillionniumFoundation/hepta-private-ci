import { factorPath } from "./factor_path.mjs";
import { dot32, word32 } from "../wsp_laya_real_margin_20261130/exact_margin.mjs";
function assert(ok,label){if(!ok)throw new Error(label);}
function integer(pair){return BigInt(pair.numerator)/BigInt(pair.denominator);}
export function runControls(){
 const rows=[];
 const rankOne=factorPath([[.5,-.25]],[[2],[-4]]);
 assert(rankOne.squared_path_amplification.numerator==="1"&&rankOne.squared_path_amplification.denominator==="1","rank-one path equality");
 assert(rankOne.effective_frobenius_squared.numerator==="25"&&rankOne.effective_frobenius_squared.denominator==="4","rank-one exact norm");
 assert(rankOne.cancelling_coordinates===0,"rank-one no cancellation");rows.push("rank_one_exact_path");
 const finite=factorPath([[2**24,1],[2**24,0]],[[1,-1]]);
 assert(integer(finite.absolute_path_frobenius_squared)===1125899906842625n,"cancelling path norm");
 assert(integer(finite.effective_frobenius_squared)===1n&&finite.zero_effective_nonzero_path_coordinates===1,"finite real-map witness");
 rows.push("finite_cancellation_path");
 const zero=factorPath([[1,2],[1,2]],[[1,-1]]);
 assert(zero.effective_frobenius_squared.numerator==="0"&&integer(zero.absolute_path_frobenius_squared)===20n,"zero map nonzero path");
 assert(zero.squared_path_amplification===null&&zero.zero_effective_nonzero_path_coordinates===2,"zero denominator explicit");
 rows.push("zero_map_not_zero_path");
 const signed=factorPath([[-1,-2],[1,2]],[[-1,-1]]);
 assert(JSON.stringify(zero)===JSON.stringify(signed),"factor sign symmetry");
 let rejected=0;for(const pair of [[[[NaN]],[[1]]],[[[1]],[[Infinity]]],[[[.1]],[[1]]],[[[1,2],[3]],[[1,1]]]]){
   try{factorPath(...pair);}catch{rejected++;}
 }assert(rejected===4,"finite F32 and shape admission");rows.push("sign_symmetry_and_admission");
 const zeroForward=[];
 for(const fused of [false,true])for(const reverse of [false,true]){
   const A=[[2**24,1],[3*2**24,3]],B=[3,-1],x=[1,1],options={fused,reverse};
   const merged=[0,1].map(j=>dot32(B,[A[0][j],A[1][j]],options));
   const factor=dot32(B,A.map(a=>dot32(a,x,options)),options);
   const single=dot32(merged,x,options);
   assert(merged.every(v=>word32(v)===0)&&factor===-4&&word32(single)===0,"zero merged adapter does not imply zero factor forward");
   zeroForward.push({fused,reverse,merged_words:merged.map(word32),factor_output:factor,merged_output:single});
 }
 rows.push("zero_merged_map_nonzero_scalar_forward");
 return {schema:"hepta-factor-path-manufactured-controls-v1",status:"PASS",controls:rows,
   count:rows.length,zero_map_scalar_witness:zeroForward,manufactured_scalar_forward_cases:4,scalar_dot_calls:24,scalar_multiply_add_terms:48,actual_adapters:0,actual_model_forwards:0,gradient_steps:0,parameter_writes:0};
}
