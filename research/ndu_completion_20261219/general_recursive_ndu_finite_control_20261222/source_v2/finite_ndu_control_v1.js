"use strict";
// Independent exact finite primitive. It does not modify the production enum or owner.
function makeFiniteNduControlV1(makeArithmetic) {
  function execute(request, reducedLimits) {
    let q = null, phase = "admission";
    const partial = {completed_states: [], completed_actions: 0, enumerated_maps: 0};
    try {
      q = makeArithmetic(reducedLimits);
      const {fail, tick, zero: Z, one: O, read: R, text: T, add, sub, mul, div, cmp,
        neg, sum, clip, exactObject: obj, array: arr, integer: int, name, bool} = q;
      const eq = (a, b) => cmp(a, b) === 0;
      const bounds = x => {
        arr(x, 2, 2); const z = x.map(R);
        if (cmp(z[0], z[1]) >= 0) fail("bounds_order"); return z;
      };
      const inside = (v, b) => { if (cmp(v, b[0]) < 0 || cmp(v, b[1]) > 0) fail("continuation_bounds"); return v; };
      function parseAction(x, mode, budget, b) {
        obj(x, ["id", "kind", "h", "noise_dimension", "variance_floor", "require_full_span", "atoms"]);
        const id = name(x.id), kind = x.kind;
        if (kind !== "emit" && kind !== "refine") fail("action_kind");
        const h = R(x.h), dimension = int(x.noise_dimension, 0, 1, "noise_dimension");
        const floor = R(x.variance_floor), full = bool(x.require_full_span);
        if (cmp(h, Z) < 0 || cmp(floor, Z) < 0) fail("negative_step_or_floor");
        const atoms = arr(x.atoms, 1, 4).map(a => {
          obj(a, ["p", "m", "r", "beta", "gamma", "relu", "cost_units"].concat(mode === "step" ? ["y"] : ["next", "terminal"]));
          const v = {p:R(a.p), m:R(a.m), r:R(a.r), beta:R(a.beta), gamma:R(a.gamma),
            cost:int(a.cost_units, 0, 64, "physical_cost_units")};
          if (cmp(v.p, Z) <= 0) fail("positive_complete_law");
          if (v.cost > budget) fail("pathwise_budget");
          v.relu = arr(a.relu, 0, 2).map(n => { obj(n, ["v","w","b"]); return {v:R(n.v), w:R(n.w), b:R(n.b)}; });
          if (mode === "step") v.y = inside(R(a.y), b);
          else {
            if (kind === "emit") {
              if (a.next !== null || typeof a.terminal !== "string") fail("emit_terminal_contract");
              v.next = null; v.terminal = inside(R(a.terminal), b);
            } else {
              if (a.terminal !== null) fail("refine_successor_contract");
              v.next = int(a.next, 0, 15, "successor_index"); v.terminal = null;
            }
          }
          return v;
        });
        if (!eq(sum(atoms.map(a => a.p)), O)) fail("law_mass");
        if (!eq(sum(atoms.map(a => mul(a.p, a.m))), Z)) fail("increment_not_centered");
        const sigma = sum(atoms.map(a => mul(a.p, mul(a.m, a.m))));
        if (dimension === 0) {
          if (!eq(floor, Z) || atoms.some(a => !eq(a.m, Z) || !eq(a.gamma, Z))) fail("zero_designated_dimension");
        } else if (cmp(floor, Z) <= 0 || cmp(sigma, floor) < 0) fail("covariance_floor");
        if (full && atoms.length !== dimension + 1) fail("representation_incomplete");
        const gammaBar = sum(atoms.map(a => mul(a.p, a.gamma)));
        let L = Z;
        for (const a of atoms) {
          a.leverage = dimension === 0 ? Z : div(a.m, sigma);
          a.slopeLo = neg(a.beta); a.slopeHi = neg(a.beta);
          for (const n of a.relu) {
            const vw = mul(n.v, n.w);
            if (cmp(vw, Z) < 0) a.slopeLo = add(a.slopeLo, vw);
            else a.slopeHi = add(a.slopeHi, vw);
          }
          const noise = mul(h, mul(gammaBar, a.leverage));
          a.bracketLo = add(add(O, mul(h, a.slopeLo)), noise);
          a.bracketHi = add(add(O, mul(h, a.slopeHi)), noise);
          if (cmp(a.bracketLo, Z) < 0) fail("nonmonotone_driver");
          L = add(L, mul(a.p, a.bracketHi));
        }
        return {id,kind,h,dimension,full,atoms,sigma,gammaBar,L};
      }
      function evaluate(a, ys, b) {
        tick("actions"); tick("atoms", a.atoms.length);
        for (const y of ys) inside(y, b);
        const mean = sum(a.atoms.map((x,i) => mul(x.p, ys[i])));
        const z = a.dimension === 0 ? Z : div(sum(a.atoms.map((x,i) => mul(x.p, mul(x.m, ys[i])))), a.sigma);
        const residual = a.atoms.map((x,i) => sub(sub(ys[i], mean), mul(z, x.m)));
        const f = a.atoms.map((x,i) => {
          let v = add(sub(x.r, mul(x.beta, ys[i])), mul(x.gamma, z));
          for (const n of x.relu) {
            tick("neural_units");
            const h = add(mul(n.w, ys[i]), n.b);
            v = add(v, mul(n.v, cmp(h, Z) > 0 ? h : Z));
          }
          return v;
        });
        const F = ys.map((y,i) => add(y, mul(a.h, f[i])));
        const raw = sum(a.atoms.map((x,i) => mul(x.p, F[i])));
        const value = clip(raw, b[0], b[1]);
        const zF = a.dimension === 0 ? Z : div(sum(a.atoms.map((x,i) => mul(x.p, mul(x.m, F[i])))), a.sigma);
        const residualF = a.atoms.map((x,i) => sub(sub(F[i],raw), mul(zF,x.m)));
        if (!eq(sum(a.atoms.map((x,i) => mul(x.p,residual[i]))), Z) ||
            !eq(sum(a.atoms.map((x,i) => mul(x.p,mul(x.m,residual[i])))), Z) ||
            !eq(sum(a.atoms.map((x,i) => mul(x.p,residualF[i]))), Z) ||
            !eq(sum(a.atoms.map((x,i) => mul(x.p,mul(x.m,residualF[i])))), Z)) fail("regression_identity");
        if (a.full && (residual.some(v=>!eq(v,Z)) || residualF.some(v=>!eq(v,Z)))) fail("full_span_residual");
        const physical = sum(a.atoms.map(x=>mul(x.p,q.Q(BigInt(x.cost)))));
        const row = {id:a.id,kind:a.kind,mean:T(mean),covariance:T(a.sigma),z:T(z),
          residual:residual.map(T),driver_values:f.map(T),euler_values:F.map(T),
          euler_z:T(zF),euler_residual:residualF.map(T),projection_correction:T(sub(raw,value)),
          raw:T(raw),value:T(value),projected:!eq(raw,value),lipschitz:T(a.L),
          physical_expected_cost:T(physical),bracket_lower:a.atoms.map(x=>T(x.bracketLo)),
          bracket_upper:a.atoms.map(x=>T(x.bracketHi))};
        partial.completed_actions++; return {value,row};
      }
      function parseModel(x) {
        obj(x, ["schema","scope","objective_id","parameter_epoch","law_id","bounds","root","nodes"]);
        if (x.schema !== "hepta.finite-recursive-ndu.model.v1" || x.scope !== "synthetic_complete_finite_law") fail("model_profile");
        const bindings = {objective_id:name(x.objective_id),parameter_epoch:name(x.parameter_epoch),law_id:name(x.law_id)};
        const b = bounds(x.bounds);
        const ns = arr(x.nodes, 1, 16).map(n => {
          obj(n, ["id","rank","budget_units","actions"]);
          const budget = int(n.budget_units, 0, 64, "state_budget");
          const acts = arr(n.actions, 1, 3).map(a => parseAction(a,"model",budget,b));
          if (new Set(acts.map(a=>a.id)).size !== acts.length) fail("action_identity");
          return {id:name(n.id),rank:int(n.rank,0,4,"rank"),budget,actions:acts};
        });
        if (new Set(ns.map(n=>n.id)).size !== ns.length) fail("state_identity");
        const root = int(x.root,0,ns.length-1,"root_index");
        for (const n of ns) for (const a of n.actions) for (const v of a.atoms) {
          if (v.next !== null && (v.next >= ns.length || ns[v.next].rank >= n.rank)) fail("rank_or_successor");
          if (v.next !== null && ns[v.next].budget !== n.budget-v.cost) fail("successor_budget_binding");
        }
        return {ns,b,root,bindings,order:ns.map((_,i)=>i).sort((i,j)=>ns[i].rank-ns[j].rank || i-j)};
      }
      function solve(x, enumerate) {
        const model = parseModel(x), {ns,b,root,order}=model;
        phase="backward_induction"; const values=new Array(ns.length), policy=new Array(ns.length), rows=new Array(ns.length);
        const physical=new Array(ns.length), maximumCost=new Array(ns.length);
        for (const i of order) {
          tick("states"); let best=null, chosen=-1; const ar=[];
          for (let k=0;k<ns[i].actions.length;k++) {
            const a=ns[i].actions[k], y=a.atoms.map(v=>v.next===null?v.terminal:values[v.next]);
            const e=evaluate(a,y,b); ar.push(e.row);
            if (best===null || cmp(e.value,best)>0) {best=e.value;chosen=k;}
          }
          values[i]=best;policy[i]=chosen;
          const selected=ns[i].actions[chosen];
          physical[i]=sum(selected.atoms.map(v=>mul(v.p,add(q.Q(BigInt(v.cost)),v.next===null?Z:physical[v.next]))));
          maximumCost[i]=Math.max(...selected.atoms.map(v=>v.cost+(v.next===null?0:maximumCost[v.next])));
          if(maximumCost[i]>ns[i].budget)fail("selected_path_budget_invariant");
          rows[i]={id:ns[i].id,rank:ns[i].rank,budget_units:ns[i].budget,value:T(best),selected:chosen,
            expected_physical_cost:T(physical[i]),maximum_path_cost:maximumCost[i],actions:ar};
          partial.completed_states.push(i);
        }
        const result={bindings:model.bindings,root_value:T(values[root]),selected_state_map:policy,states:rows,
          optimum_scope:"declared_finite_rectangular_pure_action_catalog",
          root_expected_physical_cost:T(physical[root]),root_maximum_path_cost:maximumCost[root],enum_check:null};
        if (enumerate) {
          phase="bounded_state_map_enumeration"; let count=1;
          for (const n of ns) {count*=n.actions.length;if(count>256)fail("enumeration_cap");}
          let maximum=null, firstMap=null;
          for(let code=0;code<count;code++){
            tick("policies");let vcode=code;const map=ns.map(n=>{const k=vcode%n.actions.length;vcode=Math.floor(vcode/n.actions.length);return k;});
            const ev=new Array(ns.length);
            for(const i of order){tick("states");const a=ns[i].actions[map[i]];ev[i]=evaluate(a,a.atoms.map(v=>v.next===null?v.terminal:ev[v.next]),b).value;}
            if(maximum===null||cmp(ev[root],maximum)>0){maximum=ev[root];firstMap=map;}
            partial.enumerated_maps++;
          }
          if(!eq(maximum,values[root]))fail("enumeration_disagrees");
          result.enum_check={count,value:T(maximum),first_state_map:firstMap,maximum_equal_to_dp:true};
        }
        return result;
      }
      function q32(x) {
        obj(x,["lower_raw","upper_raw","terminal_raw","events"]);
        function raw(s){if(typeof s!=="string"||s.length>20||!/^-?(0|[1-9][0-9]*)$/.test(s))fail("q32_raw_syntax");const n=BigInt(s);if(n<-(1n<<63n)||n>=(1n<<63n)||n.toString()!==s)fail("q32_i64");return n;}
        const lo=raw(x.lower_raw),hi=raw(x.upper_raw),terminal=raw(x.terminal_raw),scale=1n<<32n;
        if(lo>=hi||terminal<lo||terminal>hi)fail("q32_bounds");
        const es=arr(x.events,1,512).map(e=>{obj(e,["instant_raw","discount_raw"]);const r=raw(e.instant_raw),d=raw(e.discount_raw);if(r<lo||r>hi||d<0n||d>scale)fail("q32_event");return {r,d};});
        let u=terminal,exact=q.Q(terminal,scale),bound=Z,projections=0;
        const values=[u.toString()];
        for(let k=es.length-1;k>=0;k--){
          tick("q32_products");const e=es[k],p=q.I("*",e.d,u),mag=p<0n?-p:p;
          let v=q.I("/",mag,scale);const rem=q.I("%",mag,scale),half=scale/2n;
          if(rem>half||(rem===half&&q.I("%",v,2n)!==0n))v=q.I("+",v,1n);
          if(p<0n)v=-v;const rawValue=q.I("+",e.r,v);
          u=rawValue<lo?lo:rawValue>hi?hi:rawValue;if(u!==rawValue)projections++;
          exact=clip(add(q.Q(e.r,scale),mul(q.Q(e.d,scale),exact)),q.Q(lo,scale),q.Q(hi,scale));
          bound=add(mul(q.Q(e.d,scale),bound),q.Q(1n,2n*scale));values.unshift(u.toString());
        }
        const error=q.abs(sub(q.Q(u,scale),exact));if(cmp(error,bound)>0)fail("q32_error_bound");
        return {values_raw:values,projections,real_same_quantized_inputs:T(exact),absolute_error:T(error),bound:T(bound),crate_admission_executed:false};
      }
      obj(request,["operation","payload"]);
      let result;
      if(request.operation==="step"){
        obj(request.payload,["bounds","budget_units","action"]);const b=bounds(request.payload.bounds);
        const a=parseAction(request.payload.action,"step",int(request.payload.budget_units,0,64,"state_budget"),b);
        phase="step";result=evaluate(a,a.atoms.map(x=>x.y),b).row;
      } else if(request.operation==="solve"){
        obj(request.payload,["model","enumerate"]);result=solve(request.payload.model,bool(request.payload.enumerate));
      } else if(request.operation==="q32_path_arithmetic") {phase="q32_path_arithmetic";result=q32(request.payload);}
      else fail("operation");
      phase="complete";
      return {schema:"hepta.finite-recursive-ndu.result.v1",status:"complete",result,partial,work:{...q.work},caps:q.caps,physical_model_evaluations:0};
    } catch(e) {
      return {schema:"hepta.finite-recursive-ndu.result.v1",status:"rejected",phase,
        first_error:typeof e.code==="string"?e.code:"unexpected_exception",
        exception_name:typeof e.name==="string"?e.name:"unknown",partial,
        work:q?{...q.work}:null,caps:q?q.caps:null,physical_model_evaluations:0};
    }
  }
  return Object.freeze({execute});
}
