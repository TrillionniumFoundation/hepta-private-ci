function verifyJ1ActualScientific(inputs,I){
"use strict";
const checked=[];let comparisons=0,inverses=0,locals=0;
function need(ok,name){if(!ok)throw Error(name);checked.push(name);}
const stable=x=>Array.isArray(x)?"["+x.map(stable).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}":JSON.stringify(x);
const same=(a,b)=>stable(a)===stable(b),digest=x=>I.sha256(I.utf8(stable(x)+"\n")),pin=I.pinText;
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){let t=a%b;a=b;b=t;}return a;}
function R(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];}
const Z=R(0),O=R(1),F=x=>Array.isArray(x)?R(x[0],x[1]):R(x),P=x=>[x[0].toString(),x[1].toString()];
const add=(a,b)=>{const g=gcd(a[1],b[1]);return R(a[0]*(b[1]/g)+b[0]*(a[1]/g),(a[1]/g)*b[1]);};
const neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b));
function mul(a,b){const x=gcd(a[0],b[1]),y=gcd(b[0],a[1]);return[(a[0]/x)*(b[0]/y),(a[1]/y)*(b[1]/x)];}
const div=(a,b)=>mul(a,R(b[1],b[0])),cmp=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;},eq=(a,b)=>cmp(a,b)===0;
const sum=a=>a.reduce(add,Z),sq=a=>mul(a,a),abs=a=>a[0]<0n?neg(a):a,point=a=>Number(a[0])/Number(a[1]);
const Q=1n<<80n,Q2=Q*Q,Q3=Q2*Q;
function inverse(rhs){
 inverses++;let lo=0n,hi=Q;
 while(hi-lo>1n){const k=(lo+hi)>>1n;comparisons++;if((72n*k*Q2+k*k*k)*rhs[1]<=64n*Q3*rhs[0])lo=k;else hi=k;}
 const polynomial=k=>R(72n*k*Q2+k*k*k,64n*Q3),low=R(lo,Q),hlo=polynomial(lo);
 const high=eq(hlo,rhs)?low:R(lo+1n,Q),hhi=add(mul(R(9,8),high),div(mul(sq(high),high),R(64)));
 need(cmp(hlo,rhs)<=0&&cmp(hhi,rhs)>=0,"exact h80 enclosure "+inverses);
 return{box:[low,high],certificate:{grid_bits:80,comparisons:80,lower_polynomial:P(hlo),upper_polynomial:P(hhi)}};
}
function local(values,weights,profile){
 locals++;const total=sum(weights),mu=div(sum(values.map((v,j)=>mul(v,weights[j]))),total);
 const second=div(sum(values.map((v,j)=>mul(sq(v),weights[j]))),total),variance=sub(second,sq(mu));
 need(cmp(variance,Z)>=0&&cmp(variance,R(1,4))<=0,"independent second moment variance "+locals);
 const rhs=profile==="mean"?mu:sub(mu,div(variance,R(4)));
 need(cmp(rhs,Z)>=0&&cmp(rhs,O)<=0,"unclipped local RHS "+locals);
 const inv=profile==="mean"?{box:[rhs,rhs],certificate:null}:inverse(rhs);
 return{box:inv.box,certificate:{weights:weights.map(P),values:values.map(P),normalizer:P(total),mean:P(mu),variance:P(variance),rhs:P(rhs),value_interval:inv.box.map(P),inverse:inv.certificate}};
}
function q32(x){need(cmp(x,Z)>=0&&cmp(x,O)<=0,"actual terminal reward in original unit interval");const s=mul(x,R(1n<<32n)),k=s[0]/s[1],r=s[0]%s[1],two=2n*r;const z=k+(two>s[1]||two===s[1]&&(k&1n)?1n:0n);const y=R(z,1n<<32n);need(cmp(abs(sub(x,y)),R(1,1n<<33n))<=0,"exact ties-even Q32 bound");return y;}

function fromWord(u){const sign=u>>>31,e=(u>>>23)&255,m=u&0x7fffff;need(!sign&&e!==255&&(e||m),"positive finite saved F32 actor word");const n=BigInt(e?m+0x800000:m),shift=e?e-150:-149;return shift>=0?R(n<<BigInt(shift)):R(n,1n<<BigInt(-shift));}
function hamilton(p,N){const quotas=p.map(v=>mul(v,R(N))),ks=quotas.map(v=>v[0]/v[1]),fr=quotas.map((v,j)=>sub(v,R(ks[j])));const left=N-ks.reduce((a,b)=>a+b,0n);need(left>=0n&&left<5n,"Hamilton remainder0..4");const order=[0,1,2,3,4].sort((a,b)=>-cmp(fr[a],fr[b])||a-b);for(let j=0;j<Number(left);j++)ks[order[j]]++;return ks;}
function laws(node){
 need(same(node.legal_actions,[0,1,2,3,4])&&/^[0-9a-f]{40}$/.test(node.policy_f32_hex),"actual all-five actor and full20F32bytes");
 const bs=Uint8Array.from(node.policy_f32_hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bs.buffer);
 const vals=Array.from({length:5},(_,j)=>fromWord(dv.getUint32(4*j,true))),total=sum(vals),p=vals.map(x=>div(x,total));
 need(same(p.map(P),node.normalized_represented_probabilities),"independent represented-F32 exact normalization");
 const counts=hamilton(p,11n).map(x=>x+1n);
 need(same(counts.map(Number),node.integer_counts),"independent full Hamilton16 count vector");
 const N=1n<<60n,fine=hamilton(p,N),continuous=p.map(x=>div(add(O,mul(R(11),x)),R(16))),f=fine.map(x=>R(N+11n*x,1n<<64n));
 for(const row of [continuous,f,counts.map(x=>R(x,16))])need(eq(sum(row),O)&&row.every(x=>cmp(x,R(1,16))>=0),"exact normalized floor mixture");
 need(cmp(div(sum(continuous.map((x,j)=>abs(sub(x,f[j])))),R(2)),R(33,40n*N))<=0,"exact fine64 TV envelope");
 return{continuous_q:continuous,fine64_q:f,legacy_hamilton16:counts.map(x=>R(x,16))};
}
function leafLaw(nodes,name){const rows=nodes.map(n=>n[name]),out=[rows[0][4]];for(let n=0;n<8;n++){const reach=div(rows[0][n>>1],R(2));out.push(mul(reach,rows[n+1][4]));for(let a=0;a<4;a++){const w=div(mul(reach,rows[n+1][a]),R(2));out.push(w,w);}}need(out.length===73&&eq(sum(out),O),"complete73-leaf exact probability law");return out;}
function publicClass(kind,index){const x=I.utf8(kind),y=new Uint8Array([index>>8,index&255]),out=new Uint8Array(16+x.length+y.length);out[7]=x.length;out.set(x,8);out[8+x.length+7]=y.length;out.set(y,16+x.length);return I.sha256(out);}
const base=JSON.parse(inputs.baseline),audit=JSON.parse(inputs.audit),inner=JSON.parse(inputs.inner),outer=JSON.parse(inputs.outer),manifest=JSON.parse(inputs.manifest),cfg=JSON.parse(inputs.cfg),rawRoots=JSON.parse(inputs.rawRoots);
const IDS=["P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105"],L=["continuous_q","fine64_q","legacy_hamilton16"],ARMS=["mean","implicit_cubic_q8over9"],SCALES=[["1","1"],["1","2"],["1","4"]];
const PER={initial:1,policy:9,pre_flow:36,post_flow:72,head:288,emit:288,decode:292,feedback:292};
need(base.schema==="hepta.j1.baseline.v1"&&base.checkpoint_sha256==="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2","whole common actual theta7 baseline");
need(same(base.context_ids,IDS)&&same(inner.context_ids,IDS)&&base.items.length===8&&audit.contexts.length===8,"all original TRAIN8 in fixed order");
need(same(base.fee_profile,[["5","32"],["25","64"],["39","64"]])&&same(base.price_scale,["1","1"]),"original price baseline");
need(base.assessment_sha256===digest(audit.assessment)&&base.assessment_sha256===inner.assessment.whole_assessment_sha256,"whole actual assessment identity");
need(same(audit.assessment,audit.price_family[0].assessment)&&same(audit.price_family.map(x=>x.scale),SCALES),"same lambda1 assessment and all three prices");
const actualRawRows=new Map(rawRoots.rows.filter(x=>x.split==="train").map(x=>[x.video_id,x]));
const rootDigests=new Set(),childDigests=new Set(),trees=[];

for(let c=0;c<8;c++){
 const item=base.items[c],tree=audit.contexts[c],root=actualRawRows.get(IDS[c]);
 need(item.video_id===IDS[c]&&tree.video_id===IDS[c]&&!!root,"fixed actual context "+c);
 need(same(item.actual_counters,PER)&&same(tree.actual_counters,PER)&&tree.new_encoder_calls===0,"complete original method counts "+c);
 need(item.nodes.length===9&&tree.nodes.length===9&&same(item.nodes,tree.nodes),"all nine actual actor nodes "+c);
 need(item.leaf_quality.length===73&&tree.leaves.length===73&&tree.payloads.length===292&&item.payload_count===292,"complete actual leaves and payload descriptors "+c);
 need(item.root_class===c&&same(item.child_classes,Array.from({length:8},(_,j)=>8*c+j)),"actual compact class assignment "+c);
 need(tree.root_public_sha256===item.nodes[0].public_history_sha256&&!rootDigests.has(tree.root_public_sha256),"distinct actual root public history "+c);rootDigests.add(tree.root_public_sha256);
 need(tree.child_public_sha256.length===8,"complete child public histories "+c);
 for(let j=0;j<8;j++){const key=tree.child_public_sha256[j];need(key===item.nodes[j+1].public_history_sha256&&!childDigests.has(key),"distinct actual child class "+c+"/"+j);childDigests.add(key);}
 need(item.controls_distinct===true&&tree.transitions.length===9,"all fixed control nodes "+c);
 for(let j=0;j<9;j++){const t=tree.transitions[j];need(t.distinct_control_states===4&&t.control_states_f32_hex.length===4&&new Set(t.control_states_f32_hex).size===4&&t.control_states_f32_hex.every(x=>/^[0-9a-f]{128}$/.test(x)),"four distinct full16F32 controls "+c+"/"+j);need(t.remaining===(j?1:2),"original two-event horizon "+c+"/"+j);}
 need(item.payload_manifest_sha256===digest(tree.payloads)&&item.payload_bytes===tree.payloads.reduce((a,p)=>a+p.bytes,0),"whole actual payload manifest "+c);
 for(let j=0;j<292;j++){const p=tree.payloads[j],mode=j%4;need(p.mode===mode&&Number.isInteger(p.bytes)&&p.bytes>0&&/^[0-9a-f]{64}$/.test(p.sha256)&&((mode===0&&p.bytes<=63)||(mode!==0&&p.bytes===[0,3172,32044,12616][mode])),"full canonical payload descriptor "+c+"/"+j);need(j<4?p.head_f32_sha256===null:/^[0-9a-f]{64}$/.test(p.head_f32_sha256),"raw versus actual head identity "+c+"/"+j);}
 need(same(item.leaf_quality[0],root.qualities.map(x=>x.exact))&&same(inner.raw_input_quality[c],item.leaf_quality[0]),"raw root matches prior independent128-file certificate "+c);
 const n=item.nodes.map(laws),masses=Object.fromEntries(L.map(l=>[l,leafLaw(n,l)])),qualities=[],joints=[];
 for(let j=0;j<73;j++){
  const leaf=tree.leaves[j],qs=item.leaf_quality[j].map(F),depth=j===0?0:(j-1)%9===0?1:2;
  need(qs.length===4&&qs.every(x=>cmp(x,Z)>=0&&cmp(x,O)<=0)&&same(leaf.quality,qs.map(P)),"all exact decoded modal quality values "+c+"/"+j);
  need(leaf.depth===depth&&same(leaf.payload_ids,[4*j,4*j+1,4*j+2,4*j+3])&&/^[0-9a-f]{128}$/.test(leaf.terminal_state_f32_hex),"complete physical leaf placement "+c+"/"+j);
  const count=mul(masses.legacy_hamilton16[j],R(1024));
  need(count[1]===1n&&BigInt(leaf.count)===count[0],"actual old16 physical mass "+c+"/"+j);
  qualities.push(qs);joints.push(add(div(sum(qs),R(8)),div(qs.reduce((a,b)=>cmp(a,b)<=0?a:b),R(2))));
 }
 need(tree.leaves.reduce((v,x)=>v+x.count,0)===1024,"complete integer mass1024 "+c);
 trees.push({item,tree,masses,qualities,joints});
}
need(rootDigests.size===8&&childDigests.size===64,"actual no public alias across8 roots and64 children");
const summary=[];
for(let pi=0;pi<3;pi++){
 const sf=audit.price_family[pi],assessment=sf.assessment,scale=F(sf.scale),fees=[10,25,39].map(x=>mul(R(x,64),scale));
 const phis=trees.map((t,c)=>t.joints.map((joint,j)=>{
  const depth=j===0?0:(j-1)%9===0?1:2,reward=sub(joint,fees[depth]),phi=q32(reward);
  if(pi===0){const leaf=t.tree.leaves[j];need(eq(F(leaf.fee),fees[depth])&&eq(F(leaf.reward),reward)&&eq(F(leaf.phi),phi),"actual original fee/reward/Q32 "+c+"/"+j);}
  return phi;
 }));
 need(same(assessment.fee_profile,fees.map(P))&&assessment.domain_failures.length===0,"all actual price terminal domains "+pi);
 const before={inverses,comparisons,locals},lawRows=[];let passed96=0;
 for(const law of L){
  const ar=assessment.laws[law],rows=[];let flat=Z;
  for(let c=0;c<8;c++){
   const t=trees[c],w=t.masses[law];
   flat=add(flat,div(sum(w.map((v,j)=>mul(v,phis[c][j]))),R(8)));
   for(let mode=0;mode<4;mode++){const expected=sum(w.map((v,j)=>mul(v,t.qualities[j][mode]))),floor=t.qualities[0][mode],passed=cmp(expected,floor)>=0;rows.push({context:c,mode,expected:P(expected),raw_input_floor:P(floor),passed});if(passed)passed96++;}
  }
  need(same(ar.quality,rows),"all32 exact expected-quality gates "+pi+"/"+law);
  need(eq(F(ar.mean_flat),flat),"independent73leaf global flat mean "+pi+"/"+law);
  const global={};

  for(const profile of ARMS){
   const result=ar.profiles[profile];need(result.available===true&&result.root_public_classes.length===8,"available exact recursive profile "+pi+"/"+law+"/"+profile);
   let glo=Z,ghi=Z;
   for(let c=0;c<8;c++){
    const weights=trees[c].masses[law],low=[phis[c][0]],high=[phis[c][0]],outerWeights=[weights[0]],groups=[];
    for(let b=0;b<8;b++){
     const indices=Array.from({length:9},(_,j)=>1+9*b+j),ws=indices.map(j=>weights[j]),vs=indices.map(j=>phis[c][j]),mass=sum(ws);
     const loc=local(vs,ws,profile);low.push(loc.box[0]);high.push(loc.box[1]);outerWeights.push(mass);
     groups.push({public_sha256:publicClass("child",c*8+b),members:indices.map(j=>[c,j]),mass:P(mass),zero_reach:false,local:loc.certificate});
    }
    need(eq(sum(outerWeights),O),"complete conditioned root probability "+pi+"/"+law+"/"+profile+"/"+c);
    const rootLow=local(low,outerWeights,profile),rootHigh=low.every((v,j)=>eq(v,high[j]))?rootLow:local(high,outerWeights,profile);
    const box=[rootLow.box[0],rootHigh.box[1]],record={root_public_sha256:publicClass("root",c),contexts:[c],prior:["1","8"],groups,root_lower_evaluation:rootLow.certificate,root_upper_evaluation:rootHigh.certificate,value_interval:box.map(P)};
    need(same(record,result.root_public_classes[c]),"all actual local weights/moments/h80 endpoints and public members "+pi+"/"+law+"/"+profile+"/"+c);
    glo=add(glo,div(box[0],R(8)));ghi=add(ghi,div(box[1],R(8)));
   }
   need(same(result.interval,[P(glo),P(ghi)]),"global exact recursive interval "+pi+"/"+law+"/"+profile);
   need(result.old_fixed_catalog_global_upper_applies===false&&same(result.unquantized_abs_error_bound,["1","8589934592"]),"original interval qualification scope "+pi+"/"+law+"/"+profile);
   global[profile]=[glo,ghi];
  }
  need(eq(global.mean[0],flat)&&eq(global.mean[1],flat),"recursive mean is independently flat mean "+pi+"/"+law);
  const ranges=Array.from({length:4},(_,mode)=>{const margins=rows.filter(x=>x.mode===mode).map(x=>sub(F(x.expected),F(x.raw_input_floor)));const lo=margins.reduce((x,y)=>cmp(x,y)<0?x:y),hi=margins.reduce((x,y)=>cmp(x,y)>0?x:y);return{mode,passed:margins.filter(x=>cmp(x,Z)>=0).length,minimum_exact:P(lo),maximum_exact:P(hi),minimum_point:point(lo),maximum_point:point(hi)};});
  lawRows.push({law,mean_exact:P(flat),mean_point:point(flat),NDU_interval:global.implicit_cubic_q8over9.map(P),NDU_point:global.implicit_cubic_q8over9.map(point),quality_passed:rows.filter(x=>x.passed).length,quality_failed:rows.filter(x=>!x.passed).length,quality_margins:ranges});
 }
 const work={inverse_calls:inverses-before.inverses,inverse_comparisons:comparisons-before.comparisons,local_evaluations:locals-before.locals};
 need(same(work,assessment.exact_work),"all exact actual inverse/local evaluation counters "+pi);
 need(passed96===24&&!assessment.all96_raw_restoration_floors_pass&&!assessment.eligible&&assessment.all_control_states_distinct_at_every_node===true,"truthful same24/96 pass and scientific negative "+pi);
 summary.push({scale:sf.scale,fees:fees.map(P),domain_failures:0,quality_passed:passed96,quality_failed:96-passed96,logical_eligible:false,exact_work:work,laws:lawRows});
}
need(same(inner.method_attempt_counters,{actual:Object.fromEntries(Object.entries(PER).map(([k,v])=>[k,8*v])),proxy:{}}),"actual3248 methods zero proxy counters");
need(inner.new_gradient_calls===0&&inner.encoder_trained===false&&inner.native_full_media_cold_verification_pending===true,"no training/new encoder or cold claim");
need(inner.science_completed===true&&inner.status==="COHORT_COMPLETE"&&inner.exit_code===0&&inner.logical_eligible===false,"science complete but original96 gate negative");
need(inner.ball_before.inside===true&&eq(F(inner.ball_before.radius_squared),R(1,64))&&cmp(F(inner.ball_before.squared_distance),R(1,64))<=0&&inner.ball_before.all827123_shared_words_included===true,"reported exact whole theta7 sphere valid");

const status=JSON.parse(inputs.hstatus),hout=JSON.parse(inputs.houtput),launch=JSON.parse(inputs.hlaunch),reception=JSON.parse(inputs.reception),request=JSON.parse(inputs.request),resources=JSON.parse(inputs.resources),attestation=JSON.parse(inputs.attestation);
need(status.job_id==="1a29d004ebe-d253-9157"&&status.state==="succeeded"&&status.exit_code===0&&status.output_complete&&status.output_durable&&!status.timed_out&&!status.cancelled&&!status.automatic_retry,"original complete durable native terminal");
for(const k of ["stdout","stderr"])need(status.log_synced[k]&&!status.log_truncated[k]&&status.log_errors[k]===null&&status.log_bytes[k].seen===status.log_bytes[k].stored,"whole H "+k);
need(same(reception.terminal,status)&&reception.H_job===status.job_id,"original ROOT reception terminal binding");
need(launch.job.id===status.job_id&&launch.reused===false&&launch.job.idempotency_key===request.idempotency_key&&same(launch.job.args,request.args)&&launch.job.executable===request.executable&&launch.job.cwd===request.cwd,"exact unique frozen native launch");
for(const k of ["stdout","stderr"]){const x=hout[k];need(hout.job_id===status.job_id&&x.eof&&x.offset===0&&x.size===x.next_offset&&x.size===I.utf8(x.text).length&&x.bytes_hex===Array.from(I.utf8(x.text),v=>v.toString(16).padStart(2,"0")).join(""),"complete original H byte/text "+k);}
need(hout.stderr.text===""&&hout.stdout.text.trim().split("\n").length===1,"unambiguous successful outer final");
const outerFinal=JSON.parse(hout.stdout.text);
function corePin(x){return{bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob};}
need(same(corePin(outerFinal.result),pin(inputs.outer))&&same(corePin(outerFinal.manifest),pin(inputs.manifest))&&outerFinal.exit_code===0&&outerFinal.whole_output_readback&&outerFinal.science_completed&&outerFinal.baseline_backend_qualified,"outer final binds complete result and manifest");
need(outer.status==="BASELINE_COMPLETE_SEPARATE_SCIENTIFIC_ELIGIBILITY"&&outer.science_completed&&outer.baseline_backend_qualified&&!outer.baseline_logical_eligible&&outer.retained_output_errors.length===0,"complete baseline independent from96-quality failure");
need(same(outer.envelope,pin(inputs.cfg))&&outer.identity.code_sha256===cfg.caller.sha256&&outer.identity.outer_source_sha256===cfg.outer_source.sha256&&outer.identity.registration_sha256===cfg.registration.sha256&&outer.identity.manifest_sha256===cfg.declaration.sha256,"exact executed science/transport closure");
need(outer.identity.owning_task===cfg.owning_task&&outer.identity.run_nonce===cfg.run_nonce&&outer.local_only&&outer.provider==="local_heptaruntime"&&outer.host==="rog"&&!outer.retry_performed,"truthful new local task identity");
need(outer.staged_postimages_whole_equal&&outer.original_source_postimages_whole_equal&&outer.staged_postimage_count===18&&same(outer.interpreter_before,outer.interpreter_after),"all18 source/input/transport postimages and interpreter");
for(const f of cfg.files){const row=outer.staged_whole_preimages.find(x=>x.path==="inputs/"+f.name);need(row&&row.bytes===f.bytes&&row.sha256===f.sha256,"actual whole staged science input "+f.name);}
need(same(inner.request_and_source_inputs.slice().sort((a,b)=>a.name.localeCompare(b.name)),cfg.files.map(f=>({name:f.name,bytes:f.bytes,sha256:f.sha256})).sort((a,b)=>a.name.localeCompare(b.name))),"all nine inputs consumed by actual caller");
const command=outer.commands[0];need(outer.commands.length===1&&command.returncode===0&&command.reaped===true&&command.issue===null&&!command.timed_out&&!command.output_limit_exceeded&&command.wall_seconds<=60,"single actual exited and reaped owned child");
need(command.pid===resources.pid&&resources.pid===resources.pgid&&resources.ppid>1&&resources.nice>=15&&same(resources.affinity_cpus,[0]),"actual single group child identity and affinity");
const required={CPU:[45,46],AS:[1073741824,1073741824],FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0]};
need(same(resources.limits_observed,required)&&resources.python==="3.12.3"&&resources.python_executable_requested===cfg.python.requested&&resources.python_executable_resolved===cfg.python.resolved&&resources.python_executable_sha256===cfg.python.sha256,"actual unchanged runtime and inner numeric ceilings");
need(same(resources.identity,outer.identity)&&same(attestation.identity,outer.identity)&&same(resources.outer_cgroup_additional,outer.outer_limits_before)&&resources.cloud_session_claimed===false,"actual local resource and input attestation closure");
need(outer.outer_limits_before.values["cpu.max"]==="100000 100000"&&outer.outer_limits_before.values["memory.max"]==="536870912"&&outer.outer_limits_after.values["cpu.max"]==="100000 100000"&&outer.outer_limits_after.values["memory.max"]==="536870912","unchanged additional H aggregate resource profile");
need(inner.actual_cpu_seconds<=38&&inner.actual_wall_seconds<=48&&outer.whole_outer_wall_seconds<=110,"actual caller and outer reported budgets");

const textFiles={"J1_BASELINE_CHILD.stdout":inputs.stdout,"J1_BASELINE_CHILD.stderr":inputs.stderr,"work/hepta-input-attestation.json":inputs.attestation,"work/hepta-process-resources.json":inputs.resources,"work/J1_RESULT.json":inputs.inner};
need(manifest.files.length===7&&manifest.all_retained_whole_readback&&manifest.science_completed&&manifest.baseline_backend_qualified,"complete actual seven-output manifest");
for(const[path,raw]of Object.entries(textFiles)){const row=manifest.files.find(x=>x.path===path);need(row&&row.whole_readback&&same(corePin(row),pin(raw)),"whole original text identity "+path);}
need(same(manifest.files.map(({path,bytes,sha256,git_blob})=>({path,bytes,sha256,git_blob})),reception.whole_originals),"all original seven files match independent ROOT reception");
need(same(corePin(manifest.result),pin(inputs.outer))&&manifest.owning_task===cfg.owning_task&&manifest.run_nonce===cfg.run_nonce,"manifest actual result/task binding");
need(inputs.stdout.trim().split("\n").length===1,"single exact final scientific stdout");
const final=JSON.parse(inputs.stdout);need(final.exit_code===0&&final.science_completed&&final.status==="COHORT_COMPLETE"&&final.all_whole_readback&&same(final,outer.final_caller_message),"whole final caller agrees with actual outer");
need(final.result.bytes===pin(inputs.inner).bytes&&final.result.sha256===pin(inputs.inner).sha256&&same(inner.artifacts,final.artifacts.filter(x=>x.name!=="J1_RESULT.json")),"nested original artifact identity");
function crc32(bytes){const tab=new Uint32Array(256);for(let n=0;n<256;n++){let c=n;for(let j=0;j<8;j++)c=c&1?(c>>>1)^0xedb88320:c>>>1;tab[n]=c>>>0;}let c=0xffffffff;for(const b of bytes)c=(c>>>8)^tab[(c^b)&255];return(c^0xffffffff)>>>0;}
for(const name of ["baseline","audit"]){const raw=inputs[name],row=reception.gzip_decoded.find(x=>x.original.name===(name==="baseline"?"J1_BASELINE.json.gz":"J1_AUDIT.json.gz"));need(row&&same(row.decoded,pin(raw))&&row.complete_single_gzip&&row.CRC32_and_ISIZE_verified&&crc32(I.utf8(raw))===row.crc32&&row.decoded.bytes<=row.expanded_byte_limit,"whole decoded "+name+" identity and independently recomputed CRC32");const original=manifest.files.find(x=>x.name===row.original.name);need(same(original,row.original),"actual gzip original-to-decoded reception bridge "+name);}
need(same(outer.actual_method_attempt_counters,inner.method_attempt_counters)&&outer.completed_contexts===8&&outer.completed_logical_model_methods===3248,"actual whole-model counters agree");
need(same(outer.price_family_eligibility,summary.map(x=>({domain_failure_count:0,eligible:false,scale:x.scale}))),"all actual negative per-price eligibility preserved");
const baselineOriginal=manifest.files.find(x=>x.name==="J1_BASELINE.json.gz");
return{schema:"hepta.J1.actual-baseline.independent-rational-replay.v1",status:"ACTUAL_BASELINE_COMPLETE_ORIGINAL_SCIENTIFIC_QUALITY_GATES_NEGATIVE",passed:true,checks:checked.length,
independent_integer_inverse_comparisons:comparisons,independent_inverse_enclosures:inverses,independent_local_evaluations:locals,
context_count:8,actor_nodes:72,positive_F32_actor_words:360,complete_leaves:584,actual_model_method_calls:3248,actual_head_emit_calls:2304,actual_decode_feedback_calls:2336,
prices:summary,
next_baseline:{checkpoint_sha256:base.checkpoint_sha256,compressed:baselineOriginal,decoded:pin(inputs.baseline),actual_producing_H_job:status.job_id,root_reception:pin(inputs.reception),logical_quality_eligible:false,all_registered_price_domains_valid:true,same_baseline_for_six_initial_arms:true,HOLD_must_keep_previous_checkpoint_and_previous_baseline:true},
actual_resources:{caller_CPU_seconds:inner.actual_cpu_seconds,caller_wall_seconds:inner.actual_wall_seconds,caller_peak_process_RSS_bytes:inner.peak_process_rss_bytes,outer_CPU_seconds:outer.whole_outer_cpu_seconds,outer_wall_seconds:outer.whole_outer_wall_seconds,outer_peak_process_RSS_bytes:outer.outer_peak_process_rss_bytes,inner:resources.limits_observed,additional_H_cgroup:resources.outer_cgroup_additional},
original_stderr:{bytes:pin(inputs.stderr).bytes,sha256:pin(inputs.stderr).sha256,scope:"Actual original Torch scalar-conversion UserWarning retained; actual child exit0. No runtime source change made."},
inputs:Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,pin(v)])),
scope:"Independent BigInt exact replay from actual saved F32 policy words and codec quality rationals: laws,73-leaf mass,all96 gates,all three prices,conditional second moments,two-level h80 recursion,all local certificates. Original ROOT compressed-byte reception/deflate validation is separately pinned; decoded text CRC32 independently recomputed. This does not rerun neural/encoder/optimizer, independently decode new generated full media or perform cold replay. Raw initial qualities additionally match prior128-file independent certificate.",
new_native_or_model_executions:0,new_encoder_calls:0,new_gradients:0,new_optimizer_calls:0,new_H_calls:0,refs_changed:false,full_media_cold_reexecution:false};
}
