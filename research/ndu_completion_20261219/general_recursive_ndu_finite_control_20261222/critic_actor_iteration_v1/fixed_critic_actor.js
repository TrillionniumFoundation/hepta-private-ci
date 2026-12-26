"use strict";
// Fixed one-epoch synthetic experiment. State order is L, R, root. No host, model or training-data IO.
function runFixedCriticActorV1(makeArithmetic, makeControl, makeBounds, makeFit) {
  const STEP_CAPS={integer_ops:40000,gcd_steps:20000,rational_ops:5000,comparisons:5000,
    input_rationals:64,states:0,actions:1,atoms:2,neural_units:2,q32_products:0,policies:0};
  const REDUCTION_CAPS={integer_ops:1000000,gcd_steps:500000,rational_ops:100000,comparisons:50000,
    input_rationals:4096,states:0,actions:0,atoms:0,neural_units:0,q32_products:0,policies:0};
  const OUTER_CAPS={step_calls:50,resource_rows:47,resource_atoms:53,path_checks:53,
    policy_truth_passes:5,menu_passes:4,actor_state_choices:12,critic_td_targets:3,
    critic_updates:1,actor_commits:1,attempts:4,identity_checks:52};
  const work=Object.fromEntries(Object.keys(OUTER_CAPS).map(k=>[k,0]));
  const calls=[],attempts=[],stepWork={};
  let q=null,phase="initialization",model=null,before=null,incumbent=null,fit=null;
  let committed=[0,0,0],after=null;
  function tick(k,n=1) {
    if(!Object.hasOwn(OUTER_CAPS,k)||!Number.isSafeInteger(n)||n<0||n>OUTER_CAPS[k]-work[k])
      throw Object.assign(new Error("outer_work_limit_"+k),{code:"outer_work_limit_"+k});
    work[k]+=n;
  }
  function freeze(x) {
    if(x&&typeof x==="object"){for(const v of Object.values(x))freeze(v);Object.freeze(x);}return x;
  }
  function emit(id,y,cost,resources) {
    return {id,kind:"emit",h:"1",noise_dimension:0,variance_floor:"0",require_full_span:false,
      atoms:[{p:"1",m:"0",r:"0",beta:"0",gamma:"0",relu:[],cost_units:cost,
        next:null,terminal:y,terminal_resources:resources,immediate_resources:null}]};
  }
  function fixedModel() {
    const childBudget=["1","-1/2","1/4","1"];
    const refine={id:"root_refine",kind:"refine",h:"1",noise_dimension:1,
      variance_floor:"1",require_full_span:true,
      atoms:[-1,1].map((m,i)=>({p:"1/2",m:String(m),r:"0",beta:"0",gamma:"1/4",
        relu:[{v:"1/8",w:"1",b:"-1/2"}],cost_units:1,next:i,terminal:null,
        terminal_resources:null,immediate_resources:["0","0","0","1"]}))};
    return freeze({schema:"hepta.fixed-critic-actor.synthetic-model.v1",
      epoch:"synthetic-critic-actor-epoch-1",bounds:["0","2"],root:2,
      state_encoder:"one_hot_L_R_root_with_bound_rank_and_budgets",
      risk_channel:"declared_terminal_constant_one_not_the_recursive_objective",
      resource_order:["declared_risk_observable","negative_quality","pixel","physical_cost_units"],
      nodes:[
        {id:"L",rank:0,path_budget:1,resource_budget:childBudget,actions:[
          emit("L_safe","1/2",0,["1","-1/2","1/4","0"]),
          emit("L_improve","3/4",1,["1","-3/4","1/8","1"]),
          emit("L_pixel_bad","1",1,["1","-1","3/4","1"])]},
        {id:"R",rank:0,path_budget:1,resource_budget:childBudget,actions:[
          emit("R_safe","3/4",0,["1","-3/4","1/4","0"]),
          emit("R_improve","1",1,["1","-1","1/8","1"]),
          emit("R_pixel_bad","3/2",1,["1","-1","3/4","1"])]},
        {id:"root",rank:1,path_budget:2,resource_budget:["1","-1/2","1/4","2"],actions:[
          emit("root_safe","1/4",0,["1","-1/2","1/4","0"]),refine]}]});
  }
  try {
    q=makeArithmetic(REDUCTION_CAPS);
    const b=makeBounds(q),trainer=makeFit(q),engine=makeControl(makeArithmetic);
    const R=q.read,T=q.text,Z=q.zero,add=q.add,sub=q.sub,mul=q.mul,cmp=q.cmp;
    const zeros=["0","0","0","0"];
    const max=xs=>{let z=Z;for(const v of xs)if(cmp(v,z)>0)z=v;return z;};
    const eqText=(a,c,code)=>{if(cmp(R(a),R(c))!==0)q.fail(code);};
    model=fixedModel();before=JSON.stringify(model);
    function epoch() {
      tick("identity_checks");if(JSON.stringify(model)!==before)q.fail("model_epoch_changed");
    }
    epoch();
    function step(tag,i,k,ys) {
      epoch();tick("step_calls");
      const n=model.nodes[i],a=n.actions[k];
      const request={operation:"step",payload:{bounds:[...model.bounds],budget_units:n.path_budget,
        action:{id:a.id,kind:a.kind,h:a.h,noise_dimension:a.noise_dimension,
          variance_floor:a.variance_floor,require_full_span:a.require_full_span,
          atoms:a.atoms.map((v,j)=>({p:v.p,m:v.m,r:v.r,beta:v.beta,gamma:v.gamma,
            relu:v.relu.map(x=>({...x})),cost_units:v.cost_units,y:ys[j]}))}}};
      const record={number:calls.length,tag,state:n.id,action:k,request,response:null};
      calls.push(record);
      const response=engine.execute(request,STEP_CAPS);record.response=response;
      if(response.work)for(const [key,value] of Object.entries(response.work)) {
        if(!Number.isSafeInteger(value)||value<0)q.fail("invalid_child_work");
        if(key==="max_integer_bits")stepWork[key]=Math.max(stepWork[key]||0,value);
        else stepWork[key]=(stepWork[key]||0)+value;
      }
      if(response.status!=="complete")q.fail("finite_step_rejected_"+response.first_error);
      return {call:record.number,row:response.result};
    }
    function resources(i,k,mode,children,pathCosts) {
      tick("resource_rows");
      const n=model.nodes[i],a=n.actions[k],s=[Z,Z,Z,Z],allocations=[];
      let maxPath=0;
      for(const atom of a.atoms) {
        tick("resource_atoms");tick("path_checks");
        const p=R(atom.p),cost=q.Q(BigInt(atom.cost_units));
        let total,branchPath;
        if(atom.next===null) {
          total=atom.terminal_resources.map(R);branchPath=atom.cost_units;
          eqText(atom.terminal_resources[3],String(atom.cost_units),"terminal_physical_cost_binding");
        } else {
          const child=model.nodes[atom.next];
          if(child.rank>=n.rank||child.path_budget!==n.path_budget-atom.cost_units)
            q.fail("conditional_state_or_path_budget_binding");
          eqText(atom.immediate_resources[3],String(atom.cost_units),"increment_physical_cost_binding");
          const next=mode==="allocated"?child.resource_budget:children[atom.next];
          total=atom.immediate_resources.map((v,j)=>add(R(v),R(next[j])));
          branchPath=atom.cost_units+(mode==="allocated"?child.path_budget:pathCosts[atom.next]);
          allocations.push({next:child.id,path_budget:child.path_budget,resources:[...child.resource_budget]});
        }
        if(branchPath>n.path_budget)q.fail("positive_branch_path_budget");
        maxPath=Math.max(maxPath,branchPath);
        if(cmp(cost,Z)<0)q.fail("negative_physical_cost");
        for(let j=0;j<4;j++)s[j]=add(s[j],mul(p,total[j]));
      }
      const certificate=b.resourceRow({estimated:s.map(T),upper_defect:zeros,budget:n.resource_budget});
      return {mode,values:s.map(T),maximum_path_cost:maxPath,allocations,
        certificate,defect_basis:"exact_complete_synthetic_resource_table"};
    }
    function truth(tag,policy) {
      tick("policy_truth_passes");
      const values=[],metrics=[],paths=[],states=[];
      for(let i=0;i<model.nodes.length;i++) {
        const k=policy[i],a=model.nodes[i].actions[k];
        const ys=a.atoms.map(v=>v.next===null?v.terminal:values[v.next]);
        const z=step(tag,i,k,ys),r=resources(i,k,"actual",metrics,paths);
        values[i]=z.row.value;metrics[i]=r.values;paths[i]=r.maximum_path_cost;
        states.push({state:model.nodes[i].id,action:k,call:z.call,value:z.row.value,resources:r});
      }
      return {policy:[...policy],values,states,root_value:values[model.root],
        root_resources:metrics[model.root],root_maximum_path_cost:paths[model.root]};
    }
    phase="incumbent_truth";
    incumbent=truth("initial_incumbent",[0,0,0]);
    function attempt(name,weights,forced) {
      tick("attempts");tick("menu_passes");
      const out={name,critic:[...weights],menus:[],selected:null,incumbent_error:[],
        residual_incumbent:[],residual_optimal_menu:[],alpha:[],local:[],
        resource_certified:null,gain_lower:null,accepted:false,rejection:null,truth:null};
      attempts.push(out);
      const chosen=[];
      for(let i=0;i<model.nodes.length;i++) {
        const n=model.nodes[i],menu=[];out.menus.push(menu);
        let best=null,bestIndex=-1;
        for(let k=0;k<n.actions.length;k++) {
          const a=n.actions[k],ys=a.atoms.map(v=>v.next===null?v.terminal:weights[v.next]);
          const z=step(name+"_menu",i,k,ys),resource=resources(i,k,"allocated",null,null);
          const entry={action:k,id:a.id,call:z.call,value:z.row.value,
            lipschitz:z.row.lipschitz,resource};menu.push(entry);
          if(resource.certificate.conditional_feasible&&(best===null||cmp(R(z.row.value),best)>0)) {
            best=R(z.row.value);bestIndex=k;
          }
        }
        if(bestIndex<0)q.fail("empty_certified_menu");
        tick("actor_state_choices");chosen[i]=forced===null?bestIndex:forced[i];
        q.integer(chosen[i],0,n.actions.length-1,"forced_actor_index");
        const selected=menu[chosen[i]],old=menu[0];
        const childError=max(n.actions[0].atoms.filter(v=>v.next!==null)
          .map(v=>R(out.incumbent_error[v.next])));
        const rho=q.abs(sub(R(weights[i]),R(old.value)));
        out.residual_incumbent.push(T(rho));
        out.incumbent_error.push(b.policyError({residual:T(rho),defect:"0",
          lipschitz:old.lipschitz,child_error:T(childError)}).error);
        out.residual_optimal_menu.push(T(q.abs(sub(R(weights[i]),best))));
        out.alpha.push(selected.resource.certificate.conditional_feasible?
          T(sub(best,R(selected.value))):null);
      }
      out.selected=chosen;
      const losses=[];
      for(let i=0;i<model.nodes.length;i++) {
        const a=model.nodes[i].actions[chosen[i]],selected=out.menus[i][chosen[i]];
        const next=a.atoms.filter(v=>v.next!==null).map(v=>v.next);
        const local=b.incumbentRow({estimate:selected.value,critic:weights[i],defect:"0",
          lipschitz:selected.lipschitz,
          child_error:T(max(next.map(j=>R(out.incumbent_error[j])))),
          self_error:out.incumbent_error[i],child_loss:T(max(next.map(j=>losses[j])))});
        losses.push(R(local.conditional_loss_bound));out.local.push(local);
      }
      const root=model.root,selected=out.menus[root][chosen[root]],a=model.nodes[root].actions[chosen[root]];
      const childLoss=max(a.atoms.filter(v=>v.next!==null).map(v=>losses[v.next]));
      out.gain_lower=T(sub(R(out.local[root].advantage_lower),mul(R(selected.lipschitz),childLoss)));
      out.resource_certified=chosen.every((k,i)=>out.menus[i][k].resource.certificate.conditional_feasible);
      if(!out.resource_certified)out.rejection="conditional_resource_violation";
      else if(out.alpha.some(x=>x===null||cmp(R(x),Z)>0))out.rejection="argmax_gap";
      else if(out.local.some(x=>!x.conditional_local_nondecrease))out.rejection="uncertified_local_improvement";
      else if(cmp(R(out.gain_lower),Z)<=0)out.rejection="no_strict_gain";
      else out.accepted=true;
      phase=name+"_truth_audit";
      out.truth=truth(name+"_truth",chosen);
      out.actual_gain=T(sub(R(out.truth.root_value),R(incumbent.root_value)));
      if(cmp(R(out.actual_gain),R(out.gain_lower))<0)q.fail("gain_certificate_contradicted_by_exact_oracle");
      if(out.accepted&&!out.truth.states.every(x=>x.resources.certificate.conditional_feasible))
        q.fail("resource_certificate_contradicted_by_exact_oracle");
      if(out.accepted){tick("actor_commits");committed=[...chosen];}
      return out;
    }
    const initialWeights=["0","0","1/4"];
    phase="no_update_control";attempt("no_update",initialWeights,null);
    phase="fixed_td_targets";
    const targets=[];
    for(let i=0;i<model.nodes.length;i++) {
      tick("critic_td_targets");const a=model.nodes[i].actions[0];
      const ys=a.atoms.map(v=>v.next===null?v.terminal:initialWeights[v.next]);
      targets.push(step("fixed_td_target",i,0,ys).row.value);
    }
    phase="one_critic_gradient_update";tick("critic_updates");
    fit=trainer.fit({weights:initialWeights,targets,rate:"1",bounds:model.bounds});
    phase="trained_greedy";attempt("trained_greedy",fit.weights_after,null);
    phase="bad_resource_control";attempt("bad_resource",fit.weights_after,[2,1,1]);
    phase="wrong_actor_control";attempt("wrong_actor",fit.weights_after,[1,1,0]);
    epoch();after=JSON.stringify(model);phase="complete";
    return {schema:"hepta.fixed-critic-actor.result.v1",status:"complete",
      model,model_before:before,model_after:after,model_identity_equal:before===after,
      incumbent,fit,attempts,committed_actor:committed,step_calls:calls,
      work:{outer:{...work},steps:{...stepWork},reductions:{...q.work}},
      caps:{outer:OUTER_CAPS,per_step:STEP_CAPS,reductions:REDUCTION_CAPS},
      synthetic_resource_certificates_only:true,generator_parameter_updates:0,
      neural_model_evaluations:0,reverse_ad_calls:0,new_exp:0,new_log:0};
  } catch(e) {
    return {schema:"hepta.fixed-critic-actor.result.v1",status:"rejected",phase,
      first_error:typeof e.code==="string"?e.code:"unexpected_exception",
      exception_name:typeof e.name==="string"?e.name:"unknown",
      model,model_before:before,model_after:after,incumbent,fit,attempts,committed_actor:committed,
      step_calls:calls,work:{outer:{...work},steps:{...stepWork},reductions:q?{...q.work}:null},
      caps:{outer:OUTER_CAPS,per_step:STEP_CAPS,reductions:REDUCTION_CAPS}};
  }
}
