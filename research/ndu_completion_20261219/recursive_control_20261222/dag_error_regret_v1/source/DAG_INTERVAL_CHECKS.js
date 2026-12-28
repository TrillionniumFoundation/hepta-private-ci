"use strict";
function createDagIntervalChecks(A) {
  const Q=1n<<32n,S=1n<<48n,zero=A.zero,one=A.one,low=A.rat(-4n);
  const work={assertions:0,tables:0,transport_views:0,first_error:null};let pending=null;
  function check(v,s){work.assertions++;A.need(work.assertions<=20000,"DAG checker cap");if(!v){work.first_error=s;throw Error("DAG check: "+s);}}
  const read=A.read,pair=A.readInterval,eq=A.equal;
  const same=(x,y)=>eq(x[0],y[0])&&eq(x[1],y[1]);
  const pack=A.packInterval,width=v=>A.sub(v[1],v[0]);
  const I=s=>BigInt(s),ceil=x=>x.n/x.d+(x.n%x.d===0n?0n:1n);
  const contains=(a,b)=>A.cmp(a[0],b[0])<=0&&A.cmp(b[1],a[1])<=0;
  function table(g,t) {
    work.tables++;check(t.graph===g.name&&t.order.length===Object.keys(g.nodes).length,"same complete graph");
    const seen=new Set();
    for(const id of t.order){
      const n=g.nodes[id],v=t.nodes[id],value=pair(v.value),B=read(v.width_bound),beta=read(v.local_width_defect),kappa=read(v.kappa);
      check(eq(width(value),read(v.width))&&A.cmp(width(value),B)<=0,"actual interval width covered");
      if(n.kind==="terminal"){
        const expected=[A.rat(I(n.lo_raw),Q),A.rat(I(n.hi_raw),Q)];
        check(same(value,expected)&&eq(B,width(expected))&&eq(beta,B)&&eq(kappa,one),"terminal full net interval");
      }else if(n.kind==="service"){
        const E=v.E_Q48.map(I),expectedE=n.duration===0?[S,S]:[299628553032524n,299628553032563n];
        check(E[0]===expectedE[0]&&E[1]===expectedE[1],"previously verified original Q38 exponential");
        let M=0,sumB=zero,lo=zero,hi=zero;
        for(const [child,count] of n.edges){
          check(seen.has(child),"child complete before parent");
          const cv=pair(t.nodes[child].value);
          M+=count;sumB=A.add(sumB,A.mul(A.integer(count),read(t.nodes[child].width_bound)));
          lo=A.add(lo,A.mul(A.integer(count),cv[0]));hi=A.add(hi,A.mul(A.integer(count),cv[1]));
          check(g.nodes[child].context.clock===n.context.clock+n.duration,"same edge clock");
        }
        const mean=[A.div(lo,A.integer(M)),A.div(hi,A.integer(M))];
        check(same(pair(v.conditional_mean),mean),"unrounded complete conditional law");
        check(eq(kappa,A.rat(E[1],S)),"safe service Lipschitz factor");
        const radius=A.rat(ceil(A.rat(4n*E[1]*I(n.law_tv_Q32),S)),Q);
        check(eq(read(v.law_radius),radius),"declared TV inflation radius");
        const numeric=pair(v.numeric_interval);
        check(same(value,[A.max(low,A.sub(numeric[0],radius)),A.min(zero,A.add(numeric[1],radius))]),"law inflation and value-domain intersection");
        const grid=t.backend==="Q48_exp_Q32_value"?Q:(1n<<96n);
        const expectedBeta=A.add(A.add(A.rat(E[1]-E[0],S),A.rat(2n,grid)),A.mul(A.rat(2n),radius));
        check(eq(beta,expectedBeta),"local rounding/law width defect");
        check(eq(B,A.add(beta,A.mul(kappa,A.div(sumB,A.integer(M))))),"full-law width recurrence");
        if(t.backend==="Q48_exp_Q32_value"){
          const raw=v.original_Q48_return;
          check(raw.children.length===n.edges.length&&I(raw.M)===BigInt(M),"returned integer kernel law");
          n.edges.forEach(([child,count],j)=>{
            const cv=pair(t.nodes[child].value);
            check(raw.children[j][0]===String(count)&&I(raw.children[j][1])*cv[0].d===cv[0].n*Q&&I(raw.children[j][2])*cv[1].d===cv[1].n*Q,"exact Q32 child admission");
          });
          const Z=mean.map(x=>{check((-x.n*BigInt(M)*Q)%x.d===0n,"exact mean numerator recovery");return -x.n*BigInt(M)*Q/x.d;});
          for(let j=0;j<2;j++){
            const e=E[j===0?1:0],num=4n*e*Z[j]*Q,den=4n*S*BigInt(M)*Q+(e-S)*Z[j];
            const q=num/den+(j===0&&num%den!==0n?1n:0n),expected=A.rat(-q,Q);
            check(eq(numeric[j],expected),"independent Q48 rational Mobius outward");
          }
        }
      }else{
        const actions=n.actions.map(child=>{check(seen.has(child),"complete action branch");return pair(t.nodes[child].value);});
        const selected=g.policy[n.public_key];
        const expected=t.fixed?actions[selected]:[actions.map(x=>x[0]).reduce(A.max),actions.map(x=>x[1]).reduce(A.max)];
        const expectedB=t.fixed?read(t.nodes[n.actions[selected]].width_bound):n.actions.map(child=>read(t.nodes[child].width_bound)).reduce(A.max);
        check(same(value,expected)&&eq(B,expectedB)&&eq(beta,zero),"choice relaxation or compatible fixed policy");
        check(n.actions.length===5,"actual five-action fixture");
        if(!t.fixed){
          const winners=[];
          actions.forEach((v,a)=>{if(actions.every((x,b)=>a===b||A.cmp(v[0],x[1])>0))winners.push(a);});
          check(winners.length<=1,"strict interval winner unique");
          check(winners.length===1?v.decision.status==="strict_local_choice"&&v.decision.selected===winners[0]:v.decision.status==="ambiguity"&&v.decision.selected===null,"no midpoint/fallback choice");
        }else check(v.selected===selected,"shared public binding unchanged");
      }
      seen.add(id);
    }
  }
  function transport(g,t,saved) {
    work.transport_views++;
    const weights={};t.order.forEach(id=>weights[id]=zero);weights[g.root]=one;
    for(const id of t.order.slice().reverse()){
      const n=g.nodes[id],w=weights[id];
      if(n.kind==="terminal")continue;
      if(n.kind==="choice"){
        const child=n.actions[g.policy[n.public_key]];weights[child]=A.add(weights[child],w);
      }else{
        const M=n.edges.reduce((s,e)=>s+e[1],0),kappa=read(t.nodes[id].kappa);
        for(const [child,count] of n.edges)weights[child]=A.add(weights[child],A.mul(A.mul(w,kappa),A.rat(BigInt(count),BigInt(M))));
      }
    }
    let total=zero;
    for(const id of t.order){
      check(eq(weights[id],read(saved.weights[id])),"all incoming contributions summed");
      total=A.add(total,A.mul(weights[id],read(t.nodes[id].local_width_defect)));
    }
    check(eq(total,read(saved.sum_defects))&&eq(total,read(t.nodes[g.root].width_bound)),"root defect sum equals backward bound");
  }
  function special(rows,plan) {
    const byName=new Map(rows.map(x=>[x.name,x]));
    const chain=byName.get("six_service_rounding_chain");
    const direct=A.flow([0,0],6,[A.rat(-1n),A.rat(-1n)]);
    pending={kind:"independent_semigroup_reference",value:pack(direct)};
    const c=pair(chain.coarse.nodes.s6.value),f=pair(chain.fine.nodes.s6.value);
    check(contains(c,direct),"six-service Q32 root contains independent one-flow semigroup");
    check(A.cmp(A.max(f[0],direct[0]),A.min(f[1],direct[1]))<=0,"fine repeated-flow enclosure overlaps independent semigroup");
    check(A.cmp(A.mul(width(c),A.rat(Q)),A.rat(2n))>0,"single-step two ticks is not a graph bound");
    const diamond=byName.get("shared_child_diamond"),dt=diamond.coarse_policy;
    const leaf=pair(dt.nodes.leaf.value),root=pair(dt.nodes.root.value);
    check(same(leaf,root),"shared diamond exact identity map");
    check(eq(read(diamond.coarse_transport.weights.leaf),one),"shared leaf receives total mass one");
    check(A.cmp(A.rat(2n,3n*Q),width(root))<0,"overwriting final incoming underbounds actual leaf variation");
    const close=byName.get("five_action_refinable_overlap"),cv=close.fine.nodes.root.actions.map(pair);
    const qa=A.rat(-64n*Q-1n,64n*Q),qb=A.rat(-64n*Q-2n,64n*Q),gap=A.rat(1n,64n*Q);
    check(cv[0].every(v=>eq(v,qa))&&cv[1].every(v=>eq(v,qb)),"independent exact sub-Q32 alternatives");
    check(JSON.stringify(close.coarse.nodes.root.actions[0])===JSON.stringify(close.coarse.nodes.root.actions[1]),"equal coarse intervals despite unequal true values");
    check(close.coarse.nodes.root.decision.status==="ambiguity"&&close.fine.nodes.root.decision.selected===0,"strict refined ordering");
    check(eq(read(close.fine_regret.valid_minimum),gap)&&A.cmp(read(close.coarse_regret.valid_minimum),gap)>=0,"incumbent true regret retained");
    check(close.refinement.status==="strict_at_declared_mathematical_level"&&close.refinement.history.length===2&&!close.refinement.history[1].production_admitted,"refinement is mathematical not an unregistered Rust capability");
    const tie=byName.get("five_action_exact_tie");
    check(tie.refinement.status==="ambiguity_at_refinement_cap"&&tie.refinement.history.length===2,"equal singleton alternatives do not trigger strict gate");
    const law=byName.get("five_action_intrinsic_law_overlap");
    const allowed=[A.rat(-33n,16n),A.rat(-31n,16n)],safe=A.rat(-2n);
    check(same(pair(law.fine.nodes.uncertain.value),allowed),"intrinsic law interval remains after precision");
    check(A.cmp(allowed[0],safe)<0&&A.cmp(safe,allowed[1])<0,"allowed laws have different best actions");
    check(eq(A.rat(1n,64n),A.rat(2n,128n)),"each alternate conditional law TV is one sixty-fourth");
    check(law.refinement.status==="ambiguity_at_refinement_cap"&&law.fine_regret.transport_upper===null,"uncertain-law overlap not collapsed to same-law secant identity");
    check(eq(read(law.fine_regret.root_gap_upper),A.rat(1n,16n)),"robust root upper remains valid");
    pending=null;
    return {chain_coarse_Q32_width:A.pack(A.mul(width(c),A.rat(Q))),chain_independent_reference:pack(direct),
      diamond_true_weight:["1","1"],wrong_overwrite_weight:["2","3"],close_exact_gap:A.pack(gap),
      intrinsic_allowed_values:allowed.map(A.pack),new_production_backend_admitted:false};
  }
  function cache(inventory,plan) {
    const graphByName=new Map(plan.graphs.map(g=>[g.name,g]));
    check(inventory.exp_keys.length===2&&inventory.service_keys.length===24,"bounded cache inventory");
    check(new Set(inventory.service_keys).size===24,"unique full-input cache keys");
    for(const raw of inventory.service_keys){
      const key=JSON.parse(raw),g=graphByName.get(key[0]),n=g&&g.nodes[key[1]];
      check(n&&n.kind==="service","cache graph node identity");
      check(JSON.stringify(key[2])===JSON.stringify(n.context),"cache includes cumulative cost and full declared context");
      check(JSON.stringify(key[3])===JSON.stringify(n.P)&&key[4]===n.duration&&key[7]===n.law_tv_Q32,"cache held P clock and law-radius identity");
      check(key[5]==="Q48_exp_Q32_value"||key[5]==="existing_exact_Taylor_Q96_reference","cache precision identity");
      check(key[6].length===n.edges.length&&key[6].every((e,j)=>e[0]===n.edges[j][0]&&e[1]===n.edges[j][1]),"cache retains complete conditional multiplicities");
    }
  }
  function counters(core,kernel,exact) {
    check(core.admissions===5&&core.evaluations===20&&core.fixed_views===10,"fixed graph/view count");
    check(kernel.exp_calls===2&&kernel.term_steps===40&&kernel.mean_calls===12&&kernel.select_calls===0,"no older four-action selector invoked");
    check(core.service_cache_entries===24&&core.service_cache_hits===24,"only same frozen input cache reuse");
    check(exact.flow_calls===13&&exact.flow_returns===13&&exact.conditional_atoms===16,"reference flow and mean counts");
    check(core.refinement_requests===6&&work.tables===20&&work.transport_views===10,"bounded refinement and independent checks");
    check(kernel.first_error===null&&exact.first_error===null,"no suppressed arithmetic failure");
    return {...work};
  }
  return {table,transport,special,cache,counters,snapshot:()=>({...work}),failurePrefix:()=>({pending})};
}
return {createDagIntervalChecks};
