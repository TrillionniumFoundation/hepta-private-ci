"use strict";
// Fixed exact rational nonlinear profiles. No model, host, clock measurement, RNG or exp/log.
// Requires unchanged makeNduRationalV1, blob 8a735bd822d2e6f08fecffc31048d6222daf7d9f.
function penNonlinearContinuationR3(raw) {
  const R=makeNduRationalV1({
    integer_ops:250000,gcd_steps:150000,rational_ops:30000,comparisons:20000,
    input_rationals:4096,states:16,actions:48,atoms:192,
    neural_units:0,q32_products:0,policies:0
  });
  const out={schema:"hepta.pen-nonlinear-continuation.result.r3",complete:false,
    first_error:null,work:R.work,records:[],menu_admissions:[],
    resource_component_checks:0,backup_attempts:0,backup_returns:0,
    true_PEN_execution:false,physical_price:null,root_same_mu_evaluated:false};
  const need=(x,k)=>{if(!x)R.fail(k);};
  const eq=(a,b)=>R.cmp(a,b)===0,le=(a,b)=>R.cmp(a,b)<=0;
  const positive=x=>R.cmp(x,R.zero)>0,nonnegative=x=>R.cmp(x,R.zero)>=0;
  const q=x=>R.read(x);
  let half,two;
  function value(a,choose,approximate=false) {
    need(out.backup_attempts<512,"backup_call_cap");out.backup_attempts++;
    let answer=a.offset;
    if(a.kind==="quadratic") {
      const x=choose(a.atoms[0].child);
      answer=R.add(answer,R.add(x,R.mul(a.coefficient,R.mul(x,x))));
    } else if(a.kind==="mean_square") {
      const x=choose(a.atoms[0].child),y=choose(a.atoms[1].child),d=R.sub(y,x);
      answer=R.add(answer,R.add(R.mul(half,R.add(x,y)),
        R.mul(a.coefficient,R.mul(d,d))));
    }
    if(approximate)answer=R.add(answer,a.approx_shift);
    out.backup_returns++;return answer;
  }
  function jacobian(a,by) {
    const xs=a.atoms.map(z=>by.get(z.child)),k2=R.mul(two,a.coefficient);
    let m,M;
    if(a.kind==="constant"){m=[R.zero];M=[R.zero];}
    else if(a.kind==="quadratic"){
      m=[R.add(R.one,R.mul(k2,xs[0].lo))];
      M=[R.add(R.one,R.mul(k2,xs[0].hi))];
    } else {
      const lo=R.sub(xs[1].lo,xs[0].hi),hi=R.sub(xs[1].hi,xs[0].lo);
      m=[R.sub(half,R.mul(k2,hi)),R.add(half,R.mul(k2,lo))];
      M=[R.sub(half,R.mul(k2,lo)),R.add(half,R.mul(k2,hi))];
    }
    need(m.every((x,j)=>nonnegative(x)&&le(x,M[j])),"nonnegative_Jacobian_interval");
    return {m,M};
  }
  function dot(a,coeff,choose) {
    let answer=R.zero;
    for(let j=0;j<a.atoms.length;j++)answer=R.add(answer,R.mul(coeff[j],choose(a.atoms[j].child)));
    return answer;
  }
  function signed(a,choose) {
    let answer=R.zero;
    for(let j=0;j<a.atoms.length;j++){
      const x=choose(a.atoms[j].child),c=nonnegative(x)?a.m[j]:a.M[j];
      answer=R.add(answer,R.mul(c,x));
    }
    return answer;
  }
  try {
    half=R.Q(1n,2n);two=R.Q(2n);
    R.exactObject(raw,["schema","epoch","clock_unit","deadline","resource_names","root","states"]);
    need(raw.schema==="hepta.pen-nonlinear-continuation.model.r3","schema");
    const epoch=R.name(raw.epoch),root=R.name(raw.root);
    need(raw.clock_unit==="fixture_tick","declared_fixture_clock_only");
    const deadline=q(raw.deadline);need(nonnegative(deadline),"deadline_nonnegative");
    const resources=R.array(raw.resource_names,1,15).map(R.name),dim=resources.length;
    need(new Set(resources).size===dim,"unique_resources");
    const by=new Map();
    for(const v of R.array(raw.states,1,16)){
      R.tick("states");
      R.exactObject(v,["id","rank","time","budget","box","terminal","critic","incumbent","candidate","actions"]);
      const id=R.name(v.id),rank=R.integer(v.rank,0,8,"rank");
      need(!by.has(id),"unique_state");
      const time=q(v.time),budget=R.array(v.budget,dim,dim).map(q);
      const box=R.array(v.box,2,2).map(q),critic=q(v.critic);
      need(nonnegative(time)&&le(time,deadline)&&budget.every(nonnegative),"state_time_and_budget");
      need(le(box[0],box[1])&&le(box[0],critic)&&le(critic,box[1]),"critic_box");
      const terminal=v.terminal===null?null:q(v.terminal);
      const s={id,rank,time,budget,lo:box[0],hi:box[1],critic,terminal,
        incumbent:terminal===null?R.name(v.incumbent):null,
        candidate:terminal===null?R.name(v.candidate):null,actions:[]};
      if(terminal!==null)need(rank===0&&v.incumbent===null&&v.candidate===null&&
        le(s.lo,terminal)&&le(terminal,s.hi),"fixed_terminal");
      else need(rank>0&&R.cmp(time,deadline)<0,"nonterminal_before_deadline");
      const seen=new Set();
      for(const av of R.array(v.actions,terminal===null?1:0,terminal===null?3:0)){
        R.tick("actions");
        R.exactObject(av,["name","kind","offset","coefficient","approx_shift","atoms"]);
        const name=R.name(av.name);need(!seen.has(name),"unique_action");seen.add(name);
        need(["constant","quadratic","mean_square"].includes(av.kind),"fixed_profile");
        const a={name,kind:av.kind,offset:q(av.offset),coefficient:q(av.coefficient),
          approx_shift:q(av.approx_shift),atoms:[]};
        need(nonnegative(a.coefficient)&&(a.kind!=="constant"||eq(a.coefficient,R.zero)),
          "fixed_nonnegative_quadratic_coefficient");
        const count=a.kind==="mean_square"?2:1;
        for(const z of R.array(av.atoms,count,count)){
          R.tick("atoms");R.exactObject(z,["child","p","duration","cost"]);
          const atom={child:R.name(z.child),p:q(z.p),duration:q(z.duration),
            cost:R.array(z.cost,dim,dim).map(q)};
          need(eq(atom.p,count===2?half:R.one)&&nonnegative(atom.duration)&&
            atom.cost.every(nonnegative),"fixed_positive_physical_atoms");
          a.atoms.push(atom);
        }
        s.actions.push(a);
      }
      by.set(id,s);
    }
    need(by.has(root),"root_present");
    const ordered=[...by.values()].sort((a,b)=>a.rank-b.rank||(a.id<b.id?-1:a.id>b.id?1:0));
    for(const s of ordered)for(const a of s.actions)for(const atom of a.atoms){
      need(by.has(atom.child)&&by.get(atom.child).rank<s.rank,"finite_strict_DAG");
      need(eq(R.add(s.time,atom.duration),by.get(atom.child).time),
        "same_joint_duration_and_child_clock");
    }
    const solved=new Map();
    for(const s of ordered){
      if(s.terminal!==null){
        const t={old:s.terminal,candidate:s.terminal,optimum:s.terminal,
          E:R.abs(R.sub(s.critic,s.terminal)),L:R.zero};
        solved.set(s.id,t);
        out.records.push({state:s.id,terminal:R.text(s.terminal),critic:R.text(s.critic),
          E:R.text(t.E),L:"0",old:R.text(t.old),candidate:R.text(t.candidate),
          optimum:R.text(t.optimum)});
        continue;
      }
      const admitted=[],rejected=[];
      for(const a of s.actions){
        let feasible=true;
        for(const atom of a.atoms){
          const child=by.get(atom.child);
          for(let k=0;k<dim;k++){
            out.resource_component_checks++;
            if(!le(R.add(atom.cost[k],child.budget[k]),s.budget[k]))feasible=false;
          }
        }
        if(!feasible){rejected.push(a.name);continue;}
        const j=jacobian(a,by);
        const low=value(a,k=>by.get(k).lo),high=value(a,k=>by.get(k).hi);
        need(le(s.lo,low)&&le(high,s.hi),"true_value_box_closed");
        admitted.push({...a,...j,eta:R.abs(a.approx_shift),
          box_image:[low,high],value_q:value(a,k=>by.get(k).critic,true)});
      }
      out.menu_admissions.push({state:s.id,admitted:admitted.map(a=>a.name),rejected_resources:rejected});
      need(admitted.length>0,"nonempty_feasible_menu");
      const old=admitted.find(a=>a.name===s.incumbent),neo=admitted.find(a=>a.name===s.candidate);
      need(old!==undefined,"incumbent_resource_or_name");
      need(neo!==undefined,"candidate_resource_or_name");
      let best=admitted[0];
      for(const a of admitted)if(R.cmp(a.value_q,best.value_q)>0)best=a;
      const alpha=R.sub(best.value_q,neo.value_q);
      const rho=R.abs(R.sub(s.critic,old.value_q));
      const E=R.add(R.add(rho,old.eta),dot(old,old.M,k=>solved.get(k).E));
      const A=R.sub(R.sub(R.sub(R.sub(neo.value_q,s.critic),neo.eta),E),
        dot(neo,neo.M,k=>solved.get(k).E));
      const L=R.add(A,signed(neo,k=>solved.get(k).L));
      const oldValue=value(old,k=>solved.get(k).old);
      const newValue=value(neo,k=>solved.get(k).candidate);
      let optimum=null,optimumName=null;
      for(const a of admitted){
        const v=value(a,k=>solved.get(k).optimum);
        if(optimum===null||R.cmp(v,optimum)>0){optimum=v;optimumName=a.name;}
      }
      const gain=R.sub(newValue,oldValue),criticError=R.abs(R.sub(oldValue,s.critic));
      need(le(criticError,E),"internal_critic_error_bound");
      need(le(L,gain),"internal_policy_improvement_bound");
      need(nonnegative(alpha)&&le(oldValue,optimum)&&le(newValue,optimum),"internal_DP_bound");
      for(const v of [oldValue,newValue,optimum])need(le(s.lo,v)&&le(v,s.hi),"internal_value_box");
      solved.set(s.id,{old:oldValue,candidate:newValue,optimum,E,L});
      out.records.push({state:s.id,terminal:null,critic:R.text(s.critic),
        incumbent:old.name,candidate_action:neo.name,rejected_resources:rejected,
        approximate_argmax:best.name,true_argmax:optimumName,
        rho:R.text(rho),alpha:R.text(alpha),E:R.text(E),A:R.text(A),L:R.text(L),
        critic_error:R.text(criticError),old:R.text(oldValue),candidate:R.text(newValue),
        optimum:R.text(optimum),gain:R.text(gain),
        actions:admitted.map(a=>({name:a.name,kind:a.kind,offset:R.text(a.offset),
          coefficient:R.text(a.coefficient),approx_shift:R.text(a.approx_shift),
          eta:R.text(a.eta),m:a.m.map(R.text),M:a.M.map(R.text),
          box_image:a.box_image.map(R.text),critic_backup:R.text(a.value_q),
          atoms:a.atoms.map(z=>({child:z.child,p:R.text(z.p),duration:R.text(z.duration),
            cost:z.cost.map(R.text)}))}))});
    }
    const final=solved.get(root),gain=R.sub(final.candidate,final.old);
    out.epoch=epoch;out.root=root;out.clock_unit=raw.clock_unit;out.deadline=R.text(deadline);
    out.resource_names=resources;
    out.summary={old:R.text(final.old),candidate:R.text(final.candidate),
      optimum:R.text(final.optimum),critic_error_bound:R.text(final.E),
      improvement_lower:R.text(final.L),gain:R.text(gain),
      accept_in_explicit_finite_model:positive(final.L)};
    out.caps={...R.caps,backup_attempts:512,integer_bits:4096};
    out.complete=true;
  }catch(error){
    out.complete=false;
    out.first_error={code:typeof error.code==="string"?error.code:"unexpected_reference_error",
      message:String(error.message||error)};
  }
  return out;
}
