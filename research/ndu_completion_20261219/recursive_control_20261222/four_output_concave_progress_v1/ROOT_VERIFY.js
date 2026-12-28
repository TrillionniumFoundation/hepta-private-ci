"use strict";
function reviewFourOutput(h,source,actual){
 const R={schema:"hepta.root.four-output-concave-review.v1",complete:false,first_error:null,checks:0,grid_points:0,hjb_points:0,residuals:0,independent_exp_terms:0,new_H:0,new_model:0,new_Reader:0,new_policy_experiments:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},pack=x=>[x.n.toString(),x.d.toString()];
 function rat(n,d=1n){ck(d!==0n,"denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return {n:n/a,d:d/a};}
 const read=x=>rat(BigInt(x[0]),BigInt(x[1])),add=(x,y)=>rat(x.n*y.d+y.n*x.d,x.d*y.d),neg=x=>rat(-x.n,x.d),sub=(x,y)=>add(x,neg(y)),mul=(x,y)=>rat(x.n*y.n,x.d*y.d),div=(x,y)=>rat(x.n*y.d,x.d*y.n),cmp=(x,y)=>x.n*y.d-y.n*x.d;
 const eq=(x,y)=>cmp(x,y)===0n,zero=rat(0n),one=rat(1n),Q96=1n<<96n;
 const floor=x=>x.n>=0n?x.n/x.d:-((-x.n+x.d-1n)/x.d),ceil=x=>-floor(neg(x));
 const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y),record=(x,y,n)=>ck(eq(read(x),y),n);
 function members(b){const m={};for(const x of b.payloads){ck(h.utf8(x.content).length===x.bytes&&h.sha256(x.content)===x.sha256,"member pin");ck(m[x.name]===undefined,"unique member");m[x.name]=x.content;}return m;}
 try{
  const S=members(source),A=members(actual);for(const n of Object.keys(S))ck(S[n]===A[n],"frozen source unchanged");
  const x=JSON.parse(A["actual_v1/RESULT.json"]),plan=JSON.parse(A["PLAN.json"]),exec=JSON.parse(A["actual_v1/EXECUTION.json"]);
  ck(x.complete&&x.first_error===null&&exec.complete&&exec.first_error===null&&exec.entry_calls===1,"single complete original entry");
  ck(x.H_calls===0&&x.model_calls===0&&x.Reader_calls===0&&x.new_parameter_candidates===0&&x.original_profile_or_fee_changed===false,"mathematical-only scope");
  ck(same(x.plan,plan)&&exec.result_bytes===h.utf8(A["actual_v1/RESULT.json"]).length&&exec.result_sha256===h.sha256(A["actual_v1/RESULT.json"]),"plan/result identity");
  ck(x.grid.length===969,"grid cardinality");const seen=new Set(),max=[],min=[];
  for(const row of x.grid){
   const n=row.n;ck(n.length===4&&n.every(v=>Number.isSafeInteger(v)&&v>=0&&v<=16)&&n.reduce((a,b)=>a+b,0)===16,"integer composition");ck(!seen.has(n.join(",")),"unique composition");seen.add(n.join(","));
   const ss=n.reduce((a,b)=>a+b*b,0),dev=n.reduce((a,b)=>a+(b-4)**2,0);
   for(let j=0;j<4;j++){record(row.w[j],rat(BigInt(n[j]),16n),"grid weight");record(row.progress[j],rat(BigInt(32*n[j]-n[j]*n[j]),512n),"grid progress");}
   record(row.rate,rat(BigInt(512-ss),512n),"integer total rate");record(row.square,rat(BigInt(dev),256n),"squared deviation");record(row.deficit,rat(BigInt(dev),512n),"control regret");
   ck(ss-dev===64&&512-ss+dev===448,"integer square identity");
   if(ss===64)max.push(n);if(ss===256)min.push(n);R.grid_points++;
  }
  ck(max.length===1&&max[0].every(v=>v===4)&&min.length===4,"unique uniform optimum and vertices");
  const a=rat(1n,64n),four=rat(4n),bestRate=rat(7n,8n);
  for(const [i,row] of x.hjb.entries()){
   ck(same(row.E,plan.hjb.E[Math.floor(i/3)])&&same(row.y,plan.hjb.y[i%3]),"fixed HJB coordinate");
   const E=read(row.E),y=read(row.y),D=add(four,mul(sub(one,E),y)),v=div(mul(mul(four,E),y),D),D2=mul(D,D);
   const fy=div(mul(rat(16n),E),D2),fe=div(mul(mul(four,y),add(four,y)),D2),f=mul(a,mul(v,add(v,four)));
   const flowTime=mul(mul(four,a),mul(E,fe)),vt=neg(add(flowTime,mul(bestRate,fy)));
   for(const [name,val] of [["D",D],["value",v],["F_y",fy],["F_E",fe],["driver",f],["flow_time_derivative",flowTime],["V_t",vt]])record(row[name],val,"HJB "+name);
   ck(eq(f,flowTime)&&cmp(fy,zero)>0n,"HJB identity and monotonicity");ck(row.residuals.length===3,"fixed control count");
   row.residuals.forEach((r,j)=>{const control=plan.hjb.controls[j],rate=read(control.rate);ck(r.control===control.name,"fixed control");record(r.rate,rate,"rate");const residual=mul(fy,sub(rate,bestRate));record(r.residual,residual,"HJB residual");ck(j===0?eq(residual,zero):cmp(residual,zero)<0n,"equality iff uniform");R.residuals++;});R.hjb_points++;
  }
  // This independent factorial-series reconstruction does not call the producer's flow or checker.
  let sum=rat(0n),factorial=1n,power=1n,term=one;
  for(let k=0;k<=48;k++){if(k){factorial*=BigInt(k);power*=16n;R.independent_exp_terms++;}term=rat(1n,factorial*power);sum=add(sum,term);}
  const u=rat(1n,16n),next=div(mul(term,u),rat(49n)),tail=div(next,sub(one,div(u,rat(50n)))),upper=add(sum,tail);
  record(x.root.E[0],sum,"independent exp lower");record(x.root.E[1],upper,"independent exact geometric tail");ck(cmp(tail,rat(1n,1n<<192n))<0n,"Taylor tail proven width");
  const lower=sum,Ehi=upper,star=e=>div(mul(rat(-36n),e),add(rat(23n),mul(rat(9n),e))),vertex=e=>div(mul(rat(-12n),e),add(rat(5n),mul(rat(3n),e)));
  const outwardPair=(lo,hi)=>[rat(floor(mul(lo,rat(Q96))),Q96),rat(ceil(mul(hi,rat(Q96))),Q96)];
  const bs=outwardPair(star(Ehi),star(lower)),vs=outwardPair(vertex(Ehi),vertex(lower));
  for(let j=0;j<2;j++){record(x.root.best.value[j],bs[j],"uniform exact outward endpoint");record(x.root.vertex.value[j],vs[j],"vertex exact outward endpoint");}
  const gap=[sub(bs[0],vs[1]),sub(bs[1],vs[0])];for(let j=0;j<2;j++)record(x.root.regret[j],gap[j],"exact global NDU regret");
  const closed=e=>div(mul(rat(96n),e),mul(add(rat(23n),mul(rat(9n),e)),add(rat(5n),mul(rat(3n),e))));
  ck(cmp(sub(rat(115n),mul(rat(27n),mul(Ehi,Ehi))),zero)>0n,"closed-gap derivative positive");
  ck(cmp(gap[0],closed(lower))<=0n&&cmp(closed(Ehi),gap[1])<=0n&&cmp(gap[0],zero)>0n,"strict regret contains independent closed form");
  const deficit=rat(3n,8n),bounds=[div(deficit,Ehi),mul(deficit,Ehi)];for(let j=0;j<2;j++)record(x.root.comparison_bounds[j],bounds[j],"conditional comparison bound");
  ck(cmp(bounds[0],gap[0])<=0n&&cmp(gap[1],bounds[1])<=0n,"regret within proven bounds");
  ck(x.work.exact.flow_calls===2&&x.work.exact.exp_terms===48&&x.work.exact.exp_cache_entries===1&&x.work.exact.first_error===null,"original math counts");
  R.uniform_value=x.root.best.value;R.vertex_value=x.root.vertex.value;R.true_NDU_regret=x.root.regret;R.random_adapted_control_optimality="algebraic pathwise terminal dominance plus bounded scalar BSDE comparison; no inference from grid";R.complete=true;
 }catch(e){R.first_error=String(e?.message??e);}
 return R;
}
return {reviewFourOutput};
