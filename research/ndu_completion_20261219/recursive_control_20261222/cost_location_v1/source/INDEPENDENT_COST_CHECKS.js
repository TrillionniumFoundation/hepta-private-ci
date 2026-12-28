"use strict";
function createCostLocationChecks() {
  const work={assertions:0,guards:0,rational_results:0,gcd_steps:0,polynomial_products:0,
    max_bits:0,first_error:null},names=[];
  function guard(v,s){if(++work.guards>200000||!v)throw Error("cost_checker:"+s);}
  function check(v,s){work.assertions++;names.push(s);if(!v){work.first_error=s;throw Error("cost_check_failed:"+s);}}
  function bits(x){return (x<0n?-x:x).toString(2).length;}
  function rat(n,d=1n){
    guard(++work.rational_results<=20000,"rational_cap");guard(d!==0n,"denominator");
    guard(Math.max(bits(n),bits(d))<=1026,"intermediate_bits");
    if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;
    while(b!==0n){guard(++work.gcd_steps<=200000,"GCD_cap");[a,b]=[b,a%b];}n/=a;d/=a;
    const size=Math.max(bits(n),bits(d));work.max_bits=Math.max(work.max_bits,size);guard(size<=512,"reduced_bits");return {n,d};
  }
  function read(x){
    guard(Array.isArray(x)&&x.length===2&&x.every(v=>typeof v==="string"),"pair");
    guard(x[0].length<=155&&x[1].length<=155&&/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1]),"input");
    const r=rat(BigInt(x[0]),BigInt(x[1]));guard(r.n.toString()===x[0]&&r.d.toString()===x[1],"canonical");return r;
  }
  const pack=x=>[x.n.toString(),x.d.toString()];
  const add=(x,y)=>rat(x.n*y.d+y.n*x.d,x.d*y.d),neg=x=>rat(-x.n,x.d),sub=(x,y)=>add(x,neg(y));
  const mul=(x,y)=>rat(x.n*y.n,x.d*y.d),div=(x,y)=>rat(x.n*y.d,x.d*y.n);
  const cmp=(x,y)=>{const d=x.n*y.d-y.n*x.d;return d<0n?-1:d>0n?1:0;};
  const eq=(x,y)=>x.n===y.n&&x.d===y.d;
  const zero=rat(0n),one=rat(1n),four=rat(4n);
  function expected(actual,want,label){check(eq(read(actual),read(want)),label);}
  const F=(E,y)=>div(mul(mul(four,E),y),add(four,mul(sub(one,E),y)));
  function polynomial(){
    const constant=n=>new Map(n===0n?[]:[["0,0,0",n]]);
    const variable=j=>{const p=[0,0,0];p[j]=1;return new Map([[p.join(","),1n]]);};
    function bounded(p){
      guard(p.size<=64,"polynomial_terms");
      for(const [k,c] of p)guard(k.split(",").map(Number).reduce((a,b)=>a+b,0)<=5&&bits(c)<=512,"polynomial_degree_bits");
      return p;
    }
    function plus(a,b,sign=1n){
      const out=new Map(a);
      for(const [k,c] of b){const v=(out.get(k)||0n)+sign*c;if(v===0n)out.delete(k);else out.set(k,v);}
      return bounded(out);
    }
    function times(a,b){
      const out=new Map();
      for(const [ka,ca] of a)for(const [kb,cb] of b){
        guard(++work.polynomial_products<=10000,"polynomial_product_cap");
        const aa=ka.split(",").map(Number),bb=kb.split(",").map(Number),k=aa.map((v,j)=>v+bb[j]).join(",");
        const c=(out.get(k)||0n)+ca*cb;if(c===0n)out.delete(k);else out.set(k,c);
      }
      return bounded(out);
    }
    const E=variable(0),y=variable(1),c=variable(2),shift=plus(y,c,-1n);
    const dy=plus(constant(4n),times(plus(constant(1n),E,-1n),y));
    const ds=plus(constant(4n),times(plus(constant(1n),E,-1n),shift));
    const product=times(dy,ds);
    const lhs=plus(plus(times(times(times(constant(4n),E),shift),dy),
      times(times(times(constant(4n),E),y),ds),-1n),times(c,product));
    const rhs=times(c,plus(product,times(constant(16n),E),-1n));
    const residual=plus(lhs,rhs,-1n);check(residual.size===0,"general cleared-denominator polynomial is identically zero");
    return {variables:["E","y","c"],residual_terms:[...residual].map(([powers,coefficient])=>({powers,coefficient:String(coefficient)})),
      proof_scope:"Exact polynomial identity; original denominators are separately positive on the admitted domain."};
  }
  function witnesses(result,plan){
    const a=result.identities[0];
    expected(a.correct,plan.witness.A.correct,"A correct terminal-cost value");
    expected(a.after,plan.witness.A.naive,"A incorrect post-flow cost value");
    expected(a.difference,plan.witness.cost_position_difference,"A exact cost-position difference");
    expected(a.correction,plan.witness.cost_position_difference,"A exact secant correction");
    expected(result.B,plan.witness.B.value,"B exact value");
    const correctGap=sub(read(result.B),read(a.correct)),wrongGap=sub(read(a.after),read(result.B));
    check(eq(correctGap,read(plan.witness.correct_B_over_A))&&cmp(correctGap,zero)>0,"correct ranking selects B");
    check(eq(wrongGap,read(plan.witness.naive_A_over_B))&&cmp(wrongGap,zero)>0,"incorrect ranking selects A");
    result.identities.forEach((row,j)=>{
      check(eq(read(row.difference),read(row.correction)),"identity case "+j);
      if(j>0)check(eq(read(row.difference),zero),"linear/zero-cost boundary "+j);
    });
    return {correct_gap:pack(correctGap),incorrect_gap:pack(wrongGap),correct_choice:"B",incorrect_choice:"A"};
  }
  function inspectTree(out,raw){
    const lookup=new Map(out.trace.map(r=>[r.memo_key,r]));
    check(out.trace.length===6&&out.memo_hits.length===1,"six cost contexts and one shared-context hit: "+out.mode);
    check(lookup.size===out.trace.length,"unique (node,C) memo keys: "+out.mode);
    for(const r of out.trace){
      check(r.complete===true,"complete returned context "+r.memo_key);
      const C=read(r.cumulative_cost),n=raw.nodes[r.id],value=read(r.value);
      check(r.memo_key===JSON.stringify([r.id,...pack(C)]),"memo includes exact cumulative cost "+r.id);
      if(n.kind==="terminal"){
        const R=read(n.reward),want=out.mode==="net"?sub(R,C):R;
        check(eq(value,want),"terminal net/gross payoff "+r.memo_key);
      }else{
        check(r.edges.length===n.edges.length,"full conditional law "+r.memo_key);
        let m=zero;
        r.edges.forEach((edge,j)=>{
          const declared=n.edges[j],p=read(declared.p),c=read(declared.cost),childC=add(C,c);
          check(edge.child===declared.child&&eq(read(edge.probability),p)&&eq(read(edge.edge_cost),c),"fixed edge law "+r.id+"/"+j);
          check(eq(read(edge.child_cumulative_cost),childC),"random edge updates C before child "+r.id+"/"+j);
          const child=lookup.get(JSON.stringify([edge.child,...pack(childC)]));
          check(!!child&&eq(read(edge.returned_child),read(child.value)),"exact child context return "+r.id+"/"+j);
          const argument=out.mode==="net"?read(child.value):sub(read(child.value),childC);
          check(eq(read(edge.net_argument),argument),"subtract full child cumulative cost "+r.id+"/"+j);
          m=add(m,mul(p,argument));
        });
        check(eq(read(r.conditional_mean),m),"conditional mean before flow "+r.memo_key);
        const f=F(read(n.E),m);check(eq(read(r.flow_value),f),"independent exact Mobius "+r.memo_key);
        check(eq(value,out.mode==="net"?f:add(C,f)),"value gauge placement "+r.memo_key);
      }
    }
    return lookup;
  }
  function trees(results,plan){
    const summaries=[];
    results.forEach((pair,j)=>{
      const want=plan.tree_cases[j],net=pair.net,gross=pair.shifted;
      expected(net.value,want.net,"tree root net "+j);expected(gross.value,want.shifted,"tree root shifted "+j);
      const a=inspectTree(net,plan.tree),b=inspectTree(gross,plan.tree);
      for(const [key,row] of a){
        const shifted=b.get(key);check(!!shifted,"same accumulated-cost context");
        check(eq(read(shifted.value),add(read(row.value),read(row.cumulative_cost))),"nodewise W=U+C "+key);
      }
      const left=net.trace.find(x=>x.id==="left"),right=net.trace.find(x=>x.id==="right");
      expected(left.value,want.left_net,"independent left closed form "+j);
      expected(right.value,want.right_net,"independent right closed form "+j);
      check(net.trace.filter(x=>x.id==="bad").length===2,"same terminal id has two distinct C contexts "+j);
      summaries.push({C:want.C,net:net.value,shifted:gross.value,nodewise_translation_checks:a.size});
    });
    check(!eq(read(results[0].shifted.value),read(results[1].shifted.value)),"interior W retains dependence on already incurred C");
    return summaries;
  }
  function driver(result,plan){
    const d=plan.driver;
    expected(result.u,d.expected_u,"driver substitutes W-C");
    expected(result.z,d.expected_z,"driver substitutes Z_W-k");
    expected(result.original_driver,d.expected_original,"original nonlinear driver");
    expected(result.transformed_driver,d.expected_transformed,"correct transformed driver");
    const f=(u,z)=>add(mul(u,add(u,four)),mul(z,z)),rate=read(d.rate),w=read(d.w),C=read(d.C),zW=read(d.zW),k=read(d.k);
    const naive=sub(f(w,zW),rate),noZ=sub(f(sub(w,C),zW),rate);
    check(eq(naive,read(d.naive_without_shifts)),"naive unshifted driver negative control");
    check(eq(noZ,read(d.wrong_without_Z_shift)),"omitted diffusion shift negative control");
    check(!eq(naive,read(result.transformed_driver))&&!eq(noZ,read(result.transformed_driver)),"both incomplete transforms rejected");
    check(eq(add(neg(read(result.original_driver)),rate),neg(read(result.transformed_driver))),"semimartingale drift equality");
    check(eq(add(read(result.z),k),zW),"semimartingale diffusion equality");
    const R=rat(-1n);check(eq(add(sub(R,C),C),R),"terminal U_T+C_T=R");
    return {correct:result.transformed_driver,naive:pack(naive),without_Z_shift:pack(noZ)};
  }
  function counts(actual,plan){
    const p=plan.planned_counts;
    check(actual.flow_calls===p.flow_calls&&actual.flow_returns===p.flow_calls,"nineteen exact flow calls/returns");
    check(actual.tree_calls===p.tree_calls&&actual.tree_returns===p.tree_calls,"four fixed tree evaluations");
    check(actual.node_attempts===p.tree_node_attempts&&actual.node_returns===p.tree_node_attempts,"twenty-eight recursive calls/returns");
    check(actual.unique_state_returns===p.unique_state_returns&&actual.memo_hits===p.memo_hits,"complete memo accounting");
    check(actual.driver_calls===1&&actual.driver_returns===1,"one point driver transform");
    check(actual.first_error===null,"no hidden reference failure");return {...p};
  }
  return {polynomial,witnesses,trees,driver,counts,snapshot:()=>({...work,assertion_names:names.slice()})};
}
return {createCostLocationChecks};
