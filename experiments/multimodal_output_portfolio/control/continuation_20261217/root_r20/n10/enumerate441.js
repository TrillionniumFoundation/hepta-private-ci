function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){[a,b]=[b,a%b];}return a;}
function F(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return [n/g,d/g];}
const parse=x=>F(x[0],x[1]), add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]), sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]), mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]), div=(a,b)=>F(a[0]*b[1],a[1]*b[0]), cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0, pair=a=>a.map(String), approx=a=>Number(a[0])/Number(a[1]);
const sum=a=>a.reduce(add,F(0)), min=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y), max=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y);
function rn(a){const sign=a[0]<0n?-1n:1n,n=a[0]*sign,q=n/a[1],r=n%a[1],twice=r*2n;return sign*(q+(twice>a[1]||(twice===a[1]&&q%2n===1n)?1n:0n));}
function f32hex(h){if(h.length!==8)throw Error("word");const u=parseInt(h.match(/../g).reverse().join(""),16)>>>0,s=(u>>>31)?-1n:1n,e=(u>>>23)&255,m=BigInt(u&0x7fffff);if(e===255)throw Error("nonfinite");const n=e?s*((1n<<23n)+m):s*m,k=e?e-150:-149;return k>=0?F(n<<BigInt(k)):F(n,1n<<BigInt(-k));}
function lawRows(nodes){return nodes.map(n=>{const ps=n.policy_f32_hex.match(/.{8}/g).map(f32hex);const total=sum(ps),p=ps.map(x=>div(x,total));if(!p.every((x,i)=>cmp(x,parse(n.normalized_represented_probabilities[i]))===0))throw Error("raw policy mismatch");if(n.legal_actions.join(",")!=="0,1,2,3,4")throw Error("unsupported");const continuous=p.map(x=>div(add(F(1),mul(F(11),x)),F(16)));const quota=p.map(x=>mul(x,F(1n<<60n))),w=quota.map(x=>x[0]/x[1]),left=(1n<<60n)-w.reduce((a,b)=>a+b,0n);const order=[0,1,2,3,4].sort((a,b)=>-cmp(sub(quota[a],F(w[a])),sub(quota[b],F(w[b])))||a-b);for(let i=0;i<Number(left);i++)w[order[i]]++;return {continuous_q:continuous,fine64_q:w.map(x=>F((1n<<60n)+11n*x,1n<<64n)),legacy_hamilton16:n.integer_counts.map(x=>F(x,16))};});}
function masses(rows,law){const r=rows.map(x=>x[law]);const out=[r[0][4]];for(let n=0;n<8;n++){const reach=div(r[0][Math.floor(n/2)],F(2));out.push(mul(reach,r[n+1][4]));for(let j=0;j<4;j++){const x=div(mul(reach,r[n+1][j]),F(2));out.push(x,x);}}if(cmp(sum(out),F(1)))throw Error("whole law");return out;}

function implicit(values,weights){
 const norm=sum(weights),p=weights.map(x=>div(x,norm)),mu=sum(values.map((x,i)=>mul(x,p[i]))),variance=sum(values.map((x,i)=>mul(p[i],mul(sub(x,mu),sub(x,mu))))),rhs=sub(mu,div(variance,F(4)));
 if(cmp(rhs,F(0))<0||cmp(rhs,F(1))>0)throw Error("implicit domain");
 const G=1n<<80n,G2=G*G,G3=G2*G,target=64n*G3*rhs[0];let k=0n;
 for(let i=79n;i>=0n;i--){const n=k+(1n<<i);if((72n*n*G2+n*n*n)*rhs[1]<=target)k=n;}
 const exact=(72n*k*G2+k*k*k)*rhs[1]===target;return [F(k,G),F(k+(exact?0n:1n),G)];
}
function frozenCatalogAudit(derived,floors){
 const events=[null];for(let a=0;a<5;a++)for(let b=0;b<5;b++)if(a!==b)events.push([a,b]);
 const input=derived.map((c,ci)=>({context:ci,tree:c.tree,leaves:c.leaves.map(l=>({...l,qualities:l.qualities.map(parse),phi:parse(l.phi),fee:parse(l.fee)}))}));
 const C0=sum(input.map(c=>sum(c.leaves.map(l=>mul(F(l.count,1024),l.fee))))).map((x,i)=>i===1?x*8n:x);
 const baseCost=F(C0[0],C0[1]);
 const move=(k,e)=>{const v=k.slice();if(e){v[e[0]]--;v[e[1]]++;}return v;};
 const inner=new Map();
 for(let ce=0;ce<events.length;ce++)for(const c of input){
  const groups=new Map();
  c.tree.first_branches.forEach((b,n)=>{let v=groups.get(b.public_key);if(!v){v={action:b.first_action,branches:[],values:[],weights:[]};groups.set(b.public_key,v);}if(v.action!==b.first_action)throw Error("public action collision");
   const k=move(c.tree.policy_nodes[n+1].integer_counts,events[ce]);if(k.some(x=>x<1)||k.reduce((a,b)=>a+b)!==16)throw Error("illegal count transfer");
   const v2=c.leaves.slice(1+9*n,10+9*n).map(l=>l.phi),w=[F(k[4],16)];
   for(let a=0;a<4;a++)w.push(F(k[a],32),F(k[a],32));
   v.branches.push(n);v.values.push(...v2);v.weights.push(...w);});
  inner.set(ce+"/"+c.context,[...groups.values()].map(g=>({...g,interval:implicit(g.values,g.weights)})));
 }
 const rows=[];
 for(let re=0;re<events.length;re++)for(let ce=0;ce<events.length;ce++){
  const per=[],qualityFailures=[];let mean=F(0),fee=F(0),ndu=[F(0),F(0)];
  for(const c of input){
   const root=move(c.tree.policy_nodes[0].integer_counts,events[re]);if(root.some(x=>x<1)||root.reduce((a,b)=>a+b)!==16)throw Error("root count transfer");
   const mass=[F(root[4],16)];
   for(let n=0;n<8;n++){const k=move(c.tree.policy_nodes[n+1].integer_counts,events[ce]),reach=F(root[Math.floor(n/2)],32);mass.push(mul(reach,F(k[4],16)));for(let a=0;a<4;a++){const v=mul(reach,F(k[a],32));mass.push(v,v);}}
   if(cmp(sum(mass),F(1)))throw Error("mass");
   for(let m=0;m<4;m++){const q=sum(c.leaves.map((l,i)=>mul(l.qualities[m],mass[i])));if(cmp(q,parse(floors[c.context][m]))<0)qualityFailures.push({context:c.context,mode:m,margin:pair(sub(q,parse(floors[c.context][m])))});}
   mean=add(mean,div(sum(c.leaves.map((l,i)=>mul(l.phi,mass[i]))),F(8)));
   fee=add(fee,div(sum(c.leaves.map((l,i)=>mul(l.fee,mass[i]))),F(8)));
   const groups=inner.get(ce+"/"+c.context),weights=[F(root[4],16),...groups.map(g=>F(root[g.action]*g.branches.length,32))];
   const lower=implicit([c.leaves[0].phi,...groups.map(g=>g.interval[0])],weights),upper=implicit([c.leaves[0].phi,...groups.map(g=>g.interval[1])],weights);
   ndu=[add(ndu[0],div(lower[0],F(8))),add(ndu[1],div(upper[1],F(8)))];
  }
  rows.push({id:"root_"+re+"_child_"+ce,root_event:events[re],child_event:events[ce],original_legacy32_pass:qualityFailures.length===0,quality_failure_count:qualityFailures.length,first_quality_failures:qualityFailures.slice(0,4),mean:pair(mean),fee:pair(fee),cost_at_most_anchor:cmp(fee,baseCost)<=0,NDU:ndu.map(pair),actual_shared_theta_realization:re===0&&ce===0,actual_new_native_candidate_run:false,continuous_and_fine64_original_gates_not_claimed:true});
 }
 const feasible=rows.filter(r=>r.original_legacy32_pass&&r.cost_at_most_anchor);
 const bestMean=feasible.slice().sort((a,b)=>-cmp(parse(a.mean),parse(b.mean))||a.id.localeCompare(b.id))[0];
 const bestNDU=feasible.slice().sort((a,b)=>-cmp(parse(a.NDU[0]),parse(b.NDU[0]))||a.id.localeCompare(b.id))[0];
 const bestResource=feasible.slice().sort((a,b)=>cmp(parse(a.fee),parse(b.fee))||a.id.localeCompare(b.id))[0];
 let crossing=null;
 for(const a of feasible){for(const b of feasible){if(cmp(parse(a.mean),parse(b.mean))>0&&cmp(parse(b.NDU[0]),parse(a.NDU[1]))>0){crossing={mean_preferred:a.id,NDU_preferred:b.id,mean_loss:pair(sub(parse(b.mean),parse(a.mean))),NDU_gain_lower:pair(sub(parse(b.NDU[0]),parse(a.NDU[1]))),same_exact_fee:cmp(parse(a.fee),parse(b.fee))===0};break;}}if(crossing)break;}
 const costGroups=new Map();for(const x of feasible){const k=x.fee.join("/");if(!costGroups.has(k))costGroups.set(k,[]);costGroups.get(k).push(x);}
 const equalCostFrontiers=[...costGroups.entries()].map(([cost,rs])=>{const m=rs.slice().sort((a,b)=>-cmp(parse(a.mean),parse(b.mean))||a.id.localeCompare(b.id))[0],n=rs.slice().sort((a,b)=>-cmp(parse(a.NDU[0]),parse(b.NDU[0]))||a.id.localeCompare(b.id))[0];return {cost,points:rs.length,best_mean:m.id,best_NDU:n.id,NDU_separation_lower:pair(sub(parse(n.NDU[0]),parse(m.NDU[1]))),strict_separation:cmp(parse(n.NDU[0]),parse(m.NDU[1]))>0};});
 return {schema:"N8.counterfactual-fixed-outcome-two-stage-count-catalog.v1",scope:"Exact mathematical reweighting of received N7-derived endpoint outcomes only. No new shared theta, model forward, candidate checkpoint, native experiment, all96 pass or learned-policy result.",events:events.length,complete_count_tables:rows.length,original_legacy32_and_cost_feasible:feasible.length,baseline_fee:pair(baseCost),baseline:rows[0],best_mean:bestMean,best_NDU:bestNDU,best_resource:bestResource,strict_NDU_over_mean_selected:cmp(parse(bestNDU.NDU[0]),parse(bestMean.NDU[1]))>0,preference_crossing_witness:crossing,equal_cost_frontiers:equalCostFrontiers,rows};
}
