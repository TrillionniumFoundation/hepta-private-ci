(() => {
const compiler=(() => {
"use strict";
const Q=16777216n, WIDTH=384, MAX_BITS=8192;
function need(ok,msg){if(!ok)throw Error(msg);}
function abs(x){return x<0n?-x:x;}
function bits(x){return abs(x).toString(2).length;}
function tick(w,k,n=1){w[k]=(w[k]||0)+n;need(w[k]<=10000000,"bounded counter:"+k);}
function track(w,k,x){const b=bits(x);need(b<=MAX_BITS,"bounded BigInt:"+k);w[k]=Math.max(w[k]||0,b);}
function rne(n,d,w,k){
 need(d>0n,"positive RNE denominator");if(w)tick(w,k||"rne");
 let a=abs(n),q=a/d,r=a%d;
 if(2n*r>d||(2n*r===d&&(q&1n)===1n))q++;
 return n<0n?-q:q;
}
function gramCompile(packets,ids,rhs,name){
 need(ids.length===rhs.length&&ids.length>0&&ids.length<=48,"Gram dimensions");
 const w={},n=ids.length;
 const X=ids.map(id=>{
  need(Number.isInteger(id)&&id>=0&&id<packets.length,"packet id");
  const row=packets[id].values;
  need(row.length===WIDTH&&row.every(x=>Number.isInteger(x)&&Math.abs(x)<=Number(Q)),"Q24 packet");
  return row.map(BigInt);
 });
 const h=rhs.map(x=>{need(Number.isInteger(x),"integer response ticks");return BigInt(x);});
 const G=Array.from({length:n},()=>Array(n).fill(0n));
 for(let i=0;i<n;i++)for(let j=i;j<n;j++){
  let v=0n;for(let k=0;k<WIDTH;k++){v+=X[i][k]*X[j][k];tick(w,"gram_dot_multiplies");}
  G[i][j]=G[j][i]=v;tick(w,"gram_dots");track(w,"gram_max_bits",v);
 }
 const A=G.map((row,i)=>row.concat([h[i]]));let prev=1n;
 const pivots=[];
 for(let k=0;k<n;k++){
  const pivot=A[k][k];need(pivot>0n,"positive leading Gram pivot");
  pivots.push(pivot.toString());tick(w,"fraction_free_pivots");
  for(let i=0;i<n;i++)if(i!==k){
   const aik=A[i][k];
   for(let j=0;j<=n;j++)if(j!==k){
    const numerator=pivot*A[i][j]-aik*A[k][j];
    tick(w,"fraction_free_multiplies",2);tick(w,"fraction_free_subtractions");
    track(w,"max_predivision_bits",numerator);
    need(numerator%prev===0n,"fraction-free exact division");
    tick(w,"fraction_free_remainder_checks");A[i][j]=numerator/prev;
    tick(w,"fraction_free_divisions");track(w,"max_matrix_entry_bits",A[i][j]);
   }
   A[i][k]=0n;
  }
  prev=pivot;
 }
 const det=A[0][0];need(det>0n,"positive Gram determinant");
 for(let i=0;i<n;i++)for(let j=0;j<n;j++)need(A[i][j]===(i===j?det:0n),"fraction-free diagonal determinant");
 const numerator=A.map(row=>row[n]);
 for(let i=0;i<n;i++){
  let v=0n;for(let j=0;j<n;j++){v+=G[i][j]*numerator[j];tick(w,"independent_gram_residual_multiplies");}
  need(v===h[i]*det,"independent exact G*y=h residual");tick(w,"exact_gram_residual_rows");
 }
 const weights=[];let roundError=0n;
 for(let k=0;k<WIDTH;k++){
  let v=0n;for(let i=0;i<n;i++){v+=X[i][k]*numerator[i];tick(w,"right_inverse_multiplies");}
  const p=rne(Q*v,det,w,"coefficient_rne");tick(w,"q24_scale_multiplies");
  need(abs(p)<=Q,"bounded rounded coefficient");
  const err=abs(p*det-Q*v);
  need(2n*err<=det,"half-tick coefficient error");roundError=err>roundError?err:roundError;
  weights.push(Number(p));
 }
 let normNum=0n;for(let i=0;i<n;i++){normNum+=h[i]*numerator[i];tick(w,"minimal_norm_multiplies");}
 need(normNum>=0n,"nonnegative exact minimal norm");
 let sq=0n,l1=0n,max=0n;
 for(const p0 of weights){const p=BigInt(p0);sq+=p*p;l1+=abs(p);max=max>abs(p)?max:abs(p);tick(w,"rounded_norm_multiplies");}
 return {name,packet_ids:ids,response_ticks:rhs,weights_q24:weights,
  exact_right_inverse:{gram_dimension:n,denominator:det.toString(),solution_numerators:numerator.map(String),
   exact_residual_rows:n,minimum_weight_l2_squared:[normNum.toString(),det.toString()],
   positive_pivot_count:pivots.length,first_pivot:pivots[0],last_pivot:pivots[pivots.length-1]},
  rounded:{l2_squared_q48:sq.toString(),l1_q24:l1.toString(),max_abs_q24:max.toString(),coefficient_error_ticks:[roundError.toString(),det.toString()]},
  arithmetic:w};
}
return {Q:Number(Q),rne,gramCompile};
})()
;
const verifier=(() => {
"use strict";
const Q=16777216n, C=Q/16n, HEAD_RADIUS=2097120n, CONTROL_RADIUS=8388480n;
function need(x,m){if(!x)throw Error(m);}
function abs(x){return x<0n?-x:x;}
function tick(w,k,n=1){w[k]=(w[k]||0)+n;need(w[k]<=2000000,"counter cap:"+k);}
function rne(n,d,w){
 need(d>0n,"positive RNE divisor");tick(w,"rne_calls");
 let q=abs(n)/d,r=abs(n)%d;
 if(2n*r>d||(2n*r===d&&(q&1n)===1n))q++;
 return n<0n?-q:q;
}
function clip(x,b,w,key){const y=x < -b ? -b : x>b?b:x;tick(w,key,Number(y!==x));return y;}
function head(p,x,w){
 need(p.length===384&&x.length===384,"head dimensions");
 need(p.every(v=>Number.isInteger(v)&&Math.abs(v)<=Number(Q)),"coefficient domain");
 need(x.every(v=>Number.isInteger(v)&&Math.abs(v)<=Number(Q)),"feature domain");
 need(p.reduce((s,v)=>s+BigInt(Math.abs(v)),0n)<=3n*Q,"side typed L1");
 tick(w,"head_attempts");const projection=[];
 for(let kind=0;kind<4;kind++){
  let total=0n;
  for(let j=0;j<384;j++){total+=BigInt(kind<2?0:p[j])*BigInt(x[j]);tick(w,"projection_multiplies");}
  projection.push(clip(rne(total,Q,w),8n*Q,w,"projection_clips"));
 }
 const [query,key,value,local]=projection;
 tick(w,"attention_score_multiplies");
 const weight=Q+clip(rne(query*key,Q,w),Q,w,"attention_weight_clips");
 need(weight>0n,"positive one-row attention");tick(w,"attention_value_multiplies");
 const relation=rne(weight*value,weight,w);
 need((relation+local)%2n===0n,"paired exact projection");
 const score=clip((relation+local)/2n,8n*Q,w,"head_output_clips");
 tick(w,"attention_pairs");tick(w,"head_returns");return score;
}
function build(basis,rank,cap){
 const w={},W=Array.from({length:800},()=>[0,0,0,0]),bias=[-262144,262144,262144,-262144];
 const rL=basis.route_left.weights_q24,rR=basis.route_right.weights_q24;
 const eL=basis.emit_left.weights_q24,eR=basis.emit_right.weights_q24;
 const nz=x=>x===0?0:x;
 for(let j=0;j<384;j++){
  W[j]=[eL[j],rL[j],nz(-rL[j]),nz(-eL[j])];
  W[j+384]=[eR[j],rR[j],nz(-rR[j]),nz(-eR[j])];
 }
 W[781]=[1048576,-1048576,-1048576,1048576];
 const feasibility=[];
 for(let a=0;a<4;a++){
  const s=[];
  for(let side=0;side<2;side++){
   let v=0n;for(let j=side*384;j<(side+1)*384;j++){const p=BigInt(W[j][a]);v+=p*p;tick(w,"C_head_squares");}
   need(v<=HEAD_RADIUS*HEAD_RADIUS,"original side L2 C");s.push(v.toString());
  }
  let l1=0n;for(let j=768;j<800;j++)l1+=abs(BigInt(W[j][a]));
  need(l1<=CONTROL_RADIUS&&abs(BigInt(bias[a]))<=HEAD_RADIUS,"original control/bias C");
  feasibility.push({action:a,head_l2_squared_q48:s,control_l1_q24:l1.toString(),abs_bias_q24:Math.abs(bias[a])});
 }
 const rows=[];let minimumGap=null, maximumBinary=0n, maximumMixed=0n;
 for(const row of cap.required){
  const xs=[rank.packet_sets.left[row.left].values,rank.packet_sets.right[row.right].values];
  const ctrl=rank.packet_sets.controls[row.controls].values,mixed=[],scores=[],projections=[];
  for(let a=0;a<4;a++){
   const pp=[head(W.slice(0,384).map(v=>v[a]),xs[0],w),head(W.slice(384,768).map(v=>v[a]),xs[1],w)];
   projections.push(pp);
   let total=BigInt(bias[a])*Q;tick(w,"control_bias_multiplies");
   for(let j=0;j<32;j++){total+=BigInt(W[768+j][a])*BigInt(ctrl[j]);tick(w,"control_multiplies");}
   const m=pp[0]+pp[1]+rne(total,Q,w);need(abs(m)<=53n*Q/8n,"complete critic bound");
   mixed.push(m);maximumMixed=abs(m)>maximumMixed?abs(m):maximumMixed;
   const v=clip(m,C,w,"critic_value_clips");scores.push((v<<8n)*64n);tick(w,"control_returns");
  }
  const legal=[0,1,2,3].filter(a=>row.legal[a]);
  need(legal.length>0&&row.legal[row.target],"actual legal mask");
  let best=scores[legal[0]];for(const a of legal)if(scores[a]>best)best=scores[a];
  const ties=legal.filter(a=>scores[a]===best),selected=ties.length===1?ties[0]:3;
  const alternatives=legal.filter(a=>a!==row.target);
  let gap=null;for(const a of alternatives){const g=mixed[row.target]-mixed[a];gap=gap===null||g<gap?g:gap;}
  if(gap!==null)minimumGap=minimumGap===null||gap<minimumGap?gap:minimumGap;
  const route=projections[1][0]+projections[1][1],emit=projections[0][0]+projections[0][1];
  maximumBinary=[abs(route),abs(emit),maximumBinary].reduce((a,b)=>a>b?a:b);
  need(mixed[1]+mixed[2]===2n*(row.phase_q24===0?262144n:-262144n),"integer route mirror");
  need(mixed[0]+mixed[3]===2n*(row.phase_q24===0?-262144n:262144n),"integer emit mirror");
  need(selected===row.target,"required selected native slot at gid "+row.gid);
  rows.push({gid:row.gid,target:row.target,selected,legal:row.legal,
   projections_q24:projections.map(v=>v.map(Number)),mixed_q24:mixed.map(Number),
   scores_q32:scores.map(Number),ties,route_q24:Number(route),emit_q24:Number(emit),
   target_gap_q24:gap===null?null:Number(gap)});
  tick(w,"required_key_checks");
 }
 need(rows.length===88,"required 88 count");
 return {
  schema:"hepta.fit64.direct-native-actor-candidate.v1",
  source_required_pin:{blob:"f00729757606c4854d884287f4d06e2c42faf3a9",bytes:13529,sha256:"10bfa0216f5dd91d8636f27b82ebee609b3c2e8d25c6cc42759b9f239979259d"},
  source_packet_rank_pin:{blob:"cec1b761348351c651d71a7a6de22d1fb8ad8037",bytes:305799,sha256:"8db1c8a45270a0a0a7ce22c142b3b7d7a3790f054a7f7e23446444b24b0db777"},
  branch:"forbid_233_2",Q24:Number(Q),weight_shape:[800,4],
  weights_q24:W,bias_q24:bias,
  master_definition:"Each integer code divided by 2^24 is an exactly representable F64; all integer zero entries use positive F64 zero.",
  construction:{method:"two shared acyclic binary potentials, three exact minimum-L2 Gram right-inverse systems, coefficient RNE, exact integer phase gate",
   response_scale_ticks:64,route_gauge:[3,2],emit_gauge:[1,1],gate_G_q24:262144,phase_index:781,
   solved_systems:[16,16,39],emit_left_zero_rows:33,
   new_fit_updates:0,search_retries:0,changed_components:["four action CRITIC columns and biases"]},
  exact_C:{head_radius_q24:Number(HEAD_RADIUS),control_radius_q24:Number(CONTROL_RADIUS),actions:feasibility,all_pass:true},
  cached_arithmetic_native_check:{rows,all88_match:true,all_unique:rows.every(r=>r.ties.length===1),
   minimum_target_gap_q24:Number(minimumGap),maximum_abs_binary_q24:Number(maximumBinary),
   maximum_abs_mixed_q24:Number(maximumMixed),arithmetic:w},
  evidence_scope:{backend:"functions.exec V8 BigInt, already cached public packets and returned required policy",
   actual_python_reader_run:false,actual_typed_export_run:false,new_H_calls:0,
   host_reference_acceptance_pending:true,production_adoption:false,
   risk_cost_NDU_inheritance:"Conditional on parent full branch acceptance and original typed-reader confirmation of these same required slots; raw score logs may differ."}
 };
}
return {build};
})()
;

function compileDirectActor(rank,cap){
 const need=(x,m)=>{if(!x)throw Error(m);};
 need(rank.schema==="hepta.root.exact-public-packet-rank-witness.v1"&&rank.Q===16777216,"rank schema/Q");
 need(cap.schema==="hepta.fit64.best-forbidden-branch-required-policy.v1"&&cap.required.length===88,"required policy schema/count");
 const binding=new Map(rank.choice_bindings.map(x=>[x.gid,x])),seen=new Set();
 for(const r of cap.required){
  need(!seen.has(r.gid),"unique required gid");seen.add(r.gid);
  const b=binding.get(r.gid);
  need(!!b&&["left","right","controls"].every(k=>b[k]===r[k]),"complete public-packet join");
  const cv=rank.packet_sets.controls[r.controls].values;
  need(cv.length===32&&cv.every(x=>Number.isInteger(x)&&Math.abs(x)<=rank.Q)&&cv[13]===r.phase_q24,"public phase/control join");
  need(r.legal.length===4&&r.legal.every(x=>typeof x==="boolean")&&r.legal[r.target],"original legal mask");
  const isRoot=r.phase_q24===0;
  need(isRoot?[1,2].includes(r.target):(r.phase_q24===8388608&&[0,3].includes(r.target)),"actual new target phases");
  const h=cap.binary_dags[isRoot?"route":"emit"].height;
  const hl=h["L"+r.left],hr=h["R"+r.right];
  need(Number.isInteger(hl)&&Number.isInteger(hr)&&hl>=0&&hr>=0&&hl<=3&&hr<=3,"bounded integer potentials");
  const positive=r.target===(isRoot?1:0);
  need(positive?hl-hr>=1:hl-hr<=-1,"strict shared binary potential");
 }
 const root=cap.required.filter(r=>r.phase_q24===0),post=cap.required.filter(r=>r.phase_q24===8388608);
 need(root.length===32&&post.length===56,"32/56 actual phases");
 const ids=(rows,key)=>[...new Set(rows.map(r=>r[key]))].sort((a,b)=>a-b);
 const rl=ids(root,"left"),rr=ids(root,"right"),el=ids(post,"left"),er=ids(post,"right");
 need(el.every(id=>cap.binary_dags.emit.height["L"+id]===1),"exact zero emitter-left solution");

 const basis={
  route_left:compiler.gramCompile(rank.packet_sets.left,rl,rl.map(id=>32*(2*cap.binary_dags.route.height["L"+id]-3)),"route_left"),
  route_right:compiler.gramCompile(rank.packet_sets.right,rr,rr.map(id=>32*(3-2*cap.binary_dags.route.height["R"+id])),"route_right"),
  emit_left:{name:"emit_left",packet_ids:el,response_ticks:el.map(()=>0),weights_q24:Array(384).fill(0),exact_zero_solution:true,arithmetic:{zero_rhs_rows:el.length}},
  emit_right:compiler.gramCompile(rank.packet_sets.right,er,er.map(id=>64*(1-cap.binary_dags.emit.height["R"+id])),"emit_right")
 };
 return {candidate:verifier.build(basis,rank,cap),basis};
}
return compileDirectActor;
})()
