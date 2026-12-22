function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){[a,b]=[b,a%b];}return a;}
function F(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return [n/g,d/g];}
const parse=x=>F(x[0],x[1]), add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]), sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]), mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]), div=(a,b)=>F(a[0]*b[1],a[1]*b[0]), cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0, pair=a=>a.map(String), approx=a=>Number(a[0])/Number(a[1]);
const sum=a=>a.reduce(add,F(0)), min=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y), max=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y);
function rn(a){const sign=a[0]<0n?-1n:1n,n=a[0]*sign,q=n/a[1],r=n%a[1],twice=r*2n;return sign*(q+(twice>a[1]||(twice===a[1]&&q%2n===1n)?1n:0n));}
function f32hex(h){if(h.length!==8)throw Error("word");const u=parseInt(h.match(/../g).reverse().join(""),16)>>>0,s=(u>>>31)?-1n:1n,e=(u>>>23)&255,m=BigInt(u&0x7fffff);if(e===255)throw Error("nonfinite");const n=e?s*((1n<<23n)+m):s*m,k=e?e-150:-149;return k>=0?F(n<<BigInt(k)):F(n,1n<<BigInt(-k));}
function lawRows(nodes){return nodes.map(n=>{const ps=n.policy_f32_hex.match(/.{8}/g).map(f32hex);const total=sum(ps),p=ps.map(x=>div(x,total));if(!p.every((x,i)=>cmp(x,parse(n.normalized_represented_probabilities[i]))===0))throw Error("raw policy mismatch");if(n.legal_actions.join(",")!=="0,1,2,3,4")throw Error("unsupported");const continuous=p.map(x=>div(add(F(1),mul(F(11),x)),F(16)));const quota=p.map(x=>mul(x,F(1n<<60n))),w=quota.map(x=>x[0]/x[1]),left=(1n<<60n)-w.reduce((a,b)=>a+b,0n);const order=[0,1,2,3,4].sort((a,b)=>-cmp(sub(quota[a],F(w[a])),sub(quota[b],F(w[b])))||a-b);for(let i=0;i<Number(left);i++)w[order[i]]++;return {continuous_q:continuous,fine64_q:w.map(x=>F((1n<<60n)+11n*x,1n<<64n)),legacy_hamilton16:n.integer_counts.map(x=>F(x,16))};});}
function masses(rows,law){const r=rows.map(x=>x[law]);const out=[r[0][4]];for(let n=0;n<8;n++){const reach=div(r[0][Math.floor(n/2)],F(2));out.push(mul(reach,r[n+1][4]));for(let j=0;j<4;j++){const x=div(mul(reach,r[n+1][j]),F(2));out.push(x,x);}}if(cmp(sum(out),F(1)))throw Error("whole law");return out;}

function ham(p,legal=[0,1,2,3,4]){const q=p.map(x=>mul(x,F(16-legal.length))),f=q.map(x=>Number(x[0]/x[1]));const left=16-legal.length-f.reduce((a,b)=>a+b,0);const order=legal.slice().sort((a,b)=>-cmp(sub(q[a],F(f[a])),sub(q[b],F(f[b])))||a-b);for(let i=0;i<left;i++)f[order[i]]++;return f.map((x,i)=>x+Number(legal.includes(i)));}
function cell(p0,counts){const margin=F(1,4096),opts=[];
 for(let mask=1;mask<31;mask++){const award=[0,1,2,3,4].filter(a=>mask&(1<<a)),n=award.length,fl=counts.map((k,a)=>k-1-Number(award.includes(a)));if(Math.min(...fl)<0)continue;
 const star=fl.map((v,a)=>div(add(F(v),award.includes(a)?F(3*n+5,20):F(3*n,20)),F(11)));
 if(ham(star).join()!=counts.join())throw Error("interior");const lines=[];
 for(let a=0;a<5;a++){let v=Array.from({length:5},()=>F(0));v[a]=F(11);lines.push([v,add(F(fl[a]),margin)]);v=Array.from({length:5},()=>F(0));v[a]=F(-11);lines.push([v,add(F(-fl[a]-1),margin)]);}
 for(const a of award)for(let b=0;b<5;b++)if(!award.includes(b)){const v=Array.from({length:5},()=>F(0));v[a]=F(11);v[b]=F(-11);lines.push([v,add(F(fl[a]-fl[b]),margin)]);}
 const dot=(v,p)=>sum(v.map((a,i)=>mul(a,p[i])));let lower=F(0);
 for(const[v,b]of lines){const start=dot(v,p0),end=dot(v,star);if(cmp(end,b)<0)throw Error("star guard");if(cmp(start,b)<0){const t=div(sub(b,start),sub(end,start));if(cmp(t,lower)>0)lower=t;}}
 const t=add(lower,div(sub(F(1),lower),F(16))),target=p0.map((a,i)=>add(mul(sub(F(1),t),a),mul(t,star[i]))),distance=sum(target.map((a,i)=>mul(sub(a,p0[i]),sub(a,p0[i]))));
 if(ham(target).join()!=counts.join()||lines.some(([v,b])=>cmp(dot(v,target),b)<0))throw Error("target guard");opts.push({target,lines,distance,mask,t});}
 opts.sort((a,b)=>cmp(a.distance,b.distance)||a.mask-b.mask);if(!opts.length)throw Error("empty");return opts[0];
}
function fine(p,legal){const N=1n<<60n,k=legal.length,q=p.map(x=>mul(x,F(N))),w=q.map(x=>x[0]/x[1]);const rem=N-w.reduce((a,b)=>a+b,0n),order=legal.slice().sort((a,b)=>-cmp(sub(q[a],F(w[a])),sub(q[b],F(w[b])))||a-b);for(let i=0;i<Number(rem);i++)w[order[i]]++;const ns=w.map((x,a)=>legal.includes(a)?N+BigInt(16-k)*x:0n);if(ns.reduce((a,b)=>a+b)!==(1n<<64n))throw Error("whole fine");const cont=p.map((x,a)=>legal.includes(a)?div(add(F(1),mul(F(16-k),x)),F(16)):F(0));const tv=div(sum(cont.map((x,a)=>{const d=sub(x,F(ns[a],1n<<64n));return d[0]<0n?F(-d[0],d[1]):d;})),F(2)),bound=F(BigInt((16-k)*Math.floor(k*k/4)),16n*BigInt(k)*N);if(cmp(tv,bound)>0)throw Error("TV");
 const choose=u=>{let end=0n;for(let a=0;a<5;a++){end+=ns[a];if(u<end)return a;}throw Error("prefix");};let end=0n,tests=0;for(let a=0;a<5;a++){if(ns[a]){if(choose(end)!==a||choose(end+ns[a]-1n)!==a)throw Error("prefix endpoints");tests+=2;}end+=ns[a];}return {tests,tv,bound};}
function independentFunctionalChecks(trees){
 let cellTests=0,cellInequalities=0,fineTests=0,prefixTests=0,routeTests=0;const shared=new Map(),targets=[[[3,4],[1,4]],[[3,4],[0,4]],[[0,4],[1,4]],[[2,4],[2,4]]];
 for(let c=0;c<8;c++)for(let n=0;n<9;n++){const node=trees[c].policy_nodes[n],p0=node.normalized_represented_probabilities.map(parse);
  for(let ti=0;ti<4;ti++){const e=targets[ti][n===0?0:1],k=node.integer_counts.slice();k[e[0]]--;k[e[1]]++;const v=cell(p0,k);cellTests++;cellInequalities+=v.lines.length;
   const key=ti+"/"+node.remaining_refines+"/"+node.state_f32_hex,text=JSON.stringify({p:v.target.map(pair),m:v.mask});if(shared.has(key)&&shared.get(key)!==text)throw Error("feature alias mismatch");shared.set(key,text);}
  for(let mask=1;mask<32;mask++){const legal=[0,1,2,3,4].filter(a=>mask&(1<<a)),total=sum(legal.map(a=>p0[a])),p=p0.map((x,a)=>legal.includes(a)?div(x,total):F(0));const v=fine(p,legal);fineTests++;prefixTests+=v.tests;}
 }
 const action=(k,u)=>{let s=0;for(let a=0;a<5;a++){s+=k[a];if(u<s)return a;}throw Error("missing");};
 for(let t=-1;t<4;t++)for(let c=0;c<8;c++){
 const k=trees[c].policy_nodes.map((n,i)=>{const a=n.integer_counts.slice();if(t>=0){const e=targets[t][i===0?0:1];a[e[0]]--;a[e[1]]++;}return a;}),mass=Array(73).fill(0);
 for(let u=0;u<16;u++)for(let sigma=0;sigma<2;sigma++)for(let v=0;v<16;v++)for(let tau=0;tau<2;tau++){const a=action(k[0],u);let leaf=0;if(a!==4){const branch=2*a+sigma,b=action(k[branch+1],v);leaf=1+9*branch;if(b!==4)leaf+=1+2*b+tau;}mass[leaf]++;routeTests++;}
 const expected=[64*k[0][4]];for(let n=0;n<8;n++){expected.push(2*k[0][Math.floor(n/2)]*k[n+1][4]);for(let b=0;b<4;b++)expected.push(k[0][Math.floor(n/2)]*k[n+1][b],k[0][Math.floor(n/2)]*k[n+1][b]);}
 if(expected.join()!=mass.join()||mass.reduce((a,b)=>a+b)!==1024)throw Error("canonical path multiplicity");if(t===-1&&mass.join()!=trees[c].leaves.map(x=>x.count).join())throw Error("actual legacy mass mismatch");
 }
 return {schema:"N8.independent-pure-math-functional-checks.v1",scope:"Exact JS mirror of finite Hamilton-cell/fine64-prefix/selected-path algebra on received source records and explicitly counterfactual count transfers. No Python compile, SLSQP, model, H or actual policy candidate execution.",guarded_probability_cells:cellTests,exact_cell_inequalities:cellInequalities,whole_fine64_legal_menu_cases:fineTests,exact_prefix_boundary_checks:prefixTests,canonical_discrete_routes_enumerated:routeTests,all_passed:true,shared_theta_feasibility_claimed:false,native_inference_equivalence_claimed:false};
}

