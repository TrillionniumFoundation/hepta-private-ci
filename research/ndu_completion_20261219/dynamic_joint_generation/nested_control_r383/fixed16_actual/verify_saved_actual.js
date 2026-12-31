function verify(rows,spec,owner){
 let checks=0,leafCount=0,normal=0,negative=0;
 const ck=(b,s)=>{checks++;if(!b)throw Error(s);};
 const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const c=a%b;a=b;b=c;}return a;};
 const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);const z=gcd(n,d);return[n/z,d/z];},R=x=>Q(x.numerator,x.denominator),P=x=>({numerator:String(x[0]),denominator:String(x[1])});
 const A=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),S=(a,b)=>A(a,[-b[0],b[1]]),M=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),D=(a,b)=>Q(a[0]*b[1],a[1]*b[0]);
 const gt=(a,b)=>a[0]*b[1]>b[0]*a[1],max=xs=>xs.reduce((a,b)=>gt(b,a)?b:a);
 const C=x=>Array.isArray(x)?x.map(C):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,C(x[k])])):x,eq=(a,b)=>JSON.stringify(C(a))===JSON.stringify(C(b));
 const U=x=>typeof x==="string"&&/^-?\d+\/\d+$/.test(x)?P(Q(...x.split("/"))):Array.isArray(x)?x.map(U):x&&typeof x==="object"?Object.fromEntries(Object.entries(x).map(([k,v])=>[k,U(v)])):x;
 ck(rows.length===18&&rows.every((r,i)=>r.stream_index===i),"all eighteen records");
 let started=0,completed=0;
 for(let k=0;k<16;k++){
  const row=rows[k+1],input=row.input,a=input.input,e=input.expected,j=row.journal,r=row.result;
  ck(eq(input,U(spec.cases[k]))&&row.id===spec.cases[k].id&&row.status==="PASS"&&row.case_error===null,"frozen input and case result");
  started+=j.cover_calls_started??0;completed+=j.cover_calls_completed??0;
  if(e.raises){
   negative++;ck(r===null&&row.candidate_error.type===e.raises.type&&row.candidate_error.message===e.raises.message,"exact declared refusal");
   ck(j.status==="FAILED_OR_REFUSED"&&eq(j.first_error,e.raises),"retained first refusal");
   const covers=j.covers??[],last=covers.at(-1)??{},second=covers[1]??{},nested=last.cover_journal??{},prepared=last.prepared_samples??[];
   const prefix={journal_status:j.status,cover_calls_started:j.cover_calls_started??0,cover_calls_completed:j.cover_calls_completed??0,rows:covers.length,first_row_status:covers[0]?.status??null,second_row_status:second.status??null,second_current_sample_index:second.current_sample_index??null,second_samples_completed:second.samples_completed??null,second_selected_records:(second.selected_records??[]).length,second_prepared_samples:(second.prepared_samples??[]).length,second_cover_journal:second.cover_journal??null,current_sample_index:last.current_sample_index??null,samples_completed:last.samples_completed??null,selected_records:(last.selected_records??[]).length,prepared_samples:prepared.length,nested_current_anchor_index:nested.current_anchor_index??null,nested_anchors_completed:nested.anchors_completed??null,nested_anchor_ids:Object.keys(nested.anchors??{}),nested_leaves_completed:(nested.leaves??[]).length,derived_reduced_denominator_bits:prepared.length?BigInt(prepared.at(-1).band[1].denominator).toString(2).length:null};
   ck(eq(prefix,row.refusal_prefix),"independent complete failure-prefix extraction");
   for(const [n,v]of Object.entries(e.prefix))ck(eq(prefix[n],v),"frozen refusal prefix "+n);
   if(prepared.length){const s=last.selected_records.at(-1);ck(eq(P(A(R(s.band[1]),R(s.inner_value_gap))),prepared.at(-1).band[1]),"retained exact derived upper");}
   continue;
  }
  normal++;ck(row.candidate_error===null,"normal no swallowed exception");
  if(input.operation==="allocation_value_modulus"){const b=R(a.beta),d=R(a.span),m=R(a.inverse_slope),factor=a.state[2]===1?Q(8,3):Q(2),v=D(M(factor,A(d,D(M(b,M(d,d)),Q(2)))),m);ck(eq(P(v),r)&&eq(P(v),e.value),"independent modulus formula");continue;}
  const corners=[],box=a.box.map(v=>v.map(R));for(let v=0;v<32;v++){const bits=Array.from({length:5},(_,i)=>(v>>(4-i))&1);if(bits.some((b,i)=>eq(P(box[i][0]),P(box[i][1]))&&b))continue;corners.push({id:"G"+v.toString(2).padStart(5,"0"),gate:bits.map((b,i)=>box[i][b])});}
  let ids=corners.map(c=>c.id);
  if(a.class_mode!=="ALL_VERTICES"){const lookup=new Map(corners.map(c=>[JSON.stringify(c.gate.map(P)),c.id]));ids=[...new Set(corners.map(c=>{const[w,a,b,d,e]=c.gate,p=lookup.get(JSON.stringify([S(Q(1),w),d,e,a,b].map(P)));ck(!!p,"closed symbolic partner");return[c.id,p].sort()[0];}))].sort();}
  ck(eq(r.all_original_vertex_ids,corners.map(c=>c.id))&&eq(r.all_required_cover_ids,ids)&&eq(a.covers.map(c=>c.vertex_id),ids),"complete corner and cover membership");
  const choices=[],uppers=[],leaves=[];
  if(a.stop_band){choices.push({kind:"STOP",vertex:null,anchor:null,control:null,value:R(a.stop_band[0])});uppers.push(R(a.stop_band[1]));}
  for(let ci=0;ci<a.covers.length;ci++){
   const cover=a.covers[ci],saved=j.covers[ci],samples=new Map(cover.samples.map(s=>[s.id,s])),leaf=[];
   ck(saved.status==="COMPLETE"&&saved.cover_journal.status==="COMPLETE"&&saved.samples_completed===cover.samples.length,"complete inner cover prefix");
   for(let si=0;si<cover.samples.length;si++){const s=cover.samples[si],p=saved.prepared_samples[si];ck(eq(saved.selected_records[si],s)&&p.id===s.id&&eq(p.x,s.x)&&eq(p.band,[s.band[0],P(A(R(s.band[1]),R(s.inner_value_gap)))]),"Q gap added only to upper");}
   for(let li=0;li<cover.leaves.length;li++){const l=cover.leaves[li],s=samples.get(l.anchor_id),radius=max([S(R(s.x),R(l.left)),S(R(l.right),R(s.x))]),upper=A(A(R(s.band[1]),R(s.inner_value_gap)),M(R(cover.lipschitz),radius)),observed=saved.result.leaves[li];ck(eq(observed.radius,P(radius))&&eq(observed.upper,P(upper))&&observed.id===l.id,"independent leaf upper");leaf.push(upper);leaves.push(P(upper));leafCount++;}
   const upper=max(leaf);ck(eq(saved.result.upper,P(upper)),"per-cover upper retained");uppers.push(upper);
   if(cover.eligible_ids.length){const id=cover.eligible_ids.reduce((best,id)=>gt(R(samples.get(id).band[0]),R(samples.get(best).band[0]))?id:best);const s=samples.get(id);choices.push({kind:"CONTINUE",vertex:cover.vertex_id,anchor:id,control:s.control_id,value:R(s.band[0])});}
  }
  const upper=max(uppers),chosen=choices.length?choices.reduce((a,b)=>gt(b.value,a.value)?b:a):null,lower=chosen?chosen.value:null,gap=chosen?S(upper,lower):null;
  const derived={lower:lower?P(lower):null,upper:P(upper),gap:gap?P(gap):null,tolerance_met:gap?!gt(gap,R(a.tolerance)):false,chosen_kind:chosen?.kind??null,chosen_vertex_id:chosen?.vertex??null,chosen_anchor_id:chosen?.anchor??null,chosen_control_id:chosen?.control??null};
  for(const[n,v]of Object.entries(derived))ck(eq(r[n],v),"global exact bound or selected witness "+n);
  const observation={...derived,status:chosen?"CONDITIONAL_GLOBAL_REAL_BOUNDS":"NO_ELIGIBLE_REAL_LOWER_WITNESS",all_original_vertex_ids:corners.map(c=>c.id),all_required_cover_ids:ids,cover_calls_started:a.covers.length,cover_calls_completed:a.covers.length,leaf_upper:leaves,per_cover_upper:uppers.slice(a.stop_band?1:0).map(P),symbolic_class_count:a.class_mode==="ALL_VERTICES"?null:ids.length};
  ck(j.cover_calls_started===a.covers.length&&j.cover_calls_completed===a.covers.length,"normal individual cover counts");
  for(const[n,v]of Object.entries(e))ck(eq(observation[n],v),"every present frozen expectation "+n);
  if(e.leaf_upper)ck(eq(leaves,e.leaf_upper),"all declared leaf uppers");
  ck(!r.machine_numeric_bridge_established&&!r.shared_neural_realizability_established&&!r.full_policy_setup_or_recursive_regret_established,"conditional scope retained");
 }
 const s=rows.at(-1);ck(normal===10&&negative===6&&leafCount===59&&started===61&&completed===58,"original complete work counts");
 ck(s.worker_predicates===711&&s.cases_completed===16&&s.candidate_calls_started===16&&s.reference_work.leaf_formulas===59,"actual summary");
 ck(["risk_calls","H_calls","model_calls","provider_calls","mask_law_evaluations","parameter_writes"].every(k=>s[k]===0),"zero non-interface work");
 ck(eq(s.source_before,s.source_after)&&eq(owner.source_before,owner.source_after)&&eq(owner.interpreter_before,owner.interpreter_after),"unchanged sources and interpreter");
 ck(owner.status==="PASS"&&owner.exit_code===0&&owner.child_launch_attempts===1&&owner.terminal_observed&&owner.streams_closed_after_terminal&&owner.worker_summary_accepted&&!owner.timed_out,"single terminal owner");
 ck(!owner.first_error&&owner.cleanup_errors.length===0&&owner.retention_errors.length===0&&owner.source_integrity_errors.length===0,"no concealed owner failure");
 return{status:"ROOT_VERIFIED_NESTED16_ACTUAL",root_checks:checks,independent_leaf_bounds:leafCount,cases:16,worker_checks:711,scope:"conditional cover arithmetic and retained refusal prefixes; external H/FW/physical feasibility remain premises"};
}
