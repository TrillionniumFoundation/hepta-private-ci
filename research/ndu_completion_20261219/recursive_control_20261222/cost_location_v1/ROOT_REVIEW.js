"use strict";
// Independent algebra and retained-trace review; no reference evaluator is called.
return function reviewCostLocation(result,plan) {
  let assertions=0,rationalOperations=0,formulaChecks=0,polynomialProducts=0;
  function check(v,s){assertions++;if(!v)throw Error("root cost: "+s);}
  function R(n,d=1n){rationalOperations++;check(d!==0n,"nonzero denominator");if(d<0n){n=-n;d=-d;}
    let a=n<0n?-n:n,b=d;while(b){const x=a%b;a=b;b=x;}return [n/a,d/a];}
  const read=x=>R(BigInt(x[0]),BigInt(x[1])),pack=x=>x.map(String);
  const add=(x,y)=>R(x[0]*y[1]+y[0]*x[1],x[1]*y[1]),neg=x=>[-x[0],x[1]],sub=(x,y)=>add(x,neg(y));
  const mul=(x,y)=>R(x[0]*y[0],x[1]*y[1]),div=(x,y)=>R(x[0]*y[1],x[1]*y[0]);
  const eq=(x,y)=>x[0]*y[1]===y[0]*x[1],gt=(x,y)=>x[0]*y[1]>y[0]*x[1];
  const z=R(0n),one=R(1n),four=R(4n);
  function F(E,y){formulaChecks++;const D=add(four,mul(sub(one,E),y));check(gt(D,z),"positive original denominator");return div(mul(mul(four,E),y),D);}
  const wanted=(x,n,d=1n)=>check(eq(read(x),R(n,d)),"independent literal value");
  check(result.complete&&result.first_error===null&&result.stage==="completed","original completion");
  check(JSON.stringify(result.plan)===JSON.stringify(plan),"original frozen plan");
  check(result.H_calls===0&&result.model_calls===0&&result.Reader_calls===0&&result.new_parameter_candidates===0&&!result.original_owner_profile_changed,"original unchanged owner scope");
  const E=R(9n,8n),A=F(E,R(-2n)),naive=sub(F(E,R(-1n)),one),B=F(E,R(-224n,113n));
  wanted(result.identities[0].correct,-36n,17n);wanted(result.identities[0].after,-23n,11n);wanted(result.B,-21n,10n);
  check(eq(A,read(result.identities[0].correct))&&eq(naive,read(result.identities[0].after))&&eq(B,read(result.B)),"independent exact three witness evaluations");
  check(eq(sub(B,A),R(3n,170n))&&eq(sub(naive,B),R(1n,110n)),"opposite exact action ranks");
  check(eq(sub(A,naive),R(-5n,187n)),"exact cost position difference");
  // Denominator-cleared numerator: 4E[(y-c)D_y-yD_(y-c)]+16Ec.
  const constant=n=>new Map(n===0n?[]:[["0,0,0",n]]);
  const variable=i=>{const p=[0,0,0];p[i]=1;return new Map([[p.join(","),1n]]);};
  function plus(a,b,sign=1n){const out=new Map(a);for(const[k,v]of b){const n=(out.get(k)||0n)+sign*v;if(n===0n)out.delete(k);else out.set(k,n);}return out;}
  function times(a,b){const out=new Map();for(const[ka,va]of a)for(const[kb,vb]of b){polynomialProducts++;
    const pa=ka.split(",").map(Number),pb=kb.split(",").map(Number),k=pa.map((x,i)=>x+pb[i]).join(",");
    const n=(out.get(k)||0n)+va*vb;if(n===0n)out.delete(k);else out.set(k,n);}return out;}
  const ep=variable(0),yp=variable(1),cp=variable(2),shift=plus(yp,cp,-1n),common=plus(constant(1n),ep,-1n);
  const Dy=plus(constant(4n),times(common,yp)),Ds=plus(constant(4n),times(common,shift));
  const polynomial=plus(times(times(constant(4n),ep),plus(times(shift,Dy),times(yp,Ds),-1n)),times(times(constant(16n),ep),cp));
  check(polynomial.size===0,"zero polynomial cost-position identity");
  let contexts=0,edges=0,nodeTranslations=0;
  function inspect(out){
    const map=new Map(out.trace.map(r=>[r.memo_key,r]));check(map.size===6&&out.memo_hits.length===1,"six contexts one memo return");
    for(const r of out.trace){
      contexts++;check(r.complete,"retained complete context");const C=read(r.cumulative_cost),n=plan.tree.nodes[r.id];
      check(r.memo_key===JSON.stringify([r.id,...pack(C)]),"cumulative cost memo identity");
      if(n.kind==="terminal"){
        check(eq(read(r.value),out.mode==="net"?sub(read(n.reward),C):read(n.reward)),"same original terminal net/gross value");
      }else{
        check(r.edges.length===n.edges.length,"complete conditional edge law");let mean=z,mass=z;
        r.edges.forEach((e,i)=>{
          edges++;const d=n.edges[i],p=read(d.p),c=read(d.cost),childC=add(C,c);
          check(e.child===d.child&&eq(read(e.probability),p)&&eq(read(e.edge_cost),c),"same declared edge");
          check(eq(read(e.child_cumulative_cost),childC),"accumulated edge cost before child");
          const child=map.get(JSON.stringify([e.child,...pack(childC)]));check(!!child&&eq(read(child.value),read(e.returned_child)),"same child-cost context return");
          const net=out.mode==="net"?read(child.value):sub(read(child.value),childC);
          check(eq(read(e.net_argument),net),"full cost shift before mean");mass=add(mass,p);mean=add(mean,mul(p,net));
        });
        check(eq(mass,one)&&eq(read(r.conditional_mean),mean),"complete law mean");
        const flowed=F(read(n.E),mean);check(eq(flowed,read(r.flow_value)),"same exact scalar Mobius value");
        check(eq(read(r.value),out.mode==="net"?flowed:add(C,flowed)),"correct parent value shift");
      }
    }
    for(const key of out.memo_hits)check(map.has(key),"memo uses known exact context");
    return map;
  }
  for(const entry of result.trees){
    const net=inspect(entry.net),shifted=inspect(entry.shifted);
    for(const[key,v]of net){const w=shifted.get(key);check(!!w&&eq(read(w.value),add(read(v.value),read(v.cumulative_cost))),"nodewise W=U+C");nodeTranslations++;}
  }
  wanted(result.trees[0].net.value,-1337940n,750661n);wanted(result.trees[0].shifted.value,-1337940n,750661n);
  wanted(result.trees[1].net.value,-177612n,86851n);wanted(result.trees[1].shifted.value,-623597n,347404n);
  check(!eq(read(result.trees[0].shifted.value),read(result.trees[1].shifted.value)),"gross interior state retains past cost");
  wanted(result.driver.u,-3n,2n);wanted(result.driver.z,1n,2n);wanted(result.driver.original_driver,-7n,2n);wanted(result.driver.transformed_driver,-29n,8n);
  const f=(u,s)=>add(mul(u,add(u,four)),mul(s,s)),w=R(-1n),C=R(1n,2n),zw=R(3n,4n),k=R(1n,4n),rate=R(1n,8n);
  check(eq(sub(f(sub(w,C),sub(zw,k)),rate),read(result.driver.transformed_driver)),"correct BSDE value and diffusion shift");
  check(eq(sub(f(w,zw),rate),R(-41n,16n))&&eq(sub(f(sub(w,C),zw),rate),R(-53n,16n)),"independent omitted-shift counterexamples");
  check(eq(add(neg(read(result.driver.original_driver)),rate),neg(read(result.driver.transformed_driver)))&&eq(add(read(result.driver.z),k),zw),"drift/diffusion equality");
  const actual=result.work.reference;
  for(const[name,want]of Object.entries({flow_calls:19,flow_returns:19,tree_calls:4,tree_returns:4,node_attempts:28,node_returns:28,unique_state_returns:24,memo_hits:4,driver_calls:1,driver_returns:1}))check(actual[name]===want,"actual fixed count "+name);
  check(actual.first_error===null&&result.work.independent_checker.first_error===null&&result.work.independent_checker.assertions===276,"original check completion");
  return {schema:"hepta.root.cost-location-review.v1",accepted:true,assertions,rational_operations:rationalOperations,
    scalar_formula_checks:formulaChecks,polynomial_products:polynomialProducts,zero_polynomial_identity:true,
    retained_contexts:contexts,retained_edges:edges,nodewise_translation_checks:nodeTranslations,
    correct_action:"B",correct_gap:["3","170"],naive_action:"A",naive_gap:["1","110"],
    root_reference_evaluator_calls:0,root_H_calls:0,root_model_calls:0,root_new_parameter_candidates:0,
    scope:"exact cost-location transform and fixed counterexamples; original owner terminal-cost profile unchanged"};
};
