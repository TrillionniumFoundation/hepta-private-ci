function independentlyCheckR2Trees(trees,diagnostic){
 let checks=0,products=0;const zero=[0n,1n],one=[1n,1n];
 const ok=(b,m)=>{checks++;if(!b)throw Error(m)};
 const gcd=(a,b)=>{a=a<0n?-a:a;while(b){let t=a%b;a=b;b=t}return a};
 const rat=(n,d=1n)=>{ok(d!==0n,"denominator");if(d<0n){n=-n;d=-d}const g=gcd(n,d);return[n/g,d/g]};
 const read=x=>rat(BigInt(x[0]),BigInt(x[1]));
 const add=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>{products++;return rat(a[0]*b[0],a[1]*b[1])};
 const div=(a,b)=>rat(a[0]*b[1],a[1]*b[0]);
 const cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0;
 const abs=a=>[a[0]<0n?-a[0]:a[0],a[1]];
 const sum=a=>a.reduce(add,zero);
 const eq=(a,b,m)=>ok(cmp(a,read(b))===0,m);
 const out=a=>a.map(String);
 const f32=(hex)=>{
  ok(/^[0-9a-f]{8}$/.test(hex),"f32 hex");
  const bytes=[0,2,4,6].map(i=>parseInt(hex.slice(i,i+2),16));
  const w=BigInt(bytes[0])+256n*BigInt(bytes[1])+65536n*BigInt(bytes[2])+16777216n*BigInt(bytes[3]);
  const s=w>>31n,e=Number((w>>23n)&255n),m=w&8388607n;
  ok(s===0n&&e<255,"positive finite policy");
  const n=e===0?m:m+8388608n,shift=e===0?-149:e-150;
  return shift>=0?rat(n<<BigInt(shift)):rat(n,1n<<BigInt(-shift));
 };
 const laws=["continuous_q","fine64_q","legacy_hamilton16"],built={};
 for(const [label,t] of Object.entries(trees)){
  ok(t.policy_nodes.length===9&&t.leaves.length===73&&t.payloads.length===76,"tree dimensions");
  let nodes=[];
  for(let k=0;k<9;k++){
   const n=t.policy_nodes[k],words=n.policy_f32_hex.match(/.{8}/g).map(f32),total=sum(words),p=words.map(x=>div(x,total));
   p.forEach((x,j)=>eq(x,n.normalized_represented_probabilities[j],"saved normalization"));
   const quotas=p.map(x=>mul(x,[11n,1n])),floors=quotas.map(x=>x[0]/x[1]),rem=quotas.map((x,j)=>sub(x,[floors[j],1n]));
   const left=11-Number(floors.reduce((a,b)=>a+b,0n)),order=[0,1,2,3,4].sort((a,b)=>-cmp(rem[a],rem[b])||a-b),winners=order.slice(0,left);
   const counts=floors.map((v,j)=>Number(v)+1+(winners.includes(j)?1:0));
   ok(JSON.stringify(counts)===JSON.stringify(n.integer_counts),"actual legacy counts");
   const N=1n<<60n,fq=p.map(x=>mul(x,[N,1n])),ff=fq.map(x=>x[0]/x[1]),fr=fq.map((x,j)=>sub(x,[ff[j],1n]));
   const fl=Number(N-ff.reduce((a,b)=>a+b,0n)),fo=[0,1,2,3,4].sort((a,b)=>-cmp(fr[a],fr[b])||a-b),fw=ff.map((v,j)=>v+(fo.slice(0,fl).includes(j)?1n:0n));
   const q={continuous_q:p.map(x=>div(add(one,mul([11n,1n],x)),[16n,1n])),fine64_q:fw.map(v=>rat(N+11n*v,16n*N)),legacy_hamilton16:counts.map(v=>rat(BigInt(v),16n))};
   const reported=diagnostic.nodes.find(x=>x.label===label&&x.node===k);ok(!!reported,"reported node");
   ok(JSON.stringify(counts)===JSON.stringify(reported.integer_counts),"reported counts");
   ok(JSON.stringify(winners)===JSON.stringify(reported.winners),"reported winners");
   for(const law of laws){eq(sum(q[law]),["1","1"],"node mass");q[law].forEach((x,j)=>eq(x,reported.actual_laws[law][j],"reported law"))}
   for(const pair of reported.all_ten_remainder_differences)eq(sub(rem[pair.i],rem[pair.j]),pair.remainder_difference,"pair remainder");
   nodes.push({p,quotas,floors,rem,winners,counts,q});
  }
  let probabilities={};
  for(const law of laws){
   const ps=Array.from({length:73},()=>null),root=nodes[0].q[law];ps[0]=root[4];
   for(let j=0;j<8;j++){
    const b=t.first_branches[j],child=nodes[j+1].q[law],reach=mul(root[b.first_action],[1n,2n]);ps[b.stop_leaf]=mul(reach,child[4]);
    for(let a=0;a<4;a++)for(const leaf of b.refine_leaves[a])ps[leaf]=mul(mul(reach,child[a]),[1n,2n]);
   }
   ok(ps.every(x=>x!==null),"all leaves assigned");eq(sum(ps),["1","1"],"leaf mass");probabilities[law]=ps;
  }
  const quality=t.leaves.map(l=>l.payload_ids.map((id,m)=>{ok(t.payloads[id].mode===["text","image","audio","video"][m],"payload mode");return read(t.payloads[id].quality)}));
  built[label]={nodes,probabilities,quality,t};
 }
 const anchor=built.anchor,rows=[];
 for(const r of diagnostic.coordinates){
  const b=built[r.label],p0=anchor.probabilities[r.law],p1=b.probabilities[r.law],m=r.modality;
  let M=zero,P=zero,M0=zero,C=zero,Q0=zero,Q1=zero,TV=zero,channels=Array.from({length:9},()=>zero);
  let mn=anchor.quality[0][m],mx=mn;
  for(let l=0;l<73;l++){
   const q0=anchor.quality[l][m],q1=b.quality[l][m],dq=sub(q1,q0),dp=sub(p1[l],p0[l]);
   const mi=mul(p1[l],dq),pi=mul(dp,q0),mi0=mul(p0[l],dq),ci=mul(dp,dq);
   M=add(M,mi);P=add(P,pi);M0=add(M0,mi0);C=add(C,ci);Q0=add(Q0,mul(p0[l],q0));Q1=add(Q1,mul(p1[l],q1));TV=add(TV,div(abs(dp),[2n,1n]));
   if(cmp(q0,mn)<0)mn=q0;if(cmp(q0,mx)>0)mx=q0;
   const e=r.exact_leaf_contributions[l];ok(e.leaf===l,"leaf index");
   eq(mi,e.media,"leaf media");eq(pi,e.routing,"leaf routing");eq(mi0,e.media_at_old_probability,"leaf media old");eq(ci,e.cross_term_allocated_to_media,"leaf cross");
   let rp=zero,cp=zero,cn=null;
   if(l===0)rp=dp;
   else for(let j=0;j<8;j++){
    const br=b.t.first_branches[j];let action=null,chance=one;
    if(br.stop_leaf===l)action=4;
    for(let a=0;a<4;a++)if(br.refine_leaves[a].includes(l)){action=a;chance=[1n,2n]}
    if(action===null)continue;
    cn=j+1;const root0=anchor.nodes[0].q[r.law][br.first_action],root1=b.nodes[0].q[r.law][br.first_action],child0=anchor.nodes[cn].q[r.law][action],child1=b.nodes[cn].q[r.law][action],chanceAll=mul([1n,2n],chance);
    rp=mul(mul(sub(root1,root0),child1),chanceAll);cp=mul(mul(root0,sub(child1,child0)),chanceAll);break;
   }
   ok(cmp(add(rp,cp),dp)===0,"channel probability identity");
   const rq=mul(rp,q0),cq=mul(cp,q0);channels[0]=add(channels[0],rq);if(cn!==null)channels[cn]=add(channels[cn],cq);
   eq(rq,e.routing_root,"leaf root");eq(cq,e.routing_child,"leaf child");ok(cn===e.child_node,"child index");
  }
  const delta=sub(Q1,Q0),bound=mul(sub(mx,mn),TV);
  for(const [value,key] of [[M,"media"],[P,"routing"],[M0,"media_at_old_probability"],[C,"cross_term_allocated_to_media"],[Q0,"anchor_quality"],[Q1,"candidate_quality"],[delta,"delta_quality"],[TV,"total_variation"],[bound,"routing_absolute_bound"]])eq(value,r[key],key);
  ok(cmp(add(M,P),delta)===0&&cmp(add(M0,C),M)===0&&cmp(sum(channels),P)===0,"aggregate identities");
  ok(cmp(abs(P),bound)<=0,"TV bound");
  channels.forEach((v,j)=>eq(v,r.routing_by_policy_node[j],"node routing"));
  rows.push({id:r.id,media:out(M),routing:out(P),delta:out(delta),total_variation:out(TV),routing_by_node:channels.map(out)});
 }
 let violations=0;
 for(const row of diagnostic.candidate_node_cell_checks){
  const old=anchor.nodes[row.node],n=built[row.label].nodes[row.node],bad=[];
  for(let a=0;a<5;a++){
   const lower=sub(n.quotas[a],[old.floors[a],1n]),upper=sub([old.floors[a]+1n,1n],n.quotas[a]);
   eq(lower,row.lower_floor_slacks_at_candidate[a],"lower slack");eq(upper,row.upper_floor_slacks_at_candidate[a],"upper slack");
   if(cmp(lower,zero)<0)bad.push("lower");if(cmp(upper,zero)<=0)bad.push("upper");
  }
  for(const w of old.winners)for(let l=0;l<5;l++)if(!old.winners.includes(l)){
   const gap=sub(sub(n.quotas[w],[old.floors[w],1n]),sub(n.quotas[l],[old.floors[l],1n])),strict=w>l,pass=strict?cmp(gap,zero)>0:cmp(gap,zero)>=0;
   const reported=row.anchor_winner_loser_slacks_at_candidate.find(x=>x.winner===w&&x.loser===l);
   eq(gap,reported.slack,"winner slack");ok(strict===reported.strict&&pass===reported.pass,"strict semantics");
   if(!pass)bad.push("winner_loser_"+w+"_"+l);
  }
  ok((bad.length===0)===row.anchor_fixed_floor_and_winner_cell,"cell result");
  if(bad.length){violations++;ok(bad.length===1&&bad[0]==="winner_loser_3_1","exact critical boundary")}
 }
 ok(rows.length===36&&violations===18,"complete fixed diagnosis");
 return{schema:"root-r2-existing-four-tree-independent-check-v1",normal:true,checks,rational_products:products,trees:4,policy_nodes:36,quality_coordinates:36,leaf_contributions:2628,cell_endpoints:27,violating_cell_endpoints:18,rows,not_claimed:["new model/codec/gradient calculation","full-cohort repeat","future error bound","candidate feasibility"],thetaF:null};
}