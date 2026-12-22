function peerStopCheck(material,assessment,compact,certificate){
 let checks=0;function need(c,m){checks++;if(!c)throw Error(m);}
 const abs=x=>x<0n?-x:x;
 function Q(n,d=1n){n=BigInt(n);d=BigInt(d);if(d<0n){n=-n;d=-d;}if(!d)throw Error("zero");let a=abs(n),b=d;while(b){const c=a%b;a=b;b=c;}return[n/a,d/a];}
 const q=a=>Q(a[0],a[1]),add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>Q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>Q(a[0]*b[1],a[1]*b[0]),cmp=(a,b)=>{const x=a[0]*b[1]-b[0]*a[1];return x<0n?-1:x>0n?1:0;},sum=xs=>xs.reduce(add,Q(0)),pair=a=>a.map(String);
 const same=(a,b,label)=>need(cmp(a,b)===0,label),le=(a,b)=>cmp(a,b)<=0;
 function f32(hex){const w=Number.parseInt(hex.match(/../g).reverse().join(""),16),e=(w>>>23)&255;need(e!==255,"finite probability");let n=BigInt(w&0x7fffff)+(e?1n<<23n:0n);if(w>>>31)n=-n;const k=e?e-150:-149;return k>=0?Q(n<<BigInt(k)):Q(n,1n<<BigInt(-k));}
 function hamilton(p,total){const a=p.map(v=>mul(v,Q(total))),v=a.map(x=>x[0]/x[1]),left=total-v.reduce((x,y)=>x+y,0n);need(left>=0n&&left<=4n,"Hamilton remainder");const order=[0,1,2,3,4].sort((i,j)=>-cmp(sub(a[i],Q(v[i])),sub(a[j],Q(v[j])))||i-j);for(let j=0;j<Number(left);j++)v[order[j]]++;return v;}
 function roundQ32(x){const scaled=mul(x,Q(1n<<32n)),sgn=scaled[0]<0n?-1n:1n,n=abs(scaled[0]),d=scaled[1],k=n/d,r=n%d;return Q(sgn*(k+(2n*r>d||2n*r===d&&k%2n===1n?1n:0n)),1n<<32n);}
 const meanCap=Q(3,4),tight=Q(12285,16384),h=x=>add(mul(Q(9,8),x),div(mul(mul(x,x),x),Q(64))),upper=q(certificate.universal_bounds.tight_NDU_CE_upper_interval[1]);
 const lawNames=["continuous_q","fine64_q","legacy_hamilton16"],massTables={},groupRows=[],videoRows=[];
 need(material.contexts.length===8&&assessment.node_law_audit.length===8&&compact.nodes.length===72,"full dimensions");
 for(let c=0;c<8;c++){
  const ctx=material.contexts[c];need(ctx.context===c&&ctx.leaves.length===73&&ctx.branches.length===8,"context indexing");
  const rows={continuous_q:[],fine64_q:[],legacy_hamilton16:[]};
  for(let n=0;n<9;n++){
   const a=assessment.node_law_audit[c][n],b=compact.nodes[c*9+n];
   need(a.node===n&&b.context===c&&b.node===n,"node indexing");
   need(a.legal_actions.join(",")==="0,1,2,3,4"&&a.policy_f32_hex===b.anchor_policy_f32_hex,"actual complete legal menu/policy identity");
   const raw=a.policy_f32_hex.match(/.{8}/g).map(f32),norm=sum(raw),p=raw.map(v=>div(v,norm));need(p.length===5,"five probabilities");
   p.forEach((v,j)=>{need(cmp(v,Q(0))>0,"positive actual probability");same(v,q(a.normalized_probability[j]),"exact original F32 normalization");});
   const legacy=hamilton(p,11n).map(x=>x+1n),fine=hamilton(p,1n<<60n);
   need(legacy.every((v,j)=>v===BigInt(a.Hamilton16_counts[j])&&v===BigInt(b.anchor_counts[j])),"independent actual legacy counts");
   rows.legacy_hamilton16.push(legacy.map(x=>Q(x,16)));
   rows.continuous_q.push(p.map(v=>div(add(Q(1),mul(Q(11),v)),Q(16))));
   rows.fine64_q.push(fine.map(v=>Q((1n<<60n)+11n*v,1n<<64n)));
   need(fine.every((v,j)=>v===BigInt(a.fine64.latent_weights[j])),"independent actual fine counts");
   for(const law of lawNames){const r=rows[law][n];same(sum(r),Q(1),"action normalization");r.forEach(v=>need(le(Q(1,16),v),"original minimum coverage"));need(le(r[4],Q(3,4)),"STOP upper coverage");}
  }
  massTables[c]={};
  for(const law of lawNames){
   const r=rows[law],mass=[r[0][4]];
   for(let b=0;b<8;b++){const reach=div(r[0][Math.floor(b/2)],Q(2));mass.push(mul(reach,r[b+1][4]));for(let a=0;a<4;a++){const p=div(mul(reach,r[b+1][a]),Q(2));mass.push(p,p);}}
   same(sum(mass),Q(1),"whole73-leaf law");
   mass.forEach((v,i)=>same(v,q(assessment.laws[law].leaf_probabilities[c][i]),"all actual saved masses"));massTables[c][law]=mass;
  }
  const caps=[];
  for(let i=0;i<73;i++){
   const l=ctx.leaves[i],depth=i===0?0:(i-1)%9===0?1:2,fees=[Q(5,32),Q(15,64),Q(19,64)];
   need(l.leaf===i&&l.depth===depth&&l.qualities.length===4,"leaf structure");
   same(q(l.fee),fees[depth],"actual fee");
   const v=l.qualities.map(q);v.forEach(x=>need(le(Q(0),x)&&le(x,Q(1)),"quality domain"));
   const joint=add(div(sum(v),Q(8)),div(v.reduce((a,b)=>le(a,b)?a:b),Q(2)));
   same(joint,q(l.joint_quality),"actual joint formula");same(sub(joint,fees[depth]),q(l.reward),"actual reward");same(roundQ32(q(l.reward)),q(l.phi),"actual ties-even Q32");
   need(le(Q(0),q(l.phi))&&le(q(l.phi),Q(1)),"eligible actual NDU domain");
   if(depth>0)need(le(q(l.phi),depth===1?Q(49,64):Q(45,64)),"actual exact depth ceiling");
   let cap=q(l.phi);
   if(depth===2&&l.path[2]===3){v[3]=Q(1);cap=roundQ32(sub(add(div(sum(v),Q(8)),div(v.reduce((a,b)=>le(a,b)?a:b),Q(2))),fees[2]));const saved=certificate.video_only_frozen_early_family.rows.find(x=>x.context===c&&x.leaf===i);need(!!saved,"complete video cap row");same(cap,q(saved.Q32_utility_cap),"video-perfect exact cap");videoRows.push({context:c,leaf:i,cap:pair(cap)});}
   need(le(q(l.phi),cap),"video cap monotonicity");caps.push(cap);
  }
  need(cmp(q(ctx.leaves[0].phi),meanCap)>0,"actual root exceeds universal continuation mean");
  for(let b=0;b<8;b++){
   const br=ctx.branches[b],stop=1+9*b;need(br.stop_leaf===stop&&br.first_action===Math.floor(b/2),"branch indexing");
   need(JSON.stringify(br.refine_leaves)===JSON.stringify([0,1,2,3].map(a=>[stop+1+2*a,stop+2+2*a])),"branch full refinements");
   br.refine_leaves.flat().forEach(i=>need(cmp(q(ctx.leaves[stop].phi),caps[i])>0,"actual frozen child dominates each video-perfect refinement"));
  }
 }
 for(const law of lawNames){
  const roots=assessment.laws[law].profiles.implicit_cubic_q8over9.root_public_classes;
  need(roots.length===8,"all actual public root classes");
  for(let c=0;c<8;c++){
   const rc=roots[c],ctx=material.contexts[c];need(rc.contexts.length===1&&rc.contexts[0]===c&&rc.root_public_sha256===ctx.root_public_sha256,"actual singleton root binding");same(q(rc.prior),Q(1,8),"root prior");
   const seen=new Set();
   for(const g of rc.groups){
    need(!g.zero_reach&&g.members.length>0,"positive actual public group");const values=[],weights=[];let stopMass=Q(0);
    for(let j=0;j<g.members.length;j++){
     const [ci,i]=g.members[j];need(ci===c&&i>=1&&i<=72&&!seen.has(i),"group exact partition member");seen.add(i);
     const br=ctx.branches[Math.floor((i-1)/9)];need(br.public_key===g.public_sha256,"actual public output identity grouping");
     const v=q(ctx.leaves[i].phi),w=massTables[c][law][i];values.push(v);weights.push(w);if(ctx.leaves[i].depth===1)stopMass=add(stopMass,w);
     same(v,q(g.local.values[j]),"group actual utility");same(w,q(g.local.weights[j]),"group actual physical weight");
    }
    const norm=sum(weights),p=weights.map(w=>div(w,norm)),mu=sum(values.map((v,j)=>mul(v,p[j]))),variance=sum(values.map((v,j)=>mul(p[j],mul(sub(v,mu),sub(v,mu))))),rhs=sub(mu,div(variance,Q(4))),ps=div(stopMass,norm);
    same(norm,q(g.mass),"group mass");same(mu,q(g.local.mean),"group mean");same(variance,q(g.local.variance),"group variance");same(rhs,q(g.local.rhs),"group rhs");
    need(le(ps,Q(3,4))&&le(mu,meanCap)&&le(rhs,tight),"public-mixture coverage and ceilings");
    const lo=q(g.local.value_interval[0]),hi=q(g.local.value_interval[1]);
    need(le(h(lo),rhs)&&le(rhs,h(hi))&&le(sub(hi,lo),Q(1,1n<<80n)),"actual local inverse enclosure");
    need(le(hi,upper),"actual public group NDU below universal upper enclosure");
    values.forEach(v=>need(le(Q(1,2),sub(Q(1),div(sub(v,mu),Q(2)))),"positive local utility derivative factor"));
    groupRows.push({law,context:c,public_sha256:g.public_sha256,members:g.members.length,stop_share:pair(ps),mean:pair(mu),rhs:pair(rhs)});
   }
   need(seen.size===72&&rc.groups.length===7,"all72 continuation leaves in7 actual groups");
  }
 }
 same(add(mul(Q(3,4),Q(49,64)),mul(Q(1,4),Q(45,64))),meanCap,"universal mixture mean");
 same(sub(meanCap,div(mul(mul(Q(3,4),Q(1,4)),Q(1,256)),Q(4))),tight,"universal tight rhs");
 need(cmp(Q(63,1024),Q(0))>0,"continuous rhs derivative lower bound");
 const lower=q(certificate.universal_bounds.tight_NDU_CE_upper_interval[0]);
 need(le(h(lower),tight)&&le(tight,h(upper))&&le(sub(upper,lower),Q(1,1n<<80n)),"independent polynomial upper enclosure");
 need(groupRows.length===168&&videoRows.length===128,"whole actual public-group and video row counts");
 const minRoot=material.contexts.map(c=>q(c.leaves[0].phi)).reduce((a,b)=>le(a,b)?a:b);
 same(sub(minRoot,meanCap),q(certificate.minimum_actual_root_mean_ceiling_gap),"minimum actual root gap");
 return{schema:"hepta.R21.N11.stop-ceiling.independent-peer-check.v1",checks,actual_probability_nodes:72,reconstructed_laws:3,
  exact_whole_leaf_mass_rows:1752,exact_actual_reward_rows:584,actual_public_groups:168,actual_context_branches:64,
  perfect_terminal_video_caps:128,minimum_root_mean_ceiling_gap:pair(sub(minRoot,meanCap)),tight_rhs:pair(tight),tight_ce_upper:pair(upper),
  public_groups:groupRows,video_caps:videoRows,model_calls:0,native_runs:0,nonlinear_optimizer_calls:0,source_only:true};
}

