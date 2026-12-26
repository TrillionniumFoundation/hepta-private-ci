"use strict";
// Explicit finite joint affine reference only. No model, host, clock measurement, Owner or RNG.
// Requires the unchanged makeNduRationalV1 source (8a735bd822d2e6f08fecffc31048d6222daf7d9f).
function penContinuationReferenceV1(raw) {
  const R = makeNduRationalV1({
    integer_ops: 250000, gcd_steps: 150000, rational_ops: 30000, comparisons: 20000,
    input_rationals: 4096, states: 16, actions: 48, atoms: 192,
    neural_units: 0, q32_products: 0, policies: 0
  });
  const out = {schema:"hepta.pen-continuation.reference-result.v1", complete:false,
    first_error:null, work:R.work, records:[], menu_admissions:[], resource_component_checks:0,
    true_pen_execution:false, physical_price:null, root_same_mu_evaluated:false};
  const fail = (ok, code) => { if (!ok) R.fail(code); };
  const eq = (a,b) => R.cmp(a,b) === 0;
  const le = (a,b) => R.cmp(a,b) <= 0;
  const q = x => R.read(x);
  const positive = x => R.cmp(x,R.zero)>0;
  const nonnegative = x => R.cmp(x,R.zero)>=0;
  const mx = (a,b) => R.cmp(a,b)>=0 ? a : b;
  function dot(offset, atoms, field, values) {
    let answer=offset;
    for (const atom of atoms) answer=R.add(answer,R.mul(atom[field],values(atom.child)));
    return answer;
  }
  function boxImage(a, field, offset, by) {
    return [dot(offset,a.atoms,field,k=>by.get(k).lo),
            dot(offset,a.atoms,field,k=>by.get(k).hi)];
  }
  function defect(a, by) {
    let lo=R.sub(a.offset,a.approx_offset),hi=lo;
    for (const atom of a.atoms) {
      const d=R.sub(atom.weight,atom.approx_weight), s=by.get(atom.child);
      lo=R.add(lo,R.mul(d,nonnegative(d)?s.lo:s.hi));
      hi=R.add(hi,R.mul(d,nonnegative(d)?s.hi:s.lo));
    }
    return {lo,hi,eta:mx(R.abs(lo),R.abs(hi))};
  }
  try {
    R.exactObject(raw,["schema","epoch","clock_unit","deadline","resource_names","root","states"]);
    fail(raw.schema==="hepta.pen-continuation.joint-affine.v1","schema");
    const epoch=R.name(raw.epoch),root=R.name(raw.root);
    fail(raw.clock_unit==="fixture_tick","reference_clock_is_not_measured_pen_time");
    const deadline=q(raw.deadline);fail(nonnegative(deadline),"nonnegative_deadline");
    const names=R.array(raw.resource_names,1,15).map(R.name),dim=names.length;
    fail(new Set(names).size===dim,"unique_resources");
    const input=R.array(raw.states,1,16),by=new Map();
    for (const value of input) {
      R.tick("states");
      R.exactObject(value,["id","rank","time","budget","box","terminal","critic","incumbent","candidate","actions"]);
      const id=R.name(value.id),rank=R.integer(value.rank,0,8,"rank");
      fail(!by.has(id),"unique_state");
      const time=q(value.time),budget=R.array(value.budget,dim,dim).map(q);
      const box=R.array(value.box,2,2).map(q),critic=q(value.critic);
      fail(nonnegative(time)&&le(time,deadline)&&budget.every(nonnegative),"state_resource_time");
      fail(le(box[0],box[1])&&le(box[0],critic)&&le(critic,box[1]),"critic_box");
      const terminal=value.terminal===null?null:q(value.terminal);
      const actions=R.array(value.actions,terminal===null?1:0,terminal===null?3:0);
      if(terminal!==null) {
        fail(rank===0&&value.incumbent===null&&value.candidate===null
          &&le(box[0],terminal)&&le(terminal,box[1]),"fixed_terminal");
      } else fail(rank>0&&R.cmp(time,deadline)<0,"nonterminal_rank_before_deadline");
      const row={id,rank,time,budget,lo:box[0],hi:box[1],critic,terminal,actions:[],
        incumbent:terminal===null?R.name(value.incumbent):null,
        candidate:terminal===null?R.name(value.candidate):null};
      const seen=new Set();
      for (const av of actions) {
        R.tick("actions");
        R.exactObject(av,["name","offset","approx_offset","atoms"]);
        const name=R.name(av.name);fail(!seen.has(name),"unique_action");seen.add(name);
        const a={name,offset:q(av.offset),approx_offset:q(av.approx_offset),atoms:[]};
        for(const atom of R.array(av.atoms,1,4)) {
          R.tick("atoms");
          R.exactObject(atom,["child","p","weight","approx_weight","duration","cost"]);
          const z={child:R.name(atom.child),p:q(atom.p),weight:q(atom.weight),
            approx_weight:q(atom.approx_weight),duration:q(atom.duration),
            cost:R.array(atom.cost,dim,dim).map(q)};
          fail(nonnegative(z.p)&&nonnegative(z.weight)&&nonnegative(z.approx_weight)
            &&nonnegative(z.duration)&&z.cost.every(nonnegative),"nonnegative_joint_atom");
          fail(positive(z.p)||(eq(z.weight,R.zero)&&eq(z.approx_weight,R.zero)),
            "zero_physical_mass_has_zero_transport");
          a.atoms.push(z);
        }
        fail(eq(R.sum(a.atoms.map(a=>a.p)),R.one),"complete_physical_law_sum_one");
        row.actions.push(a);
      }
      by.set(id,row);
    }
    fail(by.has(root),"root_present");
    const ordered=Array.from(by.values()).sort((a,b)=>a.rank-b.rank);
    for(const s of ordered) for(const a of s.actions) for(const atom of a.atoms) {
      fail(by.has(atom.child)&&by.get(atom.child).rank<s.rank,"finite_strict_DAG");
      const child=by.get(atom.child);
      if(positive(atom.p)) fail(eq(R.add(s.time,atom.duration),child.time),
        "same_joint_duration_and_child_clock");
    }
    const solved=new Map();
    for(const s of ordered) {
      if(s.terminal!==null) {
        const t={id:s.id,terminal:R.text(s.terminal),old:s.terminal,candidate:s.terminal,
          optimum:s.terminal,E:R.abs(R.sub(s.critic,s.terminal)),L:R.zero};
        solved.set(s.id,t);
        out.records.push({state:s.id,terminal:R.text(s.terminal),
          critic:R.text(s.critic),E:R.text(t.E),L:"0",old:R.text(t.old),
          candidate:R.text(t.candidate),optimum:R.text(t.optimum)});
        continue;
      }
      const admitted=[];
      const rejected=[];
      for(const a of s.actions) {
        let feasible=true;
        for(const atom of a.atoms) if(positive(atom.p)) {
          const child=by.get(atom.child);
          for(let k=0;k<dim;k++) {
            out.resource_component_checks++;
            if(!le(R.add(atom.cost[k],child.budget[k]),s.budget[k])) feasible=false;
          }
        }
        if(!feasible){rejected.push(a.name);continue;}
        const real=boxImage(a,"weight",a.offset,by);
        const appr=boxImage(a,"approx_weight",a.approx_offset,by);
        fail(le(s.lo,real[0])&&le(real[1],s.hi)&&le(s.lo,appr[0])&&le(appr[1],s.hi),
          "true_and_surrogate_box_closed");
        const d=defect(a,by);
        admitted.push({...a,defect:d,
          value_q:dot(a.approx_offset,a.atoms,"approx_weight",k=>by.get(k).critic)});
      }
      out.menu_admissions.push({state:s.id,admitted:admitted.map(a=>a.name),rejected_resources:rejected});
      fail(admitted.length>0,"nonempty_feasible_menu");
      const old=admitted.find(a=>a.name===s.incumbent);
      const neo=admitted.find(a=>a.name===s.candidate);
      fail(old!==undefined,"incumbent_resource_or_name");
      fail(neo!==undefined,"candidate_resource_or_name");

      let best=admitted[0];
      for (const a of admitted) if(R.cmp(a.value_q,best.value_q)>0) best=a;
      const alpha=R.sub(best.value_q,neo.value_q);
      const rho=R.abs(R.sub(s.critic,old.value_q));
      const E=dot(R.add(rho,old.defect.eta),old.atoms,"approx_weight",k=>solved.get(k).E);
      const childE=dot(R.zero,neo.atoms,"approx_weight",k=>solved.get(k).E);
      const A=R.sub(R.sub(R.sub(R.sub(neo.value_q,s.critic),neo.defect.eta),E),childE);
      const L=dot(A,neo.atoms,"approx_weight",k=>solved.get(k).L);
      const oldValue=dot(old.offset,old.atoms,"weight",k=>solved.get(k).old);
      const newValue=dot(neo.offset,neo.atoms,"weight",k=>solved.get(k).candidate);
      let optimum=null,optimumName=null;
      for(const a of admitted) {
        const v=dot(a.offset,a.atoms,"weight",k=>solved.get(k).optimum);
        if(optimum===null||R.cmp(v,optimum)>0){optimum=v;optimumName=a.name;}
      }
      const gain=R.sub(newValue,oldValue);
      fail(le(R.abs(R.sub(oldValue,s.critic)),E),"internal_critic_error_bound");
      fail(le(L,gain),"internal_policy_improvement_bound");
      fail(nonnegative(alpha)&&le(oldValue,optimum)&&le(newValue,optimum),"internal_DP_bound");
      for(const value of [oldValue,newValue,optimum]) fail(le(s.lo,value)&&le(value,s.hi),
        "internal_value_box");
      const row={id:s.id,old:oldValue,candidate:newValue,optimum,E,L};
      solved.set(s.id,row);
      out.records.push({
        state:s.id,terminal:null,critic:R.text(s.critic),incumbent:old.name,candidate_action:neo.name,
        rejected_resources:rejected,approximate_argmax:best.name,true_argmax:optimumName,
        rho:R.text(rho),alpha:R.text(alpha),E:R.text(E),A:R.text(A),L:R.text(L),
        old:R.text(oldValue),candidate:R.text(newValue),optimum:R.text(optimum),gain:R.text(gain),
        actions:admitted.map(a=>({
          name:a.name,offset:R.text(a.offset),approx_offset:R.text(a.approx_offset),
          defect_interval:[R.text(a.defect.lo),R.text(a.defect.hi)],eta:R.text(a.defect.eta),
          critic_backup:R.text(a.value_q),
          atoms:a.atoms.map(z=>({child:z.child,p:R.text(z.p),weight:R.text(z.weight),
            approx_weight:R.text(z.approx_weight),duration:R.text(z.duration),
            cost:z.cost.map(R.text)}))
        }))
      });
    }
    const result=solved.get(root),gain=R.sub(result.candidate,result.old);
    out.epoch=epoch;
    out.root=root;
    out.resource_names=names;
    out.clock_unit=raw.clock_unit;
    out.deadline=R.text(deadline);
    out.summary={old:R.text(result.old),candidate:R.text(result.candidate),
      optimum:R.text(result.optimum),critic_error_bound:R.text(result.E),
      gain:R.text(gain),improvement_lower:R.text(result.L),
      accept_in_explicit_finite_model:positive(result.L)};
    out.caps=R.caps;
    out.complete=true;
  } catch (error) {
    out.first_error={code:typeof error.code==="string"?error.code:"unexpected_reference_error",
      message:String(error.message||error)};
  }
  return out;
}
