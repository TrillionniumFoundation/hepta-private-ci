"use strict";
// Independent checker: own factorial-64 exponential, own Mobius/mean/grid code.
// It never calls the producer evaluator, its select/coupling helpers, or A.flow.
function createLatentAbstractionChecker(A) {
  const w={checks:0,reference_flows:0,reference_exp_terms:0,reference_grid_rounds:0,
    first_error:null,completed:[],flow_references:[]};
  const R=(n,d=1n)=>A.rat(n,d),P=A.pack,read=A.read;
  const point=x=>[x,x],packI=v=>v.map(P);
  function need(v,label) {
    if(w.checks>=5000)throw Error("semantic check cap");
    w.checks++;
    if(!v){if(w.first_error===null)w.first_error=label;throw Error(label);}
  }
  function eq(a,b,label){need(A.equal(a,b),label);}
  function samePair(v,x,label){eq(read(v),x,label);}
  function sameI(v,x,label){need(Array.isArray(v)&&v.length===2,label+" shape");v.forEach((y,i)=>samePair(y,x[i],label+" "+i));}
  const exponentials=new Map();
  function exp64(u) {
    const key=P(u).join("/");
    if(exponentials.has(key))return exponentials.get(key);
    need(A.cmp(u,A.zero)>=0&&A.cmp(u,R(3n,32n))<=0,"reference exponent domain");
    let power=A.one,factorial=A.one,total=A.one;
    for(let k=1;k<=64;k++) {
      power=A.mul(power,u);factorial=A.mul(factorial,A.integer(k));
      total=A.add(total,A.div(power,factorial));w.reference_exp_terms++;
    }
    const next=A.div(A.mul(power,u),A.mul(factorial,R(65n)));
    const upper=A.add(total,A.div(next,A.sub(A.one,A.div(u,R(66n)))));
    const result=[total,upper];exponentials.set(key,result);return result;
  }
  function mobius(e,y) {
    const den=A.sub(R(4n),A.mul(A.sub(e,A.one),y));
    need(A.cmp(den,A.zero)>0,"reference Mobius positive denominator");
    return A.div(A.mul(A.mul(R(4n),e),y),den);
  }
  function grid(x,upper) {
    w.reference_grid_rounds++;
    const scale=1n<<96n,n=x.n*scale,d=x.d;
    need((n<0n?-n:n).toString(2).length<=16386,"reference grid intermediate cap");
    let q=n/d;
    if(n<0n&&n%d!==0n)q--;
    if(upper&&n%d!==0n)q++;
    return A.rat(q,scale);
  }
  function mean(left,right) {
    return [0,1].map(i=>A.div(A.add(left[i],A.mul(R(2n),right[i])),R(3n)));
  }
  function strict(values) {
    const wins=[];
    for(let i=0;i<values.length;i++)
      if(values.every((v,j)=>i===j||A.cmp(values[i][0],v[1])>0))wins.push(i);
    need(wins.length<=1,"reference unique strict choice");
    return wins.length?wins[0]:null;
  }
  function interval(v) {
    need(Array.isArray(v)&&v.length===2,"saved interval shape");
    const x=v.map(read);
    need(A.cmp(R(-4n),x[0])<=0&&A.cmp(x[0],x[1])<=0&&A.cmp(x[1],A.zero)<=0,"saved value box");
    return x;
  }
  function check(plan,result) {
    try {
      need(result.complete===true&&result.first_error===null,"producer complete");
      need(result.schema==="hepta.continuous-latent-riccati-abstraction-core.v1","producer schema");
      need(result.flows.length===15&&result.flow_attempts===15&&result.flow_returns===15,"producer flow work");
      need(result.pending===null,"no unreturned flow");
      need(result.arithmetic.flow_calls===15&&result.arithmetic.flow_returns===15&&result.arithmetic.exp_terms===144,"producer original kernel accounting");
      need(result.cases.map(c=>c.id).join("|")===plan.cases.join("|"),"case identity/order");
      const flows=new Map(result.flows.map(f=>[f.tag,f]));
      need(flows.size===15,"unique flow identities");
      const values=new Map(),p=plan.inputs.production_profile;
      need(JSON.stringify(p.P_zero)==="[0,0]"&&JSON.stringify(p.P_low_a)==="[4294967296,4294967296]"&&JSON.stringify(p.P_high_a)==="[-4294967296,-4294967296]","registered held P");
      function verifyFlow(tag,Pheld,input) {
        const f=flows.get(tag);need(!!f,tag+" exists");
        need(JSON.stringify(f.p)===JSON.stringify(Pheld)&&f.duration===1,tag+" held state");
        sameI(f.mean,input,tag+" complete conditional mean");
        const Q=1n<<32n,U=(4n*Q-BigInt(Pheld[0])-BigInt(Pheld[1]));
        const E=exp64(A.rat(U,1n<<38n));
        const ref=[grid(mobius(E[1],input[0]),false),grid(mobius(E[0],input[1]),true)];
        const actual=interval(f.value);
        need(A.cmp(actual[0],ref[0])<=0&&A.cmp(ref[1],actual[1])<=0,tag+" contains independent enclosure");
        w.reference_flows++;w.flow_references.push({tag,value:packI(ref)});
        values.set(tag,actual);return actual;
      }
      const eps=read(plan.inputs.epsilon),zero=A.zero,four=R(4n);
      const reset=result.cases[0],resetTrue=verifyFlow("reset.true",p.P_zero,point(zero));
      const resetAbstract=verifyFlow("reset.abstract",p.P_zero,point(R(-4n)));
      const safe=verifyFlow("reset.safe",p.P_zero,point(R(-2n)));
      need(JSON.stringify(reset.value_action_order)==='["reset_sensitive_service","safe_service"]',"reset local action order");
      samePair(reset.bare_L1_W1_bound,A.div(eps,R(2n)),"unjustified L1 mean bound");
      samePair(reset.TV,A.one,"continuous versus atomic TV");
      samePair(reset.W1,A.div(eps,R(2n)),"uniform-to-boundary W1 integral");
      samePair(reset.boundary_cross_probability,A.one,"reset crossing probability");
      samePair(reset.jump_budget,four,"actual reset jump");
      samePair(reset.utility_gap,four,"reset value discontinuity");
      sameI(reset.values.true,resetTrue,"reset true binding");
      sameI(reset.values.abstract,resetAbstract,"reset abstract binding");
      sameI(reset.values.safe,safe,"reset safe binding");
      need(reset.true_selected===strict([resetTrue,safe])&&reset.true_selected===0,"true reset choice");
      need(reset.abstract_selected===strict([resetAbstract,safe])&&reset.abstract_selected===1,"abstract reset choice reversed");
      need(A.cmp(four,read(reset.bare_L1_W1_bound))>0,"small W1 alone is not a valid global Lipschitz bound");
      w.completed.push("continuous_reset");
      const path=result.cases[1];
      need(JSON.stringify(path.times)===JSON.stringify(plan.inputs.first_passage.times),"common path time knots");
      need(JSON.stringify(path.value_action_order)===JSON.stringify(reset.value_action_order),"path local action order");
      const pathTrue=verifyFlow("path.true",p.P_zero,point(R(-4n)));
      const pathAbstract=verifyFlow("path.abstract",p.P_zero,point(zero));
      need(path.true_hit===true&&path.abstract_hit===false,"first passage classification");
      samePair(path.true_minimum,A.neg(eps),"true path minimum");
      samePair(path.abstract_minimum,eps,"abstract path minimum");
      samePair(path.endpoint_distance,zero,"identical completion position");
      samePair(path.path_sup_distance,A.mul(R(2n),eps),"whole path coupling distance");
      const expectedTrue=[eps,A.neg(eps),eps],expectedAbstract=[eps,eps,eps];
      path.true_path.forEach((x,i)=>samePair(x,expectedTrue[i],"true path coordinate"));
      path.abstract_path.forEach((x,i)=>samePair(x,expectedAbstract[i],"abstract path coordinate"));
      sameI(path.true_value,pathTrue,"path true backup");sameI(path.abstract_value,pathAbstract,"path abstract backup");
      need(path.true_selected===strict([pathTrue,safe])&&path.true_selected===1,"true path choice");
      need(path.abstract_selected===strict([pathAbstract,safe])&&path.abstract_selected===0,"path choice reversed");
      w.completed.push("first_passage");
      const alias=result.cases[2],minusOne=R(-1n),pSafe=point(R(-17n,16n));
      need(JSON.stringify(alias.value_action_order)==='["delay","emit"]',"state local action order");
      const low=verifyFlow("state.P_low",p.P_low_a,point(minusOne));
      const high=verifyFlow("state.P_high",p.P_high_a,point(minusOne));
      const C0=verifyFlow("state.C0",p.P_zero,point(minusOne));
      const C1=verifyFlow("state.C1",p.P_zero,point(R(-2n)));
      sameI(alias.P_values.low,low,"P low result binding");
      sameI(alias.P_values.high,high,"P high result binding");
      sameI(alias.P_values.comparator,pSafe,"P comparator binding");
      need(alias.P_low_selected===strict([low,pSafe])&&alias.P_low_selected===0,"retained low P choice");
      need(alias.P_high_selected===strict([high,pSafe])&&alias.P_high_selected===1,"lost P reversal");
      const E0=exp64(R(1n,16n)),EL=exp64(R(1n,32n)),ER=exp64(R(3n,32n));
      need(A.cmp(EL[1],R(51n,47n))<0&&A.cmp(ER[0],R(51n,47n))>0,"independent P thresholds");
      need(A.cmp(R(37n,35n),R(17n,16n))<0&&A.cmp(R(17n,16n),E0[0])<0,"C lower threshold chain");
      need(A.cmp(E0[1],R(16n,15n))<0&&A.cmp(R(16n,15n),R(57n,53n))<0,"C upper threshold chain");
      const immediate0=point(R(-19n,18n)),immediate1=point(R(-37n,18n));
      sameI(alias.C_values.immediate_C0,immediate0,"complete C0 fee");
      sameI(alias.C_values.immediate_C1,immediate1,"complete C1 fee");
      sameI(alias.C_values.C0,C0,"C0 delayed binding");sameI(alias.C_values.C1,C1,"C1 delayed binding");
      need(alias.C0_selected===strict([C0,immediate0])&&alias.C0_selected===0,"C0 delay chosen");
      need(alias.C1_selected===strict([C1,immediate1])&&alias.C1_selected===1,"lost C reversal");
      need(alias.latent_only_key==='["0"]',"identical encoded latent");
      samePair(alias.latent_distance,zero,"latent distance zero");
      need(new Set(Object.values(alias.full_state_keys)).size===5,"full control states distinct");
      for(const [name,key] of Object.entries(alias.full_state_keys))
        need(JSON.stringify(JSON.parse(key))===JSON.stringify(alias.states[name]),"key carries all declared public state");
      need(alias.clock_comparison_status==="incompatible_actions","clock/menu mismatch is not a numerical tolerance");
      need(alias.states.C0.legal.includes("delay")&&!alias.states.expired.legal.includes("delay"),"deadline legal action difference");
      w.completed.push("state_alias");
      const positive=result.cases[3],a=R(1n,4n),b=R(3n,4n);
      need(JSON.stringify(positive.value_action_order)==='["coupled_composite_service","safe_1","safe_2","safe_3","safe_4"]',"five local action identities");
      need(JSON.stringify(positive.graph.edges)==='[["root","left",1,3],["root","right",2,3],["left","shared_terminal",1,1],["right","shared_terminal",1,1]]',"shared DAG complete conditional law");
      const m2=A.div(A.add(A.add(A.mul(a,a),A.mul(a,b)),A.mul(b,b)),R(3n));
      const gridM2=A.div(A.add(R(9n,64n),R(25n,64n)),R(2n));
      const mt=A.neg(A.add(A.one,m2)),ma=A.neg(A.add(A.one,gridM2)),error=A.sub(ma,mt);
      samePair(positive.exact_integrals.second_moment,m2,"independent uniform second moment");
      samePair(positive.exact_integrals.abstract_second_moment,gridM2,"independent grid second moment");
      samePair(positive.exact_integrals.mean_true,R(-61n,48n),"true conditional payoff");
      samePair(positive.exact_integrals.mean_abstract,R(-81n,64n),"abstract conditional payoff");
      samePair(positive.exact_integrals.mean_error,R(1n,192n),"analytic conditional error");
      eq(error,R(1n,192n),"independent conditional difference");
      const tl=verifyFlow("positive.true.left",p.P_low_a,point(mt));
      const tr=verifyFlow("positive.true.right",p.P_high_a,point(mt));
      const trueRoot=verifyFlow("positive.true.root",p.P_zero,mean(tl,tr));
      const al=verifyFlow("positive.abstract.left",p.P_low_a,point(ma));
      const ar=verifyFlow("positive.abstract.right",p.P_high_a,point(ma));
      const abstractRoot=verifyFlow("positive.abstract.root",p.P_zero,mean(al,ar));
      sameI(positive.true_root,trueRoot,"true DAG root binding");sameI(positive.abstract_root,abstractRoot,"abstract DAG root binding");
      samePair(positive.coupling.TV,A.one,"continuous-grid TV one");
      samePair(positive.coupling.W1,R(1n,16n),"positive midpoint coupling");
      samePair(positive.coupling.L,R(3n,2n),"local true derivative bound");
      samePair(positive.coupling.boundary_probability,zero,"positive coupling avoids reset surface");
      samePair(positive.coupling.local_bound,R(3n,32n),"local mean certificate");
      const eBounds=[positive.operator_bounds.root,positive.operator_bounds.left,positive.operator_bounds.right].map(v=>v.map(read));
      [E0,EL,ER].forEach((e,i)=>need(A.cmp(eBounds[i][0],e[0])<=0&&A.cmp(e[1],eBounds[i][1])<=0,"operator interval contains independent exp"));
      const left=A.div(eBounds[0][1],R(3n)),right=A.mul(R(2n,3n),eBounds[0][1]);
      const shared=A.add(A.mul(left,eBounds[1][1]),A.mul(right,eBounds[2][1]));
      const wrong=A.mul(right,eBounds[2][1]);
      samePair(positive.transport.left,left,"left probability weight");
      samePair(positive.transport.right,right,"right probability weight");
      samePair(positive.transport.shared_terminal,shared,"both incoming weights accumulated");
      samePair(positive.transport.wrong_last_incoming_only,wrong,"explicit wrong overwrite comparator");
      const coarse=A.mul(shared,R(3n,32n)),tight=A.mul(shared,error);
      samePair(positive.transport.coarse_root_bound,coarse,"coarse root coupling bound");
      samePair(positive.transport.exact_mean_root_bound,tight,"exact mean root transport");
      const gap=[A.sub(abstractRoot[0],trueRoot[1]),A.sub(abstractRoot[1],trueRoot[0])];
      sameI(positive.root_gap,gap,"root gap enclosure");
      need(A.cmp(gap[0],zero)>0,"nonzero but controlled approximation error");
      const widths=A.add(A.sub(trueRoot[1],trueRoot[0]),A.sub(abstractRoot[1],abstractRoot[0]));
      need(A.cmp(gap[1],A.add(tight,widths))<=0,"global coupled error plus numerical enclosure widths");
      need(A.cmp(gap[0],A.mul(wrong,error))>0,"overwriting the shared-child weight would underbound this error");
      const expanded=[A.sub(abstractRoot[0],coarse),A.add(abstractRoot[1],coarse)];
      sameI(positive.expanded_abstract_root,expanded,"robust action enclosure");
      need(A.cmp(expanded[0],trueRoot[0])<=0&&A.cmp(trueRoot[1],expanded[1])<=0,"true root lies in expanded abstract enclosure");
      const others=plan.inputs.positive.other_menu_values.map(v=>point(read(v)));
      need(positive.menu_size===5&&others.length===4,"five-action menu retained");
      positive.other_values.forEach((v,i)=>sameI(v,others[i],"other action exact value"));
      need(positive.true_selected===strict([trueRoot,...others])&&positive.true_selected===0,"true five-action choice");
      need(positive.abstract_selected===strict([abstractRoot,...others])&&positive.abstract_selected===0,"abstract five-action choice");
      need(positive.robust_selected===strict([expanded,...others])&&positive.robust_selected===0,"strict robust five-action choice");
      w.completed.push("positive_shared_child");
      const strip=result.cases[4],radius=R(1n,32n),W=R(1n,1024n);
      need(strip.finite_cells===512,"finite abstraction size fixed");
      samePair(strip.TV,A.one,"second continuous-grid TV one");
      samePair(strip.W1,W,"exact midpoint mean distance");
      samePair(strip.radius,radius,"preselected strip radius");
      samePair(strip.boundary_mass_upper,radius,"uniform strip mass");
      samePair(strip.markov_tail_upper,A.div(W,radius),"same-coupling Markov term");
      samePair(strip.cross_probability_upper,R(1n,16n),"boundary probability certificate");
      samePair(strip.jump_augmented_mean_bound,R(129n,1024n),"jump amplitude included");
      const extremes=[R(-511n,512n),R(-1n,512n),R(1n,512n),R(511n,512n)];
      strip.midpoint_extremes.forEach((v,i)=>samePair(v,extremes[i],"sign-preserving midpoint extrema"));
      samePair(strip.actual_cross_probability,zero,"this same grid never crosses zero");
      samePair(strip.true_mean,R(-5n,2n),"analytic piecewise-linear true mean");
      samePair(strip.grid_mean,R(-5n,2n),"analytic midpoint mean");
      samePair(strip.actual_mean_error,zero,"piecewise-linear mean exactness");
      w.completed.push("boundary_strip");
      need(w.reference_flows===15&&w.reference_exp_terms===192&&w.reference_grid_rounds===30,"independent fixed work");
      return {schema:"hepta.continuous-latent-abstraction-checks.v1",complete:true,...w,arithmetic:A.snapshot()};
    } catch(error) {
      if(w.first_error===null)w.first_error=String(error&&error.message||error);
      throw error;
    }
  }
  function snapshot(){return {...w,arithmetic:A.snapshot()};}
  return {check,snapshot};
}
return {createLatentAbstractionChecker};
