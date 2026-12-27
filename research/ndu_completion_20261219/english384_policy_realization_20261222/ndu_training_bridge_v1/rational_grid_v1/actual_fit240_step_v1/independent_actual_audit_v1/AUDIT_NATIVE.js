function auditFit240Native(input) {
"use strict";
const {files:f,capsule,retained,policy,weights,baselineReadout,capture,sha256,utf8,freezePin}=input;
const Q=1n<<24n,CLIP=Q/16n,SCALE=16384n;
let checks=0,referenceRNE=0,f64words=0;
const byName=Object.fromEntries(capsule.files.map(x=>[x.name,x]));
function need(ok,name){checks++;if(!ok)throw Error("native peer: "+name);}
function abs(x){return x<0n?-x:x;}
function gcd(a,b){a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;}
function fraction(n,d){const g=gcd(n,d);return[(n/g).toString(),(d/g).toString()];}
function rne(n,d){referenceRNE++;const sign=n<0n?-1n:1n,a=abs(n),q=a/d,r=a%d;return sign*(q+(2n*r>d||2n*r===d&&(q&1n)?1n:0n));}
function decodeF64LE(hex){
 need(typeof hex==="string"&&/^[0-9a-f]{16}$/.test(hex),"f64 word format");f64words++;
 const bits=BigInt("0x"+hex.match(/../g).reverse().join("")),sgn=bits>>63n?-1n:1n,
 e=Number((bits>>52n)&2047n),m=bits&((1n<<52n)-1n);
 need(e!==2047,"finite f64");
 const man=e===0?m:(1n<<52n)+m,power=(e===0?-1022:e-1023)-52;
 return power>=0?[sgn*(man<<BigInt(power)),1n]:[sgn*man,1n<<BigInt(-power)];
}
const cols=f["UPDATE_PRE_READER.json"].columns_q24,model=f["CRITIC_Q24.json"];
const modelColumns=model.heads_q24.map((v,a)=>[...v[0],...v[1],...model.control[a].weights_q24,model.control[a].bias_q24]);
need(JSON.stringify(cols)===JSON.stringify(modelColumns),"model preserves rounded columns");
const roles=["emit","left","right","abstain"],sides=["left","right"];
const expectedProv={dataset_manifest_sha256:byName["INPUT_JOIN.json"].sha256,
 normalization_sha256:byName["NORMALIZATION.json"].sha256,
 numeric_epoch_sha256:byName["NUMERIC_EPOCH.json"].sha256,
 objective_sha256:byName["OBJECTIVE.json"].sha256,
 training_result_sha256:byName["UPDATE_PRE_READER.json"].sha256,
 training_source_sha256:freezePin.sha256};
const originalHeads=new Map(capture.original_files.filter(x=>x.name.endsWith("_HEAD.json")).map(x=>[x.name,JSON.parse(x.content)]));
need(originalHeads.size===8,"eight original heads");
for(let a=0;a<4;a++)for(let s=0;s<2;s++){
 const stem="CRITIC_"+roles[a]+"_"+sides[s],head=f[stem+"_HEAD.json"],master=f[stem+"_MASTER.json"],exp=f[stem+"_EXPORT.json"];
 const old=originalHeads.get(stem+"_HEAD.json");
 need(!!old,"original head name");
 need(head.schema==="hepta.sequence-reader.head.v1"&&head.bias_q24===0,"head type and zero bias");
 need(head.query_q24.length===384&&head.key_q24.length===384&&head.value_q24.length===384&&head.local_q24.length===384,"head dimensions");
 need(head.query_q24.every(v=>v===0)&&head.key_q24.every(v=>v===0),"zero query/key");
 for(let j=0;j<384;j++){
  const p=BigInt(cols[a][s*384+j]);need(BigInt(head.value_q24[j])===p&&BigInt(head.local_q24[j])===p,"value/local weights");
  const[num,den]=decodeF64LE(master.weights_f64_le[j]);need(num*Q===p*den,"exact p/Q F64");
  need(exp.weights_f64_le[j]===master.weights_f64_le[j],"receipt master word");
  need(BigInt(exp.weight_errors[j].numerator)===0n&&BigInt(exp.weight_errors[j].denominator)>0n,"zero export quantization error");
 }
 const[bn,bd]=decodeF64LE(master.bias_f64_le);need(bn===0n&&bd>0n,"zero side master bias");
 need(BigInt(exp.bias_error.numerator)===0n,"zero export bias error");
 for(const k of ["adapter_digest","encoder_digest","normalizer_digest","preprocessing_digest","quantization_digest","tokenizer_digest"])
  need(head[k]===old[k]&&exp.identity[k]===old[k],"frozen identity "+k);
 need(head.cell_id===old.cell_id&&head.modality===old.modality&&head.attention===old.attention,"head metadata identity");
 for(const[k,v]of Object.entries(expectedProv)){
  need(master.provenance[k]===v&&exp.provenance[k]===v&&model.construction_provenance[k]===v,"provenance "+k);
 }
 for(const[k,suffix]of [["head","_HEAD.json"],["master","_MASTER.json"]]){
  const pin=byName[stem+suffix];need(exp[k].bytes===pin.bytes&&exp[k].sha256===pin.sha256,"export receipt pin");
 }
 need(exp.quantized_words===385&&exp.execution_authority===false&&exp.task_decision===null,"export scope");
}
const ew=f["EXPORT_WORK.json"];
need(ew.model_quantizer_attempts===1&&ew.model_quantizer_returns===1&&ew.original_quantized_words===3204,"one model quantizer");
need(ew.typed.attempts===8&&ew.typed.returns===8&&ew.typed.persisted_triplets===8&&ew.exporter_quantized_words===3080,"eight typed exports");
const out=f["READOUT_240.json"],blocks=retained.blocks.map(a=>a.map(b=>b.map(c=>c.map(BigInt)))),dots=retained.dots.map(a=>a.map(b=>b.map(BigInt)));
const mass=retained.weight_numerators.map(BigInt),D=BigInt(retained.weight_denominator);
let matches=0,flips=[],ties=[0,0],clips=[0,0],confusion=Array.from({length:4},()=>Array(4).fill(0)),wrongMass=0n;
const minMargin=[null,null],nativeRows=[];
for(let i=0;i<240;i++){
 const row=out.rows[i],before=baselineReadout.rows[i],p=policy.rows[i],[x,legal]=JSON.parse(p.canonical_public_key),target=p.selected_slot;
 need(row.index===i&&row.target===target&&JSON.stringify(row.legal)===JSON.stringify(legal),"row/mask/target");
 need(row.public_key_sha256===sha256(utf8(p.canonical_public_key)),"public key hash");
 const allScores=[],allRaw=[];
 for(let k=0;k<2;k++){
  const raw=[],scores=[];
  for(let a=0;a<4;a++){
   const b=blocks[k][i][a],pr=b.map(v=>rne(v,Q)),m=pr[0]+pr[1]+pr[2];
   need(abs(pr[0])<=8n*Q&&abs(pr[1])<=8n*Q,"head range");
   need(abs(m)<=53n*Q/8n,"original mixed admission");
   const cl=m< -CLIP? -CLIP:m>CLIP?CLIP:m;if(cl!==m)clips[k]++;
   raw.push(m);scores.push(cl*SCALE);
   const expected=k?row:before;
   need(pr[0]===BigInt(expected.projection_q24[a][0])&&pr[1]===BigInt(expected.projection_q24[a][1]),"saved side projections");
   need(scores[a]===BigInt(expected.scores_q32[a]),"saved original integer score");
   if(k){
    need(BigInt(row.rounding[a].denominator)===Q&&BigInt(row.rounding[a].error_numerator)===m*Q-dots[k][i][a],"three-RNE error record");
    need(2n*abs(m*Q-dots[k][i][a])<=3n*Q,"three-RNE bound");
   }
  }
  const best=legal.reduce((v,on,a)=>on&&(v===null||scores[a]>v)?scores[a]:v,null);
  const top=legal.flatMap((on,a)=>on&&scores[a]===best?[a]:[]),sel=top.length===1?top[0]:3;
  const expected=k?row:before;need(expected.selected===sel&&JSON.stringify(expected.top_ties)===JSON.stringify(top),"unique maximum else 3");
  if(top.length>1)ties[k]++;if(!k)need(sel===target,"baseline target exactly realized");
  let margin=null;for(let b=0;b<4;b++)if(legal[b]&&b!==target){const gap=raw[target]-raw[b];if(margin===null||gap<margin)margin=gap;}
  if(minMargin[k]===null||margin<minMargin[k])minMargin[k]=margin;
  allScores.push(scores);allRaw.push(raw);
 }
 need(row.matches===(row.selected===target),"matches truth");
 need(row.baseline_scores_q32.every((v,a)=>BigInt(v)===allScores[0][a]),"baseline score copy");
 confusion[target][row.selected]++;
 if(row.selected===target)matches++;
 else{
  wrongMass+=mass[i];flips.push({index:i,gid:p.audit_new_gid,target,selected:row.selected,
   action_map:weights.rows[i].action_map,
   old_scores_q32:allScores[0].map(String),new_scores_q32:allScores[1].map(String),
   old_target_minus_new_selected_ticks:(allRaw[0][target]-allRaw[0][row.selected]).toString(),
   new_target_minus_new_selected_ticks:(allRaw[1][target]-allRaw[1][row.selected]).toString(),
   normalized_weight:weights.rows[i].training_target_weight});
 }
 nativeRows.push({index:i,old_raw_ticks:allRaw[0].map(String),new_raw_ticks:allRaw[1].map(String)});
}
need(matches===193&&flips.length===47&&out.matches===matches&&out.mismatches===flips.length,"193/47");
need(clips.every(x=>x===0),"no clip flips");
need(out.arithmetic.head_returns===1920&&out.arithmetic.control_returns===960&&out.selector_calls===240,"actual readout counts");
need(out.owner_check_state_calls===0&&!out.real_NDU_or_risk_evaluation_performed,"pure selector scope");
const rowLoss=retained.row_loss_numerators.map(a=>a.map(BigInt));let improving=0,worsening=0,equal=0,improve=0n,worsen=0n;
for(let i=0;i<240;i++){const d=rowLoss[0][i]-rowLoss[1][i];if(d>0n){improving++;improve+=d;}else if(d<0n){worsening++;worsen-=d;}else equal++;}
const result={schema:"hepta.FIT240.independent-native-replay-audit.v1",passed:true,checks,
 reference_RNE_calculations:referenceRNE,F64_words_decoded:f64words,
 original_reader_calls:0,new_training_calls:0,new_candidate_updates:0,
 matches,mismatches:flips.length,confusion,ties,clips,minimum_target_margin_ticks:minMargin.map(String),
 weighted_mistake_mass:fraction(wrongMass,D),
 row_loss_changes:{improving,worsening,equal,total_improvement:fraction(improve,D*Q*Q*Q*Q),total_worsening:fraction(worsen,D*Q*Q*Q*Q)},
 flips,native_rows:nativeRows,scope:"Independent integer arithmetic over saved original outputs; no original Reader execution, owner transition, graph, risk, or NDU evaluation."};
return result;
}