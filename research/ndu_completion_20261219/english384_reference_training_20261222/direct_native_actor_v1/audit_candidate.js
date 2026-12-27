// Pure exact arithmetic review; inputs are the frozen graph, branch and candidate.
module.exports = function(graph,branch,candidate){
 const Q=16777216n,headBound=2097120n,controlBound=8388480n;
 const checks={},failures=[];const ck=(name,ok)=>{checks[name]=(checks[name]||0)+1;if(!ok)failures.push(name)};
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const round=(v,d)=>{const sign=v<0n?-1n:1n,a=v<0n?-v:v;let n=a/d,r=a%d;if(2n*r>d||(2n*r===d&&n%2n))n++;return sign*n};
 const clip=(v,b)=>v< -b?-b:v>b?b:v;
 const W=candidate.weights_q24,B=candidate.bias_q24;
 ck("original800x4",W.length===800&&W.every(row=>row.length===4&&row.every(Number.isSafeInteger))&&B.length===4&&B.every(Number.isSafeInteger));
 if(failures.length)throw Error(failures.join(","));
 const columns=[];
 for(let a=0;a<4;a++){
  const l2=[0,1].map(s=>W.slice(384*s,384*(s+1)).reduce((sum,r)=>sum+BigInt(r[a])**2n,0n));
  const l1=W.slice(768).reduce((sum,r)=>sum+BigInt(Math.abs(r[a])),0n),bias=BigInt(Math.abs(B[a]));
  ck("original_C",l2.every(v=>v<=headBound**2n)&&l1<=controlBound&&bias<=headBound);
  ck("p_over_Q_exact_binary64",W.every(r=>Math.abs(r[a])<2**53)&&Math.abs(B[a])<2**53);
  columns.push({a,side_squared:l2.map(String),control_l1:String(l1),abs_bias:String(bias)});
 }
 const selected=branch.oracle_result.selected_policy,actualRows=[],cached=new Map(candidate.cached_arithmetic_native_check.rows.map(r=>[r.gid,r]));
 let minimum=null,clipped=0;
 for(const [gid,n]of Object.entries(selected.nodes)){
  if(n.kind!=="choice")continue;
  const original=graph.nodes[gid],x=original.query_input_q24,legal=original.legal;
  ck("original_public800",x.length===800&&x.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<=Number(Q)));
  const projection=[],mixed=[],score=[];
  for(let a=0;a<4;a++){
   const sides=[0,1].map(s=>{let dot=0n;for(let j=0;j<384;j++)dot+=BigInt(W[s*384+j][a])*BigInt(x[s*384+j]);const v=round(dot,Q);ck("unclipped_head",clip(v,8n*Q)===v);return clip(v,8n*Q)});
   let control=BigInt(B[a])*Q;for(let j=768;j<800;j++)control+=BigInt(W[j][a])*BigInt(x[j]);
   const m=sides[0]+sides[1]+round(control,Q),limited=clip(m,Q/16n);clipped+=Number(m!==limited);
   projection.push(sides.map(Number));mixed.push(Number(m));score.push(Number(limited*16384n));
  }
  const max=Math.max(...score.filter((_,a)=>legal[a])),ties=score.flatMap((v,a)=>legal[a]&&v===max?[a]:[]);
  const action=ties.length===1?ties[0]:3,target=Number(n.selected_action);
  ck("same_native_selected_slot",action===target&&String(action)===selected.by_choice_gid[gid]);
  ck("unique_maximum",ties.length===1&&ties[0]===target);
  const gap=mixed[target]-Math.max(...mixed.filter((_,a)=>legal[a]&&a!==target));minimum=minimum===null?gap:Math.min(minimum,gap);
  const old=cached.get(gid);ck("candidate_independent_row_join",!!old&&old.target===target&&old.selected===action&&same(old.legal,legal)&&same(old.projections_q24,projection)&&same(old.mixed_q24,mixed)&&same(old.scores_q32,score)&&same(old.ties,ties));
  actualRows.push({gid,target,action,margin_q24:gap});
 }
 ck("complete88_noextra",actualRows.length===88&&cached.size===88);
 ck("minimum126_and_no_clips",minimum===126&&clipped===0);
 return{schema:"hepta.root.direct-native-candidate-preH-review.v1",accepted:failures.length===0,checks,check_count:Object.values(checks).reduce((a,b)=>a+b,0),failures,columns,rows:actualRows,minimum_margin_q24:minimum,clips:clipped,original_reader_executed:false,actual_typed_exports_executed:false,method:"Independent BigInt side-dot/RNE/control/clip/tie check; paired-head identity follows original zero-query/key and value=local source. H typed-export/native-reader confirmation remains required."};
};
