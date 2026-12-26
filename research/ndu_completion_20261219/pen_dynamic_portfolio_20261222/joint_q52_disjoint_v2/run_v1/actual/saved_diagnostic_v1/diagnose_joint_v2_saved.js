"use strict";
/* Source-only saved-record diagnostic. No fit, forward, affine prediction,
   imports, I/O, exp/log, RNG, policy search, threshold selection or UJI/test.
   Caller supplies exact pinned raw bytes/text and independent hash/UTF8 helpers.
   Never call the producer's Stage/Dynamic API. */
const JOINT_V2_DIAGNOSTIC_BINDINGS = [{"name":"actual/ADOPTION.json","blob":"e7bc326237abb08cc6be52b4e6a5fe47d18fb6b1","bytes":318,"sha256":"6814623872c4404a6d3362b2221bd4914da0b356b4002a8e0f821747671f7055","binary":false},{"name":"actual/FAMILY.json","blob":"46c3a8d6889efb8ab4bf74de3f698441d873f0e6","bytes":578,"sha256":"5874eb3e91067a24ecaf5d883b7fbd278b0be7657e0e2d20e46f594393492d2d","binary":false},{"name":"actual/FIT.json","blob":"fd0a33e61f4ea7c8e021b927e30b18c40c408675","bytes":117448,"sha256":"db605e4ff3601299279d250abc98803839a341db7ef9a4aed37f084f5501ad0b","binary":false},{"name":"actual/INTERNAL_VALIDATION.json","blob":"2e6515c948e359c22dc91c86e736bc85c8b765b8","bytes":20489,"sha256":"5acad5a9f44859716067ba8d18def7f8bfd7929bd28e95ebc1cffd1b092f27c4","binary":false},{"name":"actual/MANIFEST.json","blob":"52178326dfc9829f809cb98159598388eeebe8d8","bytes":4170,"sha256":"a2819905f49ef30f563bad62848e9769cfd736067d4bdb8fd810fb25dc3cf04d","binary":false},{"name":"actual/ORIGINAL_H_READ.json","blob":"6fbbfade0d4dfdf27c887a4014a73658aa21121c","bytes":11523,"sha256":"b08ac7452ca32d92bfb37c5b11072cd1693b2e08effbcefad92bb384aacccb5f","binary":false},{"name":"actual/ORIGINAL_H_STATUS.json","blob":"1279bfbf9a7deb2e7ada44bc0472baff8f196a3d","bytes":562,"sha256":"5fae01ec09a1878301704f5a8f88a3ae0b00c3bb063fa01b0f03827931e568bb","binary":false},{"name":"actual/PROJECTION.json","blob":"6c93515f807c4ad56d55a78647a692d5e780b237","bytes":1086,"sha256":"faf499b8718eb0eacab48a3c9ba72f3c676f0b907ae0e9f63b0978e3338e0911","binary":false},{"name":"actual/QUALIFICATION.json","blob":"79a02614c2f77be92600ce592431ad20ba0efd74","bytes":532,"sha256":"68df996cd6c9f54def9fefba2dbb057ecffccea883e2081b0ffc7df61f4d543f","binary":false},{"name":"actual/RESULT.json","blob":"bc75566f36259d214c74a1213eb58ab3c6f7493a","bytes":696988,"sha256":"2f3f80669d424c6222a1f60739c251c1c7713ba6060340b69fa4a63d616a836a","binary":false},{"name":"actual/ROOT_REVIEW.json","blob":"1404978de55e540e74a4fd21cb151072bba1e740","bytes":2158,"sha256":"4b03b99dccca7ef9df99d5ca6b7bc9047cd06a8cee1300de9d394331d634999b","binary":false},{"name":"actual/JOINT_DYNAMIC.bin","blob":"3d694d631e705cf80ebd994da220e5eee67012ec","bytes":54112,"sha256":"bd60be396b8bac25877888c5e5de56bbf293080abed6875f6d3bf0575bed10b4","binary":true},{"name":"actual/J_STAGE44.bin","blob":"10afa7ddd1c9879acf1de2cab72373f9909a73f8","bytes":18152,"sha256":"3b4011aee9cf3b09819333c1dc309fbdfa6a4ade6ce5ca97ad178f49297ae813","binary":true},{"name":"actual/J_STAGE46.bin","blob":"25f9933188601489253b3473abbf1acc33d9585d","bytes":18152,"sha256":"87efd9a1d03a5b78108a6672325e8bfdc21e034a024d1be9a1a40518ffaeb403","binary":true},{"name":"actual/J_STAGE64.bin","blob":"8f2a71ed11d6fa7751c5455aafcac934a5db1a6d","bytes":18152,"sha256":"d5b3935afe90cf4ca310e34d24ba7fad2e1d64cea4d9d7405aa6f7b5aeb3acd8","binary":true},{"name":"parent/PARENT_FIT.json","blob":"f63f2aa7480e81a5ebe094b9da92f9ace6ab2795","bytes":479347,"sha256":"9b342118586a19b4416895e4c206f944b36cf8b5081bd166b4802256f2dfed7d","binary":false},{"name":"parent/ALLOWED_PROJECTION.json","blob":"dc00892aacba587c431e0b6f6a2be6f7b7b2bf53","bytes":62100,"sha256":"098562723c37a5dc0a139a274d9528a9670dd4a95d8604d098d2e42d52931375","binary":false},{"name":"source/PREREG_JOINT_V2.json","blob":"197fca9d9f5835120980063dcb594f24c5661013","bytes":4183,"sha256":"bae8472683abdc87c982daa567adc42b10c2b6abeaf640e32d6e310d2d386685","binary":false}];
function diagnoseJointV2(rawByName,sha256,utf8) {
 const Q=1n<<52n, W={guards:0,rational:0,arithmetic:0,comparisons:0,gcd_steps:0,
  word_reads:0,projections:0,decision_records:0,head_records:0,truth_records:0,gate_vertices:0,
  hash_bytes:0,integer_max_bits:0};
 const out={schema:"hepta.pen-dynamic.joint-v2.saved-diagnostic.v1",complete:false,
  first_error:null,phase:"identity",work:W,checks:[],source_execution:0,fit_calls:0,
  model_calls:0,affine_predictions:0,exp:0,log:0,policy_searches:0,
  UJI_reads:0,test_reads:0,additional_CAL_artifact_reads:0,historical_CAL_fields_present_in_source:true,CAL_values_used:false,new_acceptance:false};
 const caps={guards:2000000,rational:1500000,arithmetic:3000000,comparisons:1000000,
  gcd_steps:10000000,word_reads:20000,projections:512,decision_records:256,
  head_records:1024,truth_records:448,gate_vertices:64,hash_bytes:4194304};
 function charge(k,n=1){W[k]+=n;if(W[k]>caps[k])throw Error("diagnostic_cap:"+k);}
 function need(ok,s){charge("guards");if(!ok)throw Error(s);}
 function mark(s){out.checks.push(s);}
 function big(x,max=4096){const k=(x<0n?-x:x).toString(2).length;
  W.integer_max_bits=Math.max(W.integer_max_bits,k);need(k<=max,"rational_bits");return x;}
 function gcd(a,b){a=a<0n?-a:a;while(b){charge("gcd_steps");const r=a%b;a=b;b=r;}return a;}
 function F(n,d=1n){charge("rational");n=BigInt(n);d=BigInt(d);need(d!==0n,"nonzero_denominator");
  if(d<0n){n=-n;d=-d;}big(n,8193);big(d,8193);const g=gcd(n,d);
  return {n:big(n/g),d:big(d/g)};}
 const Z=()=>F(0n),O=()=>F(1n);
 const add=(a,b)=>{charge("arithmetic");return F(big(a.n*b.d+b.n*a.d,8193),big(a.d*b.d,8193));};
 const neg=a=>F(-a.n,a.d),sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>{charge("arithmetic");return F(big(a.n*b.n,8193),big(a.d*b.d,8193));};
 const div=(a,b)=>{need(b.n!==0n,"division_zero");charge("arithmetic");return F(big(a.n*b.d,8193),big(a.d*b.n,8193));};
 const cmp=(a,b)=>{charge("comparisons");const t=big(a.n*b.d-b.n*a.d,8193);return t<0n?-1:t>0n?1:0;};
 const abs=a=>a.n<0n?neg(a):a,eq=(a,b)=>cmp(a,b)===0;
 const obj=a=>({numerator:String(a.n),denominator:String(a.d)});
 const from=a=>{need(a&&typeof a.numerator==="string"&&typeof a.denominator==="string"&&
  /^-?[0-9]+$/.test(a.numerator)&&/^[1-9][0-9]*$/.test(a.denominator)&&
  a.numerator.length<=1300&&a.denominator.length<=1300,"fraction_object");return F(a.numerator,a.denominator);};
 function canonical(x){if(Array.isArray(x))return x.map(canonical);
  if(x&&typeof x==="object")return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])]));
  return x;}
 function same(a,b,s){need(JSON.stringify(canonical(a))===JSON.stringify(canonical(b)),s);}
 function hashBytes(b){charge("hash_bytes",b.length);return sha256(b);}
 function word(w){charge("word_reads");need(typeof w==="string"&&/^[0-9a-f]{16}$/.test(w),"binary64_word");
  let b=0n;for(let i=7;i>=0;i--)b=(b<<8n)|BigInt("0x"+w.slice(2*i,2*i+2));
  const e=Number((b>>52n)&2047n),f=b&((1n<<52n)-1n);need(e!==2047,"finite_binary64");
  const s=(b>>63n)?-1n:1n,m=e?(1n<<52n)+f:f,k=(e?e-1023:-1022)-52;
  return k>=0?F(s*m*(1n<<BigInt(k))):F(s*m,1n<<BigInt(-k));}
 function bytesHex(b){return Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");}
 function pinOf(name){const p=JOINT_V2_DIAGNOSTIC_BINDINGS.find(p=>p.name===name);need(!!p,"fixed_pin_name");return {bytes:p.bytes,sha256:p.sha256};}
 function argmax(words){need(Array.isArray(words)&&words.length===10,"ten_saved_HEADS_scores");
  const a=words.map(word);let k=0;for(let j=1;j<10;j++)if(cmp(a[j],a[k])>0)k=j;return k;}
 function projection(words){
  charge("projections");need(words.length===4,"four_joint_cells");
  const r=words.map(word);need(r.every(x=>cmp(abs(x),F(1n<<64n))<=0),"bounded_raw_joint");
  const sorted=r.map((x,i)=>({x,i})).sort((a,b)=>-cmp(a.x,b.x)||a.i-b.i);
  let total=Z(),theta=null;
  for(let k=1;k<=4;k++){total=add(total,sorted[k-1].x);const t=div(sub(total,O()),F(k));
   if(cmp(sorted[k-1].x,t)>0)theta=t;}
  need(theta!==null,"simplex_active");
  const p=r.map(x=>{const y=sub(x,theta);return y.n>0n?y:Z();});
  need(eq(p.reduce(add,Z()),O()),"simplex_sum");
  const scaled=p.map(x=>mul(x,F(Q))),mass=scaled.map(x=>x.n/x.d);
  const rem=scaled.map((x,i)=>sub(x,F(mass[i]))),left=Q-mass.reduce((a,b)=>a+b,0n);
  need(left>=0n&&left<=3n,"Hamilton_residue");
  const order=rem.map((x,i)=>({x,i})).sort((a,b)=>-cmp(a.x,b.x)||a.i-b.i);
  for(let i=0;i<Number(left);i++)mass[order[i].i]++;
  need(mass.every(x=>x>=0n&&x<=Q)&&mass.reduce((a,b)=>a+b,0n)===Q,"Q52_simplex");
  need(mass.every((x,i)=>cmp(abs(sub(F(x,Q),p[i])),F(1n,Q))<0),"coordinate_Q52_error");
  return {mass,raw_invalid:r.some(x=>x.n<0n||cmp(x,O())>0)||!eq(r.reduce(add,Z()),O()),
   zero_cells:mass.filter(x=>x===0n).length,vertex:mass.some(x=>x===Q)};
 }
 const targets=["000000000000f03f","25f494c08503b53f","76530de03f997b3f"];
 const A=targets.map(word);
 function values(m){const p=m.map(x=>F(x,Q));return [
  add(add(mul(A[2],p[0]),mul(A[1],add(p[1],p[2]))),p[3]),
  add(p[1],p[3]),add(p[2],p[3])];}
 function onehotBytes(rows){const b=new Uint8Array(rows.length*8*8);
  for(let i=0;i<rows.length;i++){need(rows[i].length===8,"eight_onehot_targets");
   for(let j=0;j<8;j++){need(rows[i][j]===0||rows[i][j]===1,"binary_onehot");
    if(rows[i][j]){b[i*64+j*8+6]=240;b[i*64+j*8+7]=63;}}}return b;}
 const checked=[],groups=new Map(),rawShape={vectors:0,raw_outside_simplex:0,Q52_zero_cells:0,Q52_vertices:0};
 function predictRecord(p,stage,global,domain){
  charge("decision_records");need(p.complete===true&&p.stage===stage&&p.side>=0&&p.side<=1&&
   Number.isInteger(p.side)&&Array.isArray(p.raw_words)&&p.raw_words.length===8,"saved_complete_prediction");
  same(p.stage_pin,pinOf("actual/J_STAGE"+stage+".bin"),"prediction_stage_pin");
  const proj=[projection(p.raw_words.slice(0,4)),projection(p.raw_words.slice(4))];
  const masses=proj.map(x=>x.mass),v=masses.map(values);
  for(let a=0;a<2;a++){
   need(p.joint_masses[a].length===4&&p.joint_masses[a].every(Number.isSafeInteger),"saved_exact_mass_numbers");
   same(masses[a].map(String),p.joint_masses[a].map(String),"independent_saved_projection");
   for(let j=0;j<3;j++)need(eq(v[a][j],from(p.proposal_values[a][j])),"same_joint_moment_risks");
   rawShape.vectors++;rawShape.raw_outside_simplex+=Number(proj[a].raw_invalid);
   rawShape.Q52_zero_cells+=proj[a].zero_cells;rawShape.Q52_vertices+=Number(proj[a].vertex);
  }
  const riskLeftSafe=cmp(v[0][1],v[1][1])<=0&&cmp(v[0][2],v[1][2])<=0;
  const side=riskLeftSafe&&cmp(v[0][0],v[1][0])<0?0:1;
  need(side===p.side,"original_choice_from_same_joint");
  const row={domain,global_pair:global,stage,side,raw_words:p.raw_words,
   masses:masses.map(a=>a.map(String)),values:v.map(a=>a.map(obj)),
   predicted_delta:v[0].map((x,i)=>obj(sub(x,v[1][i]))),
   choice_reason:side===0?"left_predicted_dominance":
     !riskLeftSafe?"left_predicted_risk_gate_failed":"left_moment_not_strict",
   truths:[null,null],counterfactual_missing:null};
  checked.push(row);return {row,masses,v,side};
 }
 function trueCell(e){return e[0]+2*e[1];}
 function recordTruth(rec,a,e){
  charge("truth_records");
  const p=rec.masses[a].map(x=>F(x,Q)),v=rec.v[a],y=trueCell(e),tm=A[2-e[0]-e[1]];
  const bs=p.map((x,c)=>{const d=sub(x,F(c===y?1:0));return mul(d,d);}).reduce(add,Z());
  const residual=[sub(tm,v[0]),sub(F(e[0]),v[1]),sub(F(e[1]),v[2])];
  const row={errors:e,cell:y,moment:obj(tm),signed_residual:residual.map(obj),joint_Brier:obj(bs)};
  rec.row.truths[a]=row;
  const key=rec.row.domain+":"+rec.row.stage+":action"+a;
  if(!groups.has(key))groups.set(key,{count:0,Brier:Z(),signed:[Z(),Z(),Z()],absolute:[Z(),Z(),Z()],
    squared:[Z(),Z(),Z()],max_under:[null,null,null],selected:0,zero_predicted_error_with_actual:[0,0]});
  const g=groups.get(key);g.count++;g.Brier=add(g.Brier,bs);g.selected+=Number(rec.side===a);
  for(let j=0;j<3;j++){g.signed[j]=add(g.signed[j],residual[j]);g.absolute[j]=add(g.absolute[j],abs(residual[j]));
   g.squared[j]=add(g.squared[j],mul(residual[j],residual[j]));
   if(g.max_under[j]===null||cmp(residual[j],g.max_under[j])>0)g.max_under[j]=residual[j];}
  for(let j=0;j<2;j++)g.zero_predicted_error_with_actual[j]+=Number(v[j+1].n===0n&&e[j]===1);
 }
 function summarizeGroups(){return Array.from(groups,([domain,g])=>({domain,count:g.count,
  selected_count:g.selected,mean_joint_Brier:obj(div(g.Brier,F(g.count))),
  mean_signed_residual:g.signed.map(x=>obj(div(x,F(g.count)))),
  mean_absolute_error:g.absolute.map(x=>obj(div(x,F(g.count)))),
  mean_squared_error:g.squared.map(x=>obj(div(x,F(g.count)))),
  empirical_max_underprediction:g.max_under.map(obj),
  zero_predicted_error_with_actual:g.zero_predicted_error_with_actual,
  confidence_bound:false,root_selected_truth_only:domain.includes(":44:")}));}
 try{
  need(rawByName&&typeof sha256==="function"&&typeof utf8==="function","typed_input_helpers");
  same(Object.keys(rawByName).sort(),JOINT_V2_DIAGNOSTIC_BINDINGS.map(x=>x.name).sort(),"exact_input_names");
  const parsed={},bytes={},observed=[];let inputBytes=0;
  for(const p of JOINT_V2_DIAGNOSTIC_BINDINGS){
   const raw=rawByName[p.name];
   need(p.binary?(raw instanceof Uint8Array||Array.isArray(raw)&&raw.every(x=>Number.isInteger(x)&&x>=0&&x<=255)):typeof raw==="string","raw_input_type:"+p.name);
   const b=p.binary?(Array.isArray(raw)?Uint8Array.from(raw):raw):utf8(raw);
   need(b instanceof Uint8Array&&b.length===p.bytes,"complete_fixed_input:"+p.name);
   inputBytes+=b.length;need(inputBytes<=2097152,"input_byte_cap");
   need(hashBytes(b)===p.sha256,"input_SHA:"+p.name);bytes[p.name]=b;
   parsed[p.name]=p.binary?null:JSON.parse(raw);
   observed.push({name:p.name,bytes:b.length,sha256:p.sha256});
  }
  out.input_pins=observed;out.input_bytes=inputBytes;
  const fit=parsed["actual/FIT.json"],res=parsed["actual/RESULT.json"],
   iv=parsed["actual/INTERNAL_VALIDATION.json"],parent=parsed["parent/PARENT_FIT.json"],
   allowed=parsed["parent/ALLOWED_PROJECTION.json"],prereg=parsed["source/PREREG_JOINT_V2.json"],
   manifest=parsed["actual/MANIFEST.json"],status=parsed["actual/ORIGINAL_H_STATUS.json"];
  for(const [name,p] of Object.entries(manifest.files))same(p,pinOf("actual/"+name),"actual_manifest_join:"+name);
  need(status.exit_code===0&&status.output_complete&&status.output_durable&&
   status.terminal_publication_confirmed&&!status.timed_out&&!status.cancelled&&
   status.job_id==="1a2b3b236c1-d253-32d2c","original_H0_complete");
  const hread=parsed["actual/ORIGINAL_H_READ.json"];
  need(hread.job_id===status.job_id&&hread.audit_recorded===true,"same_original_H_read");
  for(const name of ["stdout","stderr"]){
   const r=hread[name],b=utf8(r.text);
   need(r.eof===true&&r.offset===0&&r.next_offset===r.size&&r.size===b.length&&
    bytesHex(b)===r.bytes_hex&&status.log_bytes[name].seen===b.length&&
    status.log_bytes[name].stored===b.length&&status.log_synced[name]===true&&
    status.log_truncated[name]===false&&status.log_errors[name]===null,"whole_original_stream:"+name);
  }
  const hsummary=JSON.parse(hread.stdout.text);
  same(hsummary.RESULT,pinOf("actual/RESULT.json"),"H_stdout_RESULT_pin");
  same(hsummary.MANIFEST,pinOf("actual/MANIFEST.json"),"H_stdout_MANIFEST_pin");
  need(res.execution_passed&&res.first_error===null&&res.cleanup_errors.length===0&&
   res.consumer.status==="internal_rejected_parked"&&res.consumer.internal_passed===false&&
   res.consumer.calibration===null&&res.consumer_work.cal_work&&
   Object.keys(res.consumer_work.cal_work).length===0,"original_failed_internal_preserved");
  need(res.consumer_work.reads.length===9&&res.consumer_work.reads.every(x=>x.returned)&&
   res.new_model_calls===0&&res.new_fit_calls===3&&res.new_exp_calls===0&&res.new_Owner_calls===0,
   "exact_saved_only_execution_scope");
  same(fit.work,res.consumer_work.fit_work,"persisted_FIT_work_join");
  need(fit.fit.contract_sha256===pinOf("source/PREREG_JOINT_V2.json").sha256&&
   fit.work.completed&&fit.work.first_error===null&&fit.work.fits.length===3&&
   fit.work.fits.every(x=>x.ridge.attempts===1&&x.ridge.returns===1&&x.ridge.completed),
   "three_completed_frozen_solves");
  same(fit.fit.split,{root:[384,448],suffix:[256,384],validation:[448,512]},"permanent_roles");
  same(parent.fit.target_words,targets,"old_actual_TARGET_WORDS");
  need(parent.schema==="hepta.pen-dynamic.fit-bundle.v1"&&parent.global_pair_offset===256&&
   parent.global_digit_offset===512&&parent.work.completed&&parent.work.first_error===null,
   "original_B_only_FIT");
  same(parent.HEADS,{bytes:14168,sha256:prereg.unchanged.HEADS_sha256},"same_HEADS");
  same(iv.candidate,pinOf("actual/JOINT_DYNAMIC.bin"),"frozen_candidate");
  need(iv.status==="internal_rejected_parked"&&!iv.passed&&iv.CAL_actual===null&&iv.UJI_actual===null,
   "negative_original_verdict");
  mark("whole pinned originals, completed three solves, original negative result and fixed roles");
  out.phase="wire_and_B_truth";
  const bb=bytes["actual/JOINT_DYNAMIC.bin"];
  const hex=bytesHex(bb.slice(0,160));
  const ascii=s=>Array.from(s,c=>c.charCodeAt(0).toString(16).padStart(2,"0")).join("");
  const bodyHeader=prereg.unchanged.model_sha256+prereg.unchanged.HEADS_sha256+
   prereg.unchanged.data_receipt_sha256+pinOf("source/PREREG_JOINT_V2.json").sha256+targets.join("");
  need(hex===ascii("PNPJY002")+bodyHeader,"bundle_header");
  for(const [i,stage]of [44,64,46].entries()){
   const sb=bytes["actual/J_STAGE"+stage+".bin"];
   need(bytesHex(sb.slice(0,160))===ascii("PNPJS002")+bodyHeader,"stage_header");
   let u=0n;for(let j=7;j>=0;j--)u=(u<<8n)|BigInt(sb[160+j]);need(u===BigInt(stage),"stage_number");
   same(Array.from(sb.slice(168)),Array.from(bb.slice(160+i*17984,160+(i+1)*17984)),"stage_bundle_body");
  }
  need(allowed.schema==="hepta.root.pen-dynamic.diagnostic-allowed-projection.v1"&&
   Array.isArray(allowed.B)&&allowed.B.length===256,"fixed_allowed_B_projection");
  const labels=allowed.B.map((r,i)=>{need(r.global_pair===256+i&&Array.isArray(r.labels)&&
   r.labels.length===2&&r.labels.every(x=>Number.isInteger(x)&&x>=0&&x<=9),"B_pair_label_identity");return r.labels;});
  const classes=parent.fit.classes;
  need(Array.isArray(classes)&&classes.length===256&&classes.every(r=>Array.isArray(r)&&r.length===3&&
   r.every(p=>Array.isArray(p)&&p.length===2&&p.every(x=>Number.isInteger(x)&&x>=0&&x<=9))),"old_hybrid_classes");
  const hp=parent.work.head_records;need(Array.isArray(hp)&&hp.length===1024,"all_saved_head_records");
  const seen=new Set();
  for(const r of hp){
   charge("head_records");need(Number.isInteger(r.pair)&&r.pair>=0&&r.pair<256&&
    (r.side===0||r.side===1)&&(r.stop===4||r.stop===6),"B_head_record_key");
   const key=r.pair+":"+r.side+":"+r.stop;need(!seen.has(key),"unique_head_record");seen.add(key);
   need(argmax(r.score_words)===r.selected,"saved_ten_score_argmax");
   const a=r.stop===6?1:r.side===0?2:0;
   need(classes[r.pair][a][r.side]===r.selected,"hybrid_saved_HEADS_class_join");
  }
  function u8pin(a){const raw=Uint8Array.from(a.flat(Infinity));return {bytes:raw.length,sha256:hashBytes(raw)};}
  same(u8pin(labels),parent.fit.labels_payload,"full_B_labels_payload");
  for(const [key,value] of [["train_classes",classes.slice(0,192)],["train_labels",labels.slice(0,192)],
     ["validation_classes",classes.slice(192)],["validation_labels",labels.slice(192)]])
   same(u8pin(value),fit.fit.input_pins[key],"fixed_split_array_pin:"+key);
  same(u8pin(classes),parsed["actual/PROJECTION.json"].B.classes.payload,"whole_B_hybrid_class_pin");
  const truth=classes.map((r,i)=>r.map(x=>x.map((c,j)=>Number(c!==labels[i][j]))));
  const one=(e)=>[0,1,2,3].map(k=>Number(k===trueCell(e)));
  for(const stage of [64,46]){
   const ar=stage===64?[0,1]:[1,2],rows=truth.slice(0,128).map(r=>ar.flatMap(a=>one(r[a])));
   const b=onehotBytes(rows),item=fit.work.fits.find(x=>x.stage===stage);
   same({bytes:b.length,sha256:hashBytes(b)},item.targets,"onehot_suffix_target_pin");
  }
  mark("final binaries equal frozen bodies; complete B labels/classes and saved HEADS argmax; suffix targets");
  out.phase="saved_suffix_records";
  const roots=fit.work.root_target_predictions;
  need(Array.isArray(roots)&&roots.length===64,"64_root_target_records");
  const targetRows=[],localFalseSafe=[];
  function localTruth(rec,pair,arms){
   const t=truth[pair-256];for(let a=0;a<2;a++)recordTruth(rec,a,t[arms[a]]);
   const actualDelta=[sub(A[2-t[arms[0]][0]-t[arms[0]][1]],A[2-t[arms[1]][0]-t[arms[1]][1]]),
    F(t[arms[0]][0]-t[arms[1]][0]),F(t[arms[0]][1]-t[arms[1]][1])];
   rec.row.actual_local_delta=actualDelta.map(obj);
   if(rec.side===0&&(actualDelta[1].n>0n||actualDelta[2].n>0n)){
    localFalseSafe.push({domain:rec.row.domain,global_pair:pair,stage:rec.row.stage,
     actual_delta:actualDelta.map(obj),predicted_delta:rec.row.predicted_delta,
     note:"realized local harm despite predicted relative risk dominance; not a confidence violation claim"});
   }
  }
  for(let j=0;j<64;j++){
   const r=roots[j],pair=384+j;need(r.global_pair===pair,"ordered_root_target_pair");
   const at64=predictRecord(r.at64,64,pair,"B_root_target_domain");
   const at46=predictRecord(r.at46,46,pair,"B_root_target_domain");
   localTruth(at64,pair,[0,1]);localTruth(at46,pair,[1,2]);
   targetRows.push([...one(truth[pair-256][at64.side]),...one(truth[pair-256][1+at46.side])]);
  }
  const targetBytes=onehotBytes(targetRows);
  same({bytes:targetBytes.length,sha256:hashBytes(targetBytes)},
   fit.work.fits.find(x=>x.stage===44).targets,"same_frozen_suffix_root_target_pin");
  out.phase="saved_internal_records";
  const records=res.consumer_work.internal_work.predictions;
  need(Array.isArray(records)&&records.length===64&&res.consumer_work.internal_work.completed&&
   res.consumer_work.internal_work.first_error===null,"all_internal_records");
  const base=[],cand=[],rows=[],hist={arms:[0,0,0],root_sides:[0,0],suffix64_sides:[0,0],suffix46_sides:[0,0]};
  for(let j=0;j<64;j++){
   const r=records[j],pair=448+j;need(r.global_pair===pair&&Array.isArray(r.decisions)&&r.decisions.length===2,
    "ordered_two_stage_internal_pair");
   const first=predictRecord(r.decisions[0],44,pair,"B_internal_selected_history");
   const stage=first.side===0?64:46;
   const second=predictRecord(r.decisions[1],stage,pair,"B_internal_selected_history");
   const arm=first.side===0?second.side:1+second.side;
   need(r.arm===arm&&iv.arms[j]===arm,"fixed_two_stage_saved_route");
   localTruth(second,pair,stage===64?[0,1]:[1,2]);
   recordTruth(first,first.side,truth[pair-256][arm]);
   first.row.counterfactual_missing="Unselected suffix prediction was not recorded at this internal pair; no new affine evaluation";
   hist.arms[arm]++;hist.root_sides[first.side]++;hist["suffix"+stage+"_sides"][second.side]++;
   const b=truth[pair-256][2],c=truth[pair-256][arm];base.push(b);cand.push(c);
   rows.push({global_pair:pair,arm,root_side:first.side,suffix_stage:stage,suffix_side:second.side,
    baseline_errors:b,candidate_errors:c,delta:c.map((x,k)=>x-b[k]),
    selected_root_prediction:first.row.values[first.side],
    selected_suffix_prediction:second.row.values[second.side]});
  }
  need(W.decision_records===256&&W.projections===512,"exact_existing_record_scope");
  mark("256 saved prediction records;512 independent exact simplex/Q52 joins;final choices and root targets");
  need(W.truth_records===448,"exact_saved_truth_pair_count");
  out.phase="same_root_gate";
  const atom=res.consumer.inherited_exp_atoms;
  need(Array.isArray(atom)&&atom.length===2&&atom[0].argument[0]===-5&&atom[0].argument[1]===2&&
   atom[1].argument[0]===-5&&atom[1].argument[1]===1&&
   atom.every(a=>a.interval.denominator_power===160),"original_two_certified_atoms");
  const lo=[O(),...atom.map(x=>F(x.interval.lo,1n<<160n))],
   hi=[O(),...atom.map(x=>F(x.interval.hi,1n<<160n))];
  need(cmp(lo[2],Z())>0&&cmp(hi[2],lo[1])<0&&cmp(hi[1],O())<0,"ordered_certified_atoms");
  const old=base.map(e=>2-e[0]-e[1]),next=cand.map(e=>2-e[0]-e[1]);
  const oldHist=[0,0,0],newHist=[0,0,0];old.forEach(k=>oldHist[k]++);next.forEach(k=>newHist[k]++);
  const delta=oldHist.map((x,k)=>newHist[k]-x),vertices=[];
  for(let i=0;i<64;i++){
   charge("gate_vertices");let l=Z(),h=Z();
   for(let k=0;k<3;k++){
    const c=F(511n*BigInt(delta[k])+64n*BigInt(Number(next[i]===k)-Number(old[i]===k)),32768n);
    l=add(l,mul(c,c.n>=0n?lo[k]:hi[k]));h=add(h,mul(c,c.n>=0n?hi[k]:lo[k]));
   }vertices.push([l,h]);
  }
  const supports=[],risk=[];
  for(let j=0;j<2;j++){
   const d=rows.map(r=>r.delta[j]),s=d.reduce((a,b)=>a+b,0),m=Math.max(...d);
   const support=F(511*s+64*m,32768);supports.push(support);
   risk.push({output:j,baseline_errors:base.reduce((n,e)=>n+e[j],0),
    candidate_errors:cand.reduce((n,e)=>n+e[j],0),sum_difference:s,mean:obj(F(s,64)),
    max_row_difference:m,support:obj(support),
    fixes:rows.filter(r=>r.delta[j]===-1).map(r=>r.global_pair),
    harms:rows.filter(r=>r.delta[j]===1).map(r=>r.global_pair),
    support_witnesses:rows.filter(r=>r.delta[j]===m).map(r=>r.global_pair)});
  }
  const maxR=a=>a.reduce((b,x)=>cmp(x,b)>0?x:b,a[0]);
  const high=maxR(vertices.map(x=>x[1])),low=maxR(vertices.map(x=>x[0]));
  function moment(h,a){return h.map((n,k)=>mul(F(n,64),a[k])).reduce(add,Z());}
  same(vertices.map(v=>v.map(obj)),iv.gate.moment_vertices,"every_same_mu_interval_vertex");
  same(supports.map(obj),iv.gate.per_output_error_support,"both_exact_risk_supports");
  same(obj(high),iv.gate.worst_moment_delta_upper,"worst_moment_upper");
  same(obj(low),iv.gate.worst_moment_delta_lower,"worst_moment_lower");
  same([moment(oldHist,lo),moment(oldHist,hi)].map(obj),iv.gate.baseline_moment,"baseline_true_moment");
  same([moment(newHist,lo),moment(newHist,hi)].map(obj),iv.gate.candidate_moment,"candidate_true_moment");
  const strict=high.n<0n,safe=supports.every(x=>x.n<=0n);
  need(strict===iv.gate.strict_moment_improvement&&safe===iv.gate.errors_nonincrease&&
   (strict&&safe)===iv.gate.quality_passed,"original_gate_verdict");
  mark("all64 same-root signed interval vertices and both output-risk gates equal saved original");
  out.results={raw_projection:rawShape,route_histogram:hist,
   joint_correctness_histogram:{correct_counts_order:[0,1,2],baseline:oldHist,candidate:newHist},
   gate:{strict_moment_improvement:strict,errors_nonincrease:safe,quality_passed:strict&&safe,
    worst_moment_delta_upper:obj(high),worst_moment_delta_lower:obj(low),risk},
   empirical_prediction_metrics:summarizeGroups(),local_predicted_dominance_with_realized_harm:localFalseSafe,
   decision_records:checked,internal_rows:rows,
   constant_candidate_anchor_mixture:{positive_mixture_can_satisfy_right_constraint:supports[1].n<=0n,
    support_at_weight_t:"t * candidate support, for a single independent root mixture t in [0,1]",
    right_coefficient:obj(supports[1]),conditional_policy_conclusion:false},
   missing:{suffix128_training_predictions:"Not saved; no fit error manufactured from normal equation residual",
    root64_training_predictions:"Not saved; root targets checked but no root in-sample prediction score invented",
    internal_unselected_suffix:"64 missing unselected branch decisions; root action counterfactual truths not filled",
    new_confidence_or_representation_bound:null},
   normal_equation_residuals:fit.work.fits.map(x=>({stage:x.stage,rows:x.ridge.rows,
    residual:x.normal_equation_residual,meaning:"solver residual, not prediction loss"})),
   scope:{internal64_now_development_data:true,additional_CAL_artifact_read:false,
    historical_CAL_field_in_allowed_source:true,CAL_values_used:false,UJI:false,test:false,
    Q52_coherence_not_true_probability:true,observed_metrics_not_uniform_bounds:true,
    selected_history_metrics_not_unconditional_population_metrics:true,
    no_capital_or_dual_optimization_executed:true}};
  out.phase="complete";out.complete=true;
  const outputBytes=utf8(JSON.stringify(out)).length;need(outputBytes<=2097152-128,"diagnostic_output_cap_with_final_field_reserve");
  out.output_bytes_before_size_field=outputBytes;
 }catch(e){out.complete=false;out.first_error={phase:out.phase,type:e.name||"Error",
   message:String(e.message||e).slice(0,2000)};
  if(out.results)delete out.results;
  out.completed_prediction_prefix=checked.map(r=>({domain:r.domain,global_pair:r.global_pair,
   stage:r.stage,side:r.side}));
 }
 return out;
}
