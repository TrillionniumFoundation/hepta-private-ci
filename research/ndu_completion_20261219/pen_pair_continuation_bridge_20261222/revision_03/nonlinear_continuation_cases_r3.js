"use strict";
// One fixed new qualification; no old r2 invocation and no real PEN input.
function runNonlinearContinuationR3Fixed(document) {
  const A=makeNduRationalV1({integer_ops:50000,gcd_steps:30000,rational_ops:5000,
    comparisons:4000,input_rationals:512,states:0,actions:0,atoms:32,
    neural_units:0,q32_products:0,policies:0});
  const out={schema:"hepta.pen-nonlinear-continuation.fixed-result.r3",
    complete:false,first_error:null,checks:[],cases:[],calls:[],inputs:document,
    algebra_work:A.work,physical_walk_edges:0,
    actual_PEN:null,actual_model:null,physical_price:null,old_r2_replayed:false};
  const names=[
    "F1_nonzero_residual_and_model_defect",
    "F2_negative_L_requires_upper_derivative",
    "F3_same_terminal_law_distinct_recursive_values",
    "F4_reject_nonmonotone_box","F4_reject_noninvariant_box",
    "F4_reject_positive_branch_budget","F4_reject_joint_clock"];
  const need=(v,k)=>{if(!v)A.fail(k);};
  function check(id,ok,details) {
    need(out.checks.length<28,"fixed_check_cap");
    out.checks.push({id,passed:!!ok,details});
    if(!ok)A.fail("oracle_"+id);
  }
  function invoke(i) {
    need(out.calls.length<7&&i===out.calls.length,"one_fixed_call_order");
    const result=penNonlinearContinuationR3(document.models[i].model);
    out.calls.push({name:names[i],result});return result;
  }
  const row=(r,id)=>r.records.find(x=>x.state===id);
  function terminalMeasure(model,rootAction) {
    const by=new Map(A.array(model.states,1,16).map(s=>[s.id,s])),hist=new Map();
    function walk(id,mass,depth) {
      need(depth<=2&&by.has(id),"fixed_physical_walk_depth");
      const s=by.get(id);
      if(s.terminal!==null){
        const x=A.read(s.terminal),key=A.text(x);
        hist.set(key,A.add(hist.get(key)||A.zero,mass));return;
      }
      const actions=A.array(s.actions,id===model.root?2:1,id===model.root?2:1);
      const a=id===model.root?actions.find(x=>x.name===rootAction):actions[0];
      need(a!==undefined,"fixed_physical_root_option");
      for(const atom of A.array(a.atoms,2,2)){
        need(out.physical_walk_edges<32,"physical_walk_edge_cap");
        out.physical_walk_edges++;A.tick("atoms");
        walk(atom.child,A.mul(mass,A.read(atom.p)),depth+1);
      }
    }
    walk(model.root,A.one,0);
    let mean=A.zero;
    for(const [x,p]of hist)mean=A.add(mean,A.mul(A.read(x),p));
    return {histogram:Object.fromEntries([...hist].map(([x,p])=>[x,A.text(p)])),mean:A.text(mean)};
  }
  try {
    A.exactObject(document,["schema","epoch","models"]);
    need(document.schema==="hepta.pen-nonlinear-fixed-inputs.r3"&&
      document.epoch==="NONLINEAR_FIXED_R3","fixed_input_epoch");
    A.array(document.models,7,7);
    document.models.forEach((x,i)=>{
      A.exactObject(x,["name","model"]);need(x.name===names[i],"fixed_model_order");
    });
    let r=invoke(0),s=row(r,"S"),root=row(r,"Root");
    const g1={name:"F1_nonzero_defects",complete:false};out.cases.push(g1);
    check("F1_01",r.complete&&r.first_error===null,"finite nonlinear API completes");
    check("F1_02",s.E==="1/16",{child_E:s.E});
    check("F1_03",s.rho==="3/64",{child_residual:s.rho});
    check("F1_04",s.actions.find(x=>x.name==="off").eta==="1/64","exact full-box offset defect");
    check("F1_05",r.summary.critic_error_bound==="7/128",r.summary);
    check("F1_06",r.summary.improvement_lower==="7/64",r.summary);
    check("F1_07",r.summary.gain==="5/8",r.summary);
    check("F1_08",root.critic_error==="81/2048",{actual_critic_error:root.critic_error});
    check("F1_09",r.summary.accept_in_explicit_finite_model===true,"positive certified gain");
    g1.complete=true;

    r=invoke(1);s=row(r,"S");
    const g2={name:"F2_signed_transport",complete:false};out.cases.push(g2);
    check("F2_01",r.complete&&r.first_error===null,"finite harmonic-free nonlinear API completes");
    check("F2_02",s.alpha==="1",{actor_gap:s.alpha});
    check("F2_03",r.summary.improvement_lower==="-2",r.summary);
    check("F2_04",r.summary.gain==="-7/4",r.summary);
    const wrong=A.mul(A.read("1"),A.read(s.L));
    check("F2_05",A.text(wrong)==="-1"&&A.cmp(wrong,A.read(r.summary.gain))>0,
      {wrong_lower:A.text(wrong),actual_gain:r.summary.gain});
    check("F2_06",r.summary.accept_in_explicit_finite_model===false,"harm kept and not accepted");
    g2.complete=true;

    r=invoke(2);
    const g3={name:"F3_recursive_information",complete:false};out.cases.push(g3);
    check("F3_01",r.complete&&r.first_error===null,"two complete conditional options");
    check("F3_02",row(r,"A1").old==="5/8",row(r,"A1"));
    check("F3_03",row(r,"B1").old==="9/32",row(r,"B1"));
    check("F3_04",row(r,"B2").old==="25/32",row(r,"B2"));
    check("F3_05",r.summary.old==="9/16",r.summary);
    check("F3_06",r.summary.candidate==="289/512",r.summary);
    check("F3_07",r.summary.gain===r.summary.improvement_lower&&
      r.summary.gain==="1/512"&&r.summary.accept_in_explicit_finite_model===true,r.summary);
    const ma=terminalMeasure(document.models[2].model,"A");
    const mb=terminalMeasure(document.models[2].model,"B");out.terminal_measures={A:ma,B:mb};
    check("F3_08",Object.keys(ma.histogram).length===Object.keys(mb.histogram).length&&
      Object.keys(ma.histogram).length===3&&["0","1/2","1"].every(k=>ma.histogram[k]===mb.histogram[k])&&
      ma.histogram["0"]==="1/4"&&ma.histogram["1/2"]==="1/2"&&ma.histogram["1"]==="1/4",
      {A:ma,B:mb});
    check("F3_09",ma.mean==="1/2"&&mb.mean==="1/2"&&
      r.summary.old!==ma.mean&&r.summary.candidate!==mb.mean,"same terminal mean differs from both recursive values");
    g3.complete=true;

    const g4={name:"F4_scope_rejections",complete:false};out.cases.push(g4);
    const expected=["nonnegative_Jacobian_interval","true_value_box_closed",
      "nonempty_feasible_menu","same_joint_duration_and_child_clock"];
    for(let j=0;j<4;j++){
      r=invoke(j+3);
      check("F4_0"+(j+1),r.complete===false&&r.first_error!==null&&
        r.first_error.code===expected[j],{rejection:r.first_error,
        preserved_records:r.records.length,menus:r.menu_admissions});
    }
    g4.complete=true;
    const total={states:0,actions:0,atoms:0,resources:0,backups:0,backup_returns:0};
    for(const call of out.calls){
      const r=call.result;
      total.states+=r.work.states;total.actions+=r.work.actions;total.atoms+=r.work.atoms;
      total.resources+=r.resource_component_checks;total.backups+=r.backup_attempts;
      total.backup_returns+=r.backup_returns;
    }
    need(out.cases.length===4&&out.cases.every(x=>x.complete)&&out.checks.length===28&&
      out.checks.every(x=>x.passed)&&out.calls.length===7&&out.physical_walk_edges===12,
      "whole_fixed_qualification");
    need(total.states===26&&total.actions===24&&total.atoms===35&&total.resources===62&&
      total.backups===98&&total.backup_returns===98,"predeclared_structural_work");
    out.summary={cases:4,checks:28,calls:7,completed:3,rejected:4,structural:total,
      physical_walk_edges:out.physical_walk_edges};
    out.algebra_caps=A.caps;
    out.complete=true;
  }catch(error){
    out.complete=false;out.first_error={code:typeof error.code==="string"?error.code:"unexpected_qualification",
      message:String(error.message||error)};
  }
  return out;
}
