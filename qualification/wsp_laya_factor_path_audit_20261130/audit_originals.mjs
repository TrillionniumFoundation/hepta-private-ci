import { factorPath, readOriginalAdapter } from "./factor_path.mjs";
import { byteHelpers } from "./byte_helpers.mjs";
import { sha256Bytes } from "./sha256_bytes.mjs";
const INPUTS={
 current:{bytes:9988,sha256:"94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"},
 parent:{bytes:9572,sha256:"52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73"}
};
export function auditOriginals(current,parent){
 const inputs={current,parent},parsed={},identity={};
 const decode=byteHelpers().toUtf8;
 for(const kind of ["current","parent"]){
  const bytes=inputs[kind],expected=INPUTS[kind];
  if(!(bytes instanceof Uint8Array)||bytes.length!==expected.bytes||sha256Bytes(bytes)!==expected.sha256)
   throw new Error("complete original adapter identity: "+kind);
  parsed[kind]=readOriginalAdapter(bytes,decode,kind);
  identity[kind]={...expected,header_bytes:parsed[kind].header_size,payload_bytes:parsed[kind].payload_bytes};
 }
 const rows=[];
 for(const [kind,names] of [["current",["model.scorer.1","model.scorer.3","model.act_head.2"]],
                            ["parent",["model.scorer.1","model.scorer.3"]]]){
  const tensors=parsed[kind].tensors;
  for(const name of names)rows.push({kind,name,diagnostic:factorPath(tensors[name+".A"],tensors[name+".B"])});
 }
 for(const kind of ["current","parent"])if(sha256Bytes(inputs[kind])!==INPUTS[kind].sha256)
  throw new Error("original bytes changed during read-only diagnostic");
 const products=rows.reduce((n,r)=>n+r.diagnostic.exact_scalar_weight_products,0);
 const coordinates=rows.reduce((n,r)=>n+r.diagnostic.coordinates,0);
 if(rows.length!==5||products!==13952||coordinates!==7808)throw new Error("complete declared diagnostic scope");
 return {schema:"hepta-laya-actual-factor-path-result-v1",status:"COMPLETED_EXACT_PARAMETER_DIAGNOSTIC",
  original_inputs:identity,modules:rows,
  work:{input_float32_words:4692,module_pairs:5,exact_scalar_weight_products:products,coordinates,
   whole_input_sha256_passes:4,actual_model_forwards:0,gradient_steps:0,parameter_writes:0},
  interpretation:{actual_gpu_error_measured:false,prediction_quality_measured:false,
   native_controller_admission:false,production_adoption:false}};
}
