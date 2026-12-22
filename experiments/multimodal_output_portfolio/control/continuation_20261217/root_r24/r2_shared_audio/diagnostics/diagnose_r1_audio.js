function diagnoseR1Audio(x,I,B){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const fixed={qualification:"48ee790d1e4b163057b5389836378051b9356a04",before:"f6369df72af75df37b546231dcde1adfcc1a4321",inner:"e645722656cc3ed9fdcc6eb51c2969558106a67c",cohort:"01ca415e1e909d41e4de7d105ad4b3842818e3b3",codec:"1e6ede5207f0a41ab642e5d551460e025e1b5f97",model:"281650ab9c84f747bf87d44b771c5837e12ae51b",adapter:"e21913fd7b3bda0849385da1a3660c43765e6242",math:"bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f"};
const pins={};for(const[k,id]of Object.entries(fixed)){pins[k]=I.pinText(x[k]);need(pins[k].git_blob===id,"fixed whole "+k);}
const q=JSON.parse(x.qualification),old=JSON.parse(x.before),inner=JSON.parse(x.inner),c=JSON.parse(x.cohort),J=eval("("+x.adapter+")")(I,x.math),E=J.E,{R,F,P,add,sub,mul,div,cmp,eq,same}=E;
const Z=R(0),O=R(1),D=R(16000n*65535n*65535n),sum=a=>a.reduce(add,Z),approx=a=>Number(a[0])/Number(a[1]);
need(q.passed&&old.passed&&q.all_output_bytes_received_and_verified&&q.scientific_status==="HOLD"&&!q.accepted&&q.scientific_rejection_reasons.join()==="ACTUAL_96_QUALITY","complete actual HOLD and old accepted anchor");
need(q.cohort_decoded.git_blob===pins.cohort.git_blob&&q.inner.git_blob===pins.inner.git_blob&&q.current.sha256===old.current.sha256&&same(c.beta,["1","64"]),"exact original candidate and prior point");
need(x.codec.includes("LENGTHS = (64, 3072, 16000, 12288)")&&x.codec.includes("span = 65535 if mode == 2 else 255"),"16000 audio samples; 8000 only damaged support");
const cc=J.compact(c.items,c.family),parents=[null,0,1,1,0,4,4],local=[],bounds=[],expected=[];
let changes=0,noops=0,heads=0,reuses=0,changedPayloads=0,posDot=0,negDot=0;
for(let i=0;i<8;i++){
 const item=c.items[i],qualities=cc[i].quality,loss=qualities.map(z=>mul(D,sub(O,z[2]))),delta=loss.map(z=>sub(z,loss[0]));
 need(item.residual_ledger.length===28&&loss.every(z=>z[1]===1n),"integer audio SSE at all seven leaves");
 for(let j=0;j<7;j++){
  need([1,2,3].every(m=>cmp(qualities[j][0],qualities[j][m])<0),"text is actual joint-quality minimum");
  for(const m of [0,1,3])need(eq(qualities[j][m],qualities[0][m]),"nonaudio leaf quality unchanged");
  for(let m=0;m<4;m++){
   const p=item.residual_ledger[j*4+m];changes+=p.changed_integer_coordinates;heads+=p.head_calls;
   if(j>0){reuses+=Number(p.reused_input_bytes);noops+=Number(p.head_calls===1&&p.changed_integer_coordinates===0);changedPayloads+=Number(p.changed_integer_coordinates>0);
    need(m===2?!p.reused_input_bytes&&p.primitive_emit_calls===1&&p.primitive_decode_calls===1:p.reused_input_bytes&&p.changed_integer_coordinates===0&&p.integer_delta_square_sum===0,"audio-only actual changed payloads");}
  }
 }
 for(let j=1;j<7;j++){
  const p=item.residual_ledger[4*j+2],change=sub(loss[j],loss[parents[j]]),norm=R(p.integer_delta_square_sum),dot=div(sub(change,norm),R(2));
  need(dot[1]===1n&&norm[0]>0n&&eq(change,add(mul(R(2),dot),norm)),"exact integer local SSE identity");
  posDot+=Number(cmp(dot,Z)>0);negDot+=Number(cmp(dot,Z)<0);
  local.push({context:i,video_id:item.video_id,leaf:j,parent:parents[j],changed_coordinates:p.changed_integer_coordinates,parent_SSE:P(loss[parents[j]]),child_SSE:P(loss[j]),delta_norm_squared:P(norm),parent_error_dot_delta:P(dot),SSE_change:P(change),output_segment_nonincrease_t_upper:cmp(dot,Z)<0?P(div(mul(R(-2),dot),norm)):null});
 }
 const bs=[];
 for(const[a,b,d]of[[1,2,3],[4,5,6]]){
  const first=delta[a],terminal=div(add(delta[b],delta[d]),R(2)),v=s=>add(mul(s,first),mul(sub(O,s),terminal)),lo=v(R(1,16)),hi=v(R(3,4)),low=cmp(lo,hi)<0;
  bs.push({first,terminal,later_minus_first:sub(terminal,first),minimum:low?lo:hi,stop:low?R(1,16):R(3,4)});
 }
 const av=div(add(bs[0].minimum,bs[1].minimum),R(2)),bound=mul(cmp(av,Z)>0?R(1,4):R(15,16),av),firstRows=local.filter(z=>z.context===i&&(z.leaf===1||z.leaf===4)),rootDot=sum(firstRows.map(z=>F(z.parent_error_dot_delta))),rootNorm=sum(firstRows.map(z=>F(z.delta_norm_squared)));
 bounds.push({context:i,video_id:item.video_id,branches:bs.map(z=>Object.fromEntries(Object.entries(z).map(([k,v])=>[k,P(v)]))),minimum_SSE_change:P(bound),strictly_positive:cmp(bound,Z)>0,quality_change_upper:P(div(mul(R(-1),bound),D)),first_pair_dot_sum:P(rootDot),first_pair_norm_squared_sum:P(rootNorm),first_pair_output_segment_nonincrease_upper:cmp(rootDot,Z)<0?P(div(mul(R(-2),rootDot),rootNorm)):null,display_only:{SSE_lower:approx(bound)}});
 for(const law of E.L){
  const masses=cc[i].masses[law],sse=sum(masses.map((w,j)=>mul(w,delta[j]))),change=div(mul(R(-1),sse),D),quality=add(qualities[0][2],change);
  for(let p=0;p<3;p++){const a=q.attribution[p].quality_and_fees[law].expected_modality_quality.find(z=>z.context===i&&z.mode===2);need(eq(quality,F(a.expected))&&eq(qualities[0][2],F(a.raw_input_floor))&&a.passed===(cmp(change,Z)>=0),"independently weighted actual audio quality across all prices");}
  need(cmp(sse,bound)>=0,"actual SSE lies above relaxed actor-only lower bound");
  expected.push({context:i,video_id:item.video_id,law,quality_change:P(change),expected_SSE_change:P(sse),passed:cmp(change,Z)>=0,display_only:{quality_change:approx(change),expected_SSE_change:approx(sse)}});
 }
}
need(changes===298275&&heads===144&&noops===96&&reuses===144&&changedPayloads===48,"all original actual occurrence counts");
need(posDot===22&&negDot===26&&same(bounds.filter(z=>z.strictly_positive).map(z=>z.context),[2,4,5,7]),"four strict frozen-tree stopping blockers and 48 local projections");
const attribution=[];
for(let p=0;p<3;p++)for(const law of E.L){
 const a=q.attribution[p].quality_and_fees[law],b=old.attribution[p].quality_and_fees[law],price=q.prices[p],prior=old.prices[p];
 need(price.quality_passed===84&&!price.eligible&&price.domain_failure_count===0&&prior.quality_passed===96,"original quality and domain outcome");
 const gross=sub(F(a.expected_joint_quality),F(b.expected_joint_quality)),fee=sub(F(a.expected_fee),F(b.expected_fee)),net=sub(F(a.expected_unrounded_net),F(b.expected_unrounded_net)),mean=sub(F(price.laws[law].mean[0]),F(prior.laws[law].mean[0])),ndu=[sub(F(price.laws[law].NDU[0]),F(prior.laws[law].NDU[1])),sub(F(price.laws[law].NDU[1]),F(prior.laws[law].NDU[0]))],rounding=sub(mean,net);
 need(eq(gross,div(sum(expected.filter(z=>z.law===law).map(z=>F(z.quality_change))),R(64)))&&eq(net,sub(gross,fee))&&cmp(gross,Z)<0,"negative gross change entirely from audio");
 need(cmp(rounding,R(-1,1n<<32n))>=0&&cmp(rounding,R(1,1n<<32n))<=0,"original Q32 difference error bound");
 need(law==="legacy_hamilton16"?eq(fee,Z)&&cmp(mean,Z)<0&&cmp(ndu[1],Z)<0:cmp(fee,Z)<0&&cmp(mean,R(1,1n<<32n))>0&&cmp(ndu[0],R(1,1n<<32n))>0,"actual law-specific objective signs");
 attribution.push({scale:price.scale,law,gross_change:P(gross),fee_change:P(fee),unrounded_net_change:P(net),rounded_mean_change:P(mean),NDU_change_interval:ndu.map(P),Q32_difference:P(rounding),display_only:{gross:approx(gross),fee:approx(fee),mean:approx(mean),NDU:ndu.map(approx)}});
}
const oldBytes=B.b64decode(x.currentBase64),newBytes=B.b64decode(x.candidateBase64);
need(same(B.pinBytes(oldBytes),q.current)&&same(B.pinBytes(newBytes),q.candidate)&&oldBytes.length===3308492&&newBytes.length===3308492,"complete original current and candidate checkpoint");
const shape=[["adapter_w",12288],["adapter_b",16],["flow1_w",1408],["flow1_b",32],["flow2_w",512],["flow2_b",16],["policy_w",110],["policy_b",5],...[16448,3072,16000,12288].flatMap((n,m)=>[["head"+m+"_w",n*16],["head"+m+"_b",n]])],av=new DataView(oldBytes.buffer),bv=new DataView(newBytes.buffer),
 integer=w=>{const e=w>>>23&255;if(e===255)throw Error("nonfinite changed F32 word");const v=BigInt((w&8388607)+(e?8388608:0))<<BigInt(e?e-1:0);return w>>>31?-v:v;};
let offset=0,changedWords=0,wholeSquared=Z;const parameters=[];
for(const[name,n]of shape){
 let count=0,sq=0n,max=0;
 for(let j=0;j<n;j++){const at=4*(offset+j),a=av.getUint32(at,true),b=bv.getUint32(at,true);if(a!==b){count++;const d=integer(b)-integer(a);sq+=d*d;max=Math.max(max,Math.abs(bv.getFloat32(at,true)-av.getFloat32(at,true)));}}
 need(count===inner.step_report.proposal.changed_words_by_parameter[name],"full current-to-candidate F32 change count "+name);
 const d=R(sq,1n<<298n);wholeSquared=add(wholeSquared,d);changedWords+=count;offset+=n;parameters.push({name,words:n,changed:count,squared_l2:P(d),display_only:{l2:Math.sqrt(approx(d)),max_abs:max}});
}
need(offset===827123&&changedWords===23374,"whole original shared parameter layout");
const blocks=inner.step_report.gradient.parameter_blocks,total=blocks.reduce((s,z)=>s+z.norm_square,0),policy=blocks.filter(z=>z.name.startsWith("policy")).reduce((s,z)=>s+z.norm_square,0),audio=blocks.filter(z=>z.name.startsWith("head2")).reduce((s,z)=>s+z.norm_square,0);
need(inner.step_report.proposal.projection_scale_f64===1&&q.candidate_sphere.inside&&q.next_checkpoint_sha256===q.current.sha256&&same(q.next_beta,["0","1"]),"original sphere passes and actual HOLD preserved");
return{schema:"hepta.r1.first-audio-failure-diagnosis.v1",passed:true,checks,primitive_checks:E.counters(),inputs:pins,current:q.current,candidate:q.candidate,audio_samples:16000,damaged_support:8000,audio_quality_denominator:P(D),audio_expected:expected,all48_local_updates:local,fixed_output_tree_stopping_relaxation:bounds,all_price_attribution:attribution,occurrences:{changed_integer_coordinates:changes,changed_payload_instances:changedPayloads,numeric_heads:heads,positive_beta_noop_heads:noops,reused_payload_instances:reuses,changed_bytes:"not measured"},parameter_changes:parameters,whole_parameter_delta_squared:P(wholeSquared),changed_words:changedWords,reported_gradient_display_only:{total_energy:total,policy_energy:policy,policy_fraction:policy/total,audio_head_energy:audio,audio_head_fraction:audio/total},native_status:"HOLD",quality_passed_per_price:84,quality_required_per_price:96,registration_changed:false,new_H:0,new_models:0,new_optimization:0,new_refs:0,full_media_cold_verified_here:false,scope:"Exact postprocessing of restored complete originals and independently qualified actual outputs. Frozen-tree stopping bounds do not exclude another shared-theta/allocation tree. Output interpolation segments are not neural forwards. Reported gradient energies are floating proxy observations. Objective gains do not establish media improvements or acceptance."};
}