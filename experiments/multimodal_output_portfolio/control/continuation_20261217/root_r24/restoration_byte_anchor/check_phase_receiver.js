function checkR1PhaseReceiverSource(x,I){
"use strict";
let checks=0;const labels=[];const need=(v,m)=>{checks++;if(!v)throw Error(m);labels.push(m);};
const fixed={receiver:"3ff818391fec5f842a5db54d2484d20f5a841c8e",baselineReceiver:"3c8725d29f7e7f630ef1c156728aa2d025d8e81e",
gzip:"38b13cb405c5ef89e08c58ea056c236280edb3ea",oldGzip:"12e222b5b90ed8907c64b1f09ef0d65212f96904",qualifiedZlib:"7d8fa84c79ae71ece3411608737778ba93cfece0",
math:"bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f",adapter:"e21913fd7b3bda0849385da1a3660c43765e6242",builder:"decddbffd16e57ba86706fc699dcd9373f67830c",
baselineDonor:"a55c69975db7ded262e44f5108c9a9bf193926ea",baselineCohortEncoded:"7494cc2e9b2ddbd974c205ff4d90cd843b546a12",
baselineReceipt:"f6369df72af75df37b546231dcde1adfcc1a4321"};
need(Object.keys(x).sort().join()===Object.keys(fixed).sort().join(),"complete source and actual baseline input map");
const pins={};for(const[k,p]of Object.entries(fixed)){pins[k]=I.pinText(x[k]);need(pins[k].git_blob===p,"whole original "+k);}
function body(s,name){
const a=s.indexOf("function "+name+"(");need(a>=0,"function located "+name);
let i=s.indexOf("{",a),depth=0,quote=null,escape=false;
for(;i<s.length;i++){const c=s[i];if(quote){if(escape)escape=false;else if(c==="\\")escape=true;else if(c===quote)quote=null;continue;}if(c==='"'||c==="'"){quote=c;continue;}if(c==="{")depth++;else if(c==="}"&&--depth===0)return s.slice(a,i+1);}
throw Error("function end "+name);
}
for(const n of ["binary64","ascii","pinBytes","p3","sphere"])need(body(x.receiver,n)===body(x.baselineReceiver,n),"qualified complete helper unchanged "+n);
const oldBase=body(x.oldGzip,"unbase64"),linear=body(x.qualifiedZlib,"unbase64"),now=body(x.gzip,"unbase64");
need(now===linear&&x.gzip.replace(now,oldBase)===x.oldGzip,"only base64 validator replaced; gzip/DEFLATE/CRC/ISIZE byte-for-byte unchanged");
need(typeof eval("("+x.receiver+")")==="function","whole phase receiver valid JS syntax");
const decode=eval("("+x.gzip+")"),oldDecode=eval("("+x.oldGzip+")");
need(x.baselineCohortEncoded.endsWith("\n")&&!x.baselineCohortEncoded.endsWith("\n\n"),"exact one encoder publication newline");
const encoded=x.baselineCohortEncoded.slice(0,-1),decoded=decode(encoded,4194304,I),prior=oldDecode(encoded,4194304,I);
need(decoded.compressed.length===13631&&decoded.compressed_sha256==="4e6d5a98eed75dfa763a9466da114783e6c280eb347b44864cd13f26297e009b","entire actual baseline00 compressed original");
need(I.sha256(decoded.raw)===I.sha256(prior.raw)&&decoded.crc32===prior.crc32&&decoded.blocks===prior.blocks,"entire actual gzip payload/CRC unchanged");
const u=decoded.unbase64;need(u("AAAA".repeat(699050)+"AAA=",2097152).length===2097152,"full maximum two-MiB valid base64 without recursive grammar");
const malformed=["A","A===","AA=A","=AAA","AAAA=","AB==","AAB=","AAA\n"," AAA","AA__","AA==AAAA"];
for(const t of malformed){let rejected=false;try{u(t,4194304);}catch{rejected=true;}need(rejected,"canonical base64 rejection "+JSON.stringify(t));}
let over=false;try{u("AAAA".repeat(699051),2097152);}catch{over=true;}need(over,"original compressed cap preserved");
let text="";for(let i=0;i<decoded.raw.length;i+=8192)text+=String.fromCharCode(...decoded.raw.subarray(i,i+8192));
const cohort=JSON.parse(text),J=eval("("+x.adapter+")")(I,x.math),trees=J.compact(cohort.items,cohort.family),a=J.assess(trees,["1","1"]),receipt=JSON.parse(x.baselineReceipt);
need(a.eligible&&J.E.digest(a)===cohort.assessment_hashes[0]&&receipt.prices[0].assessment_sha256===J.E.digest(a),"real before-point exact assessment reproduced, no new candidate fabricated");
need(receipt.passed&&receipt.logical_eligible&&receipt.native_job==="1a29e311adc-d253-b064"&&cohort.checkpoint_sha256===receipt.current.sha256,"whole actual initializer receipt remains consistent");
need(x.receiver.includes('inner.status===(accepted?"ACCEPT":"HOLD")')&&x.receiver.includes('cmp(improvement,R(1,1n<<32n))>0'),"exact original strict acceptance preserved");
need(x.receiver.includes('accepted_next_cohort:isStep?(accepted?artifactPins["work/R1_COHORT.json.gz"]:beforePin):null')&&
x.receiver.includes('sourceReceipt.accepted===true'),"HOLD retains old cohort and cannot become an accepted-baseline producer");
need(x.receiver.includes('candidateSphere.inside')&&x.receiver.includes('!candidateSphere.inside')&&
x.receiver.includes('scientific_rejection_reasons:["PROJECTED_F32_BALL"]'),"actual F32 rejection distinct from absent cohort");
need(x.receiver.includes('same(stats,outer.per_context_media_ledger_summary)')&&x.receiver.includes('positive_changed_byte_count_unmeasured:true'),"actual no-op/head/coordinate attribution without invented byte count");
const vf=eval("("+x.receiver+")"),badBase={request:x.baselineDonor,status:"{}",houtput:"{}",outer:"{}",manifest:"{}",rawRoots:"{}",launch:"{}"};
const rejects=[];
for(const[label,math,gzip,adapter]of [["wrong math",x.math+" ",x.gzip,x.adapter],["wrong gzip",x.math,x.oldGzip,x.adapter],["baseline reused as phase",x.math,x.gzip,x.adapter]]){
let rejected=false;try{vf(badBase,I,math,gzip,adapter,x.builder,x.baselineDonor);}catch{rejected=true;}
need(rejected,"non-admission "+label);rejects.push(label);
}
return{schema:"hepta.r1.phase-receiver-source-checks.v1",passed:true,checks,labels,inputs:pins,
unchanged_qualified_helpers:5,exact_gzip_inverse:true,canonical_base64_large_bytes:2097152,canonical_base64_rejections:malformed.length+1,
real_baseline0_selected_price_hash:J.E.digest(a),real_baseline0_math_work:a.exact_work,original_candidate_results_fabricated:0,
explicit_rejections:rejects,new_actual_phase_qualified:false,Python:0,model:0,H:0,refs:0,
scope:"Source identity, unchanged scientific primitives and full real old-point math only. New phase full native receipt qualification awaits actual originals."};}