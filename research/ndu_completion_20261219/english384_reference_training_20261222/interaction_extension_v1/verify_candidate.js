(function(rank,required,candidate,certificate,base,graph,oldPolicy){
 const canonical=function(v){function norm(x){if(Array.isArray(x))return x.map(norm);if(x&&typeof x==="object"){const o={};for(const k of Object.keys(x).sort())o[k]=norm(x[k]);return o;}if(typeof x==="number"&&!Number.isFinite(x))throw Error("nonfinite");return x;}return JSON.stringify(norm(v)).replace(/[\u007f-\uffff]/g,x=>"\\u"+x.charCodeAt(0).toString(16).padStart(4,"0"))+"\n";},same=(a,b)=>canonical(a)===canonical(b);
 const checks={},failures=[];function ck(n,v){checks[n]=(checks[n]||0)+1;if(!v)failures.push(n);}
 const Q=16777216n,abs=x=>x<0n?-x:x,clip=(x,b)=>x< -b?-b:x>b?b:x;
 const rnd=(v,d)=>{const s=v<0n?-1n:1n,a=abs(v);let q=a/d,r=a%d;if(2n*r>d||(2n*r===d&&q%2n))q++;return s*q;};
 const W=candidate.weights_q24,B=candidate.bias_q24,G=certificate.gram;
 ck("full_integer_dimensions",W.length===800&&W.every(r=>r.length===4&&r.every(Number.isSafeInteger))&&B.length===4&&B.every(Number.isSafeInteger));
 ck("unchanged_bias_control_and_route",same(B,base.bias_q24)&&W.every((row,i)=>row.every((v,a)=>(i>=384&&i<768&&(a===0||a===3))||v===base.weights_q24[i][a])));
 const norms=[];for(let a=0;a<4;a++){const s=[0,1].map(side=>W.slice(side*384,(side+1)*384).reduce((v,r)=>v+BigInt(r[a])**2n,0n)),l=W.slice(768).reduce((v,r)=>v+BigInt(Math.abs(r[a])),0n);
  ck("original_inner_C",s.every(v=>v<=2097120n**2n)&&l<=8388480n&&BigInt(Math.abs(B[a]))<=2097120n);
  norms.push({action:a,side_squared:s.map(String),control_l1:String(l),bias_abs:Math.abs(B[a])});
 }
 const X=G.packet_ids.map(i=>rank.packet_sets.right[i].values.map(BigInt)),h=G.response_ticks.map(BigInt),n=G.exact_right_inverse.solution_numerators.map(BigInt),d=BigInt(G.exact_right_inverse.denominator);
 ck("complete40_exact_basis",X.length===40&&new Set(G.packet_ids).size===40&&h.length===40&&n.length===40&&d>0n&&G.packet_ids.includes(37));
 const t=Array.from({length:384},(_,k)=>X.reduce((v,row,i)=>v+row[k]*n[i],0n));
 for(let i=0;i<40;i++){const lhs=X[i].reduce((v,x,k)=>v+x*t[k],0n);ck("independent_D_Dtranspose_residual",lhs===d*h[i]);}
 for(let k=0;k<384;k++){const rounded=rnd(Q*t[k],d);ck("independent_coefficient_RNE",rounded===BigInt(W[384+k][0])&&rounded===-BigInt(W[384+k][3])&&rounded===BigInt(G.weights_q24[k]));}
 const actualOld=Object.entries(oldPolicy.nodes).filter(([,n])=>n.kind==="choice").map(([gid,n])=>[gid,Number(n.selected_action)]),byTarget=new Map(actualOld);
 ck("exact_old_complete_choice_set",actualOld.length===88&&required.required.length===88&&required.required.every(r=>byTarget.get(r.gid)===r.target)&&new Set(required.required.map(r=>r.gid)).size===88);
 const evidence=new Map(candidate.exact_readout.rows.map(r=>[r.gid,r])),rows=[];let margin=null,clips=0;
 for(const row of required.required){
  const gn=graph.nodes[row.gid],x=gn.query_input_q24,target=byTarget.get(row.gid),legal=gn.legal;
  const packed=rank.packet_sets.left[row.left].values.concat(rank.packet_sets.right[row.right].values,rank.packet_sets.controls[row.controls].values);
  ck("full_original800_public_input",same(x,packed)&&x.length===800);
  ck("actual_original_legal_mask",legal.length===4&&legal.every(x=>typeof x==="boolean")&&legal[target]===true&&(row.legal===null||same(row.legal,legal)));
  const projections=[],mixed=[];
  for(let a=0;a<4;a++){
   const side=[0,1].map(s=>{let dot=0n;for(let k=0;k<384;k++)dot+=BigInt(W[s*384+k][a])*BigInt(x[s*384+k]);return clip(rnd(dot,Q),8n*Q);});
   let ctl=BigInt(B[a])*Q;for(let k=768;k<800;k++)ctl+=BigInt(W[k][a])*BigInt(x[k]);
   const m=side[0]+side[1]+rnd(ctl,Q);ck("original_bound_before_fusion",abs(m)<=53n*Q/8n);projections.push(side);mixed.push(m);
  }
  const product=(projections[1][0]+32n)*(projections[1][1]+32n),joint=-rnd(7n*product,512n);
  mixed[1]+=joint;mixed[2]-=joint;
  const scores=mixed.map(z=>{const y=clip(z,Q/16n);clips+=Number(y!==z);return y*16384n;});
  let maximum=null;for(let a=0;a<4;a++)if(legal[a]&&(maximum===null||scores[a]>maximum))maximum=scores[a];
  const ties=[0,1,2,3].filter(a=>legal[a]&&scores[a]===maximum),selected=ties.length===1?ties[0]:3;
  ck("actual_legal_selector_old_target",selected===target&&ties.length===1);
  const allBest=scores.reduce((a,b)=>a>b?a:b),allTies=[0,1,2,3].filter(a=>scores[a]===allBest);
  ck("all_four_strict_dominance",allTies.length===1&&allTies[0]===target);
  const gap=[0,1,2,3].filter(a=>a!==target).map(a=>(scores[target]-scores[a])/16384n).reduce((a,b)=>a<b?a:b);
  margin=margin===null?gap:gap<margin?gap:margin;
  const saved=evidence.get(row.gid);
  ck("full_integer_evidence_join",!!saved&&saved.target===target&&saved.selected===selected&&same(saved.projections_q24,projections.map(p=>p.map(Number)))&&saved.product_q48===String(product)&&saved.cross_q24===Number(joint)&&same(saved.mixed_q24,mixed.map(Number))&&same(saved.scores_q32,scores.map(String))&&saved.gap_q24===Number(gap));
  rows.push({gid:row.gid,target,selected,actual_legal:legal,margin_q24:Number(gap)});
 }
 ck("all88_min16_no_clip",rows.length===88&&evidence.size===88&&margin===16n&&clips===0);
 const H=8n*Q+32n,N=7n*H*H,J=rnd(N,512n),mix=16n*Q+8388480n+2097120n+J;
 ck("full_domain_signed64",N===126100849695923200n&&N<2n**57n&&J===246290722062350n&&mix===246291000983406n&&mix<2n**48n);
 return{schema:"hepta.root.public-single-cross-independent-review.v1",accepted:failures.length===0,checks,check_count:Object.values(checks).reduce((a,b)=>a+b,0),failures,independent_exact_residual_rows:40,independent_coefficient_RNE:384,full_old_active_choices:88,all_original_masks_verified:true,previous_missing_mask:{gid:"1635",actual:graph.nodes["1635"].legal},norms,min_gap_q24:Number(margin),clips,rows,integer_numerator_abs_max:String(N),integer_mixed_abs_max:String(mix),new_H:0,new_python_calls:0,new_oracle:0,new_fit:0,new_flow:0,new_rollout:0,original_native_class:false,actual_extended_reader_accepted:false,physical_service_fee_acceptance:false};
})
