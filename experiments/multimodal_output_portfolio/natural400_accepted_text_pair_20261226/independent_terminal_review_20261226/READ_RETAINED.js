"use strict";
// Read only published JSON. No model/codec/exp/log/C0/sampling/I/O calls.
const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const r=a%b;a=b;b=r;}return a;};
const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("positive denominator");const g=gcd(n,d);return [n/g,d/g];};
const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
const sub=(a,b)=>Q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
const mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]);
const div=(a,b)=>{if(b[0]<=0n)throw Error("positive divisor");return Q(a[0]*b[1],a[1]*b[0]);};
const cmp=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;};
const eq=(a,b)=>cmp(a,b)===0;
const plain=a=>({numerator:String(a[0]),denominator:String(a[1])});
const insist=(v,m,d)=>{if(!v){const e=Error(m);e.detail=d;throw e;}};
function frac(o){
 insist(o&&typeof o==="object","fraction object");
 const n=o.fraction_numerator_decimal,d=o.fraction_denominator_decimal;
 insist(typeof n==="string"&&/^-?(0|[1-9][0-9]*)$/.test(n)&&n!=="-0","canonical numerator");
 insist(typeof d==="string"&&/^[1-9][0-9]*$/.test(d),"canonical denominator");
 const q=Q(n,d);insist(String(q[0])===n&&String(q[1])===d,"reduced saved fraction");return q;
}
function words(o){
 insist(o&&typeof o.hex==="string"&&o.hex.length===2*o.bytes&&o.bytes%8===0&&/^[0-9a-f]+$/.test(o.hex),"F64 block layout");
 const b=Uint8Array.from(o.hex.match(/../g),s=>parseInt(s,16));
 insist(hash(b)===o.sha256,"F64 raw SHA");const out=[];
 for(let k=0;k<b.length;k+=8){
  let u=0n;for(let j=7;j>=0;j--)u=(u<<8n)|BigInt(b[k+j]);
  const sign=(u>>63n)?-1n:1n,ex=Number((u>>52n)&2047n),mant=u&((1n<<52n)-1n);
  insist(ex!==2047,"finite word required");
  const n=ex===0?mant:mant+(1n<<52n),power=(ex===0?-1022:ex-1023)-52;
  out.push(power>=0?Q(sign*(n<<BigInt(power))):Q(sign*n,1n<<BigInt(-power)));
 }return out;
}
const O=original,root=rootAnalysis,price=Q(1,2000),floor=Q(1,16);
insist(O.passed===true&&O.evaluated_owner_identity==="d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3","fixed passed owner");
insist(O.static.paths.length===1&&O.dynamic.paths.length===21,"1+21 path layout");
insist(O.static.paths[0].history.length===0,"static root");
insist(O.static.owner_identity===O.dynamic.owner_identity&&O.static.owner_identity===O.evaluated_owner_identity,"one owner");
insist(O.static.input_identity===O.dynamic.input_identity&&O.static.kernel_identity===O.dynamic.kernel_identity,"same input/kernel");
const expectedHistories=[[]];for(let a=1;a<=2;a++)for(const z of[-1,1])expectedHistories.push([[a,z]]);
for(let a=1;a<=2;a++)for(const z of[-1,1])for(let b=1;b<=2;b++)for(const w of[-1,1])expectedHistories.push([[a,z],[b,w]]);
const actualHistories=O.dynamic.paths.map(p=>JSON.stringify(p.history));
insist(new Set(actualHistories).size===21&&expectedHistories.every(p=>actualHistories.includes(JSON.stringify(p))),"complete fixed terminal histories");
const staticRows=O.static.paths[0].rows;insist(staticRows.length===8,"eight static rows");
const reports=[],rowChecks=[],policyChecks=[],mass=Array.from({length:8},()=>Q(0)),depthWeighted=Array.from({length:8},()=>Q(0));
let hardRows=0,policyBlocks=0,policyInternalRows=0;
const analysisMap=new Map(root.all168_exact_comparisons.map(r=>[JSON.stringify([r.history,r.row,r.bank_index]),r]));
insist(analysisMap.size===168,"complete root comparison table");
for(const mode of ["static","dynamic"]){
 for(const path of O[mode].paths){
  const depth=path.history.length,policy=words(path.policy_F64_words);
  insist(policy.length===24,"eight by three policy block");policyBlocks++;
  insist(path.rows.length===8,"eight terminal rows per history");
  for(let i=0;i<8;i++){
   const row=path.rows[i],s=staticRows[i];
   insist(row.row===i&&row.bank_index===8+i&&s.row===i&&s.bank_index===8+i,"fixed row/index",i);
   insist(row.packet===s.packet&&row.target===s.target,"same observation packet and target",i);
   const q=row.quality.per_modality.map(frac);insist(q.length===4,"four exact qualities");
   insist(q.every(v=>cmp(v,Q(0))>=0&&cmp(v,Q(1))<=0),"quality interval");
   const joint=add(mul(q.reduce(add,Q(0)),Q(1,8)),mul(q.reduce((a,b)=>cmp(a,b)<=0?a:b),Q(1,2)));
   insist(eq(joint,frac(row.quality.joint))&&eq(joint,frac(row.gross)),"exact joint/gross");
   const fee=row.fees,units=mode==="static"?15:16+18*depth;
   insist(fee.mode===mode&&fee.depth===depth&&fee.abstract_path_units===units,"fee mode/depth/tariff");
   const operation=mul(price,Q(units));insist(eq(operation,frac(fee.operation_fee)),"exact operation fee");
   const total=add(operation,add(frac(fee.setup_fee),frac(fee.copy_fee)));
   insist(eq(total,frac(fee.external_total_fee))&&eq(sub(joint,total),frac(row.net)),"full fee subtraction");
   insist(eq(frac(fee.setup_fee),frac(s.fees.setup_fee))&&eq(frac(fee.copy_fee),frac(s.fees.copy_fee)),"same nonoperation charges");
   hardRows++;
   const policyRow=policy.slice(3*i,3*i+3),z=policyRow.reduce(add,Q(0));
   insist(cmp(z,Q(0))>0&&policyRow.every(x=>cmp(x,Q(0))>=0),"nonnegative policy mass");
   if(mode==="dynamic"&&depth<2){
    insist(policyRow.every(x=>cmp(x,floor)>=0),"saved action floor");
    const norm=policyRow.map(x=>div(x,z));insist(norm.every(x=>cmp(x,floor)>=0),"exact row-normalized action floor");
    policyChecks.push({history:path.history,row:i,stored_mass:plain(z),normalized_all_three_ge_1_over_16:true});policyInternalRows++;
   }else insist(eq(policyRow[0],Q(1))&&eq(policyRow[1],Q(0))&&eq(policyRow[2],Q(0)),"forced emit leaf/static");
   if(mode==="dynamic"){
    const gd=sub(joint,frac(s.gross)),nd=sub(frac(row.net),frac(s.net)),extra=mul(price,Q(1+18*depth));
    insist(eq(nd,sub(gd,extra)),"fee/gross-delta identity");
    insist(depth===0?eq(gd,Q(0)):cmp(gd,Q(0))<0,"root equality/refined gross strict decrease");
    insist(cmp(nd,Q(0))<0&&cmp(nd,mul(price,Q(-1)))<=0,"uniform positive fee dominance");
    const key=JSON.stringify([path.history,i,row.bank_index]),r=analysisMap.get(key);
    insist(r&&eq(gd,Q(r.gross_delta.numerator,r.gross_delta.denominator))&&eq(nd,Q(r.net_delta.numerator,r.net_delta.denominator)),"independent agreement with root exact row",key);
    const m=words(row.physical_path_mass_word);insist(m.length===1&&cmp(m[0],Q(0))>=0,"path mass word");
    mass[i]=add(mass[i],m[0]);depthWeighted[i]=add(depthWeighted[i],mul(m[0],Q(depth)));
    reports.push({history:path.history,row:i,bank_index:8+i,static_net:plain(frac(s.net)),dynamic_net:plain(frac(row.net)),gross_delta:plain(gd),net_delta:plain(nd),extra_fee:plain(extra)});
   }
  }
 }
}
insist(hardRows===176&&policyBlocks===22&&policyInternalRows===40,"fixed exact checks");
for(let i=0;i<8;i++){
 insist(cmp(mass[i],Q(0))>0,"positive aggregate mass");const depth=div(depthWeighted[i],mass[i]);
 insist(cmp(depth,Q(9,64))>=0,"normalized saved terminal law depth sufficient for Jensen");
 rowChecks.push({row:i,bank_index:8+i,raw_saved_path_mass:plain(mass[i]),raw_mass_minus_one:plain(sub(mass[i],Q(1))),normalized_saved_expected_depth:plain(depth),expected_depth_ge_9_over_64:true});
}
const ceStatic=words(O.static.external_CE_word)[0],ceDynamic=words(O.dynamic.external_CE_word)[0],nduDynamic=words(O.dynamic.recursive_NDU_word)[0];
return {
 schema:"hepta.accepted-text-pair.independent-retained-table-readback.v1",
 source_result_sha256:"892873d55169a682e50f41df6edcd3d104ee5465570a9cf46b1bf230ab74e609",
 passed:true,hard_rows_checked:hardRows,policy_blocks_sha_and_words_checked:policyBlocks,
 internal_policy_rows_raw_and_exact_normalized_floor_checked:policyInternalRows,
 all168_root_fraction_differences_independently_recomputed:true,
 fee_differences_exactly_price_times_1_plus_18_depth:true,
 depth0_gross_exactly_same_static:true,depth1_and2_gross_strictly_lower:true,
 same_owner_input_kernel_packet_target_and_nonoperation_fees:true,
 all_normalized_saved_path_depth_means_ge_9_over_64:true,
 context_weight_scope:"Uniform eight already-exposed rows; no new target data",
 normalized_saved_path_law_is_newly_interpreted_not_original_IEEE_eval:true,
 saved_F64_word_differences:{dynamic_CE_minus_static:plain(sub(ceDynamic,ceStatic)),dynamic_NDU_minus_static:plain(sub(nduDynamic,ceStatic))},
 policy_rows:policyChecks,row_mass_and_depth:rowChecks,terminal_comparisons:reports,
 no_new_model_codec_exp_log_C0_or_sampling:true,archive_and_payload_decode_reverification:false
};
