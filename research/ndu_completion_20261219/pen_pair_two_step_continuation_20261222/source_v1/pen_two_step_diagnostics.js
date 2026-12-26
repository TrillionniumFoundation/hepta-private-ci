"use strict";
// Fixed source-only diagnostic; t=1/2 is a rational witness, not exp(-5/2).
function runPenTwoStepDiagnosticsV1() {
  const R=makeNduRationalV1({integer_ops:120000,gcd_steps:60000,rational_ops:12000,
    comparisons:12000,input_rationals:2048,states:64,actions:128,atoms:256,
    neural_units:0,q32_products:0,policies:16});
  const K=makePenTwoStepJointV1(R);
  const result={schema:"hepta.pen-two-step-joint-diagnostics.v1",complete:false,
    first_error:null,cases:[],api:[],checks:0,actual_PEN:false,physical_price:null};
  const atoms=["1/4","1/2","1/2","1"],good=["1","0","0","0"],bad=["0","0","0","1"];
  function check(row,name,ok,observed){
    row.checks.push({name,passed:!!ok,observed});result.checks++;
    if(!ok)R.fail("assertion_"+name);
  }
  function call(name,input,expectedError=null){
    const row=K.invoke(name,input);result.api.push(row);
    if(expectedError!==null){
      if(row.complete||row.first_error!==expectedError)R.fail("unexpected_rejection_"+name);
      return row;
    }
    if(!row.complete||row.first_error!==null)R.fail("unexpected_API_failure_"+name);
    return row.value;
  }
  function addCase(name){const c={name,checks:[],passed:false};result.cases.push(c);return c;}
  try{
    let c=addCase("F1_joint_coherence");
    const inv=call("triple",{t:"1/2",left:"1/2",right:"1/2",moment:"5/8"});
    check(c,"F1_01",JSON.stringify(inv.cells)==='["1/2","0","0","1/2"]',inv);
    const rejected=call("triple",{t:"1/2",left:"0",right:"0",moment:"1/2"},
      "incompatible_joint_triple");
    check(c,"F1_02",!rejected.complete,rejected.first_error);
    const anti=call("metrics",{cells:["0","1/2","1/2","0"],atoms});
    const corr=call("metrics",{cells:["1/2","0","0","1/2"],atoms});
    check(c,"F1_03",anti.left_error===corr.left_error&&anti.right_error===corr.right_error
      &&anti.left_error==="1/2",{anti,corr});
    const dm=R.sub(R.read(corr.moment),R.read(anti.moment));
    check(c,"F1_04",R.text(dm)==="1/8",R.text(dm));c.passed=true;

    c=addCase("F2_same_root_terminal_scores_different_continuation");
    const events=[{key:"z0",probability:"1/2",choices:[good,bad]},
      {key:"z1",probability:"1/2",choices:[bad,good]}];
    const dyn=call("fold",{events,policy:{z0:0,z1:1},atoms});
    const fixed0=call("fold",{events,policy:{z0:0,z1:0},atoms});
    const fixed1=call("fold",{events,policy:{z0:1,z1:1},atoms});
    const hidden=call("fold",{events:[{key:"same",probability:"1",
      choices:[["1/2","0","0","1/2"],["1/2","0","0","1/2"]]}],
      policy:{same:0},atoms});
    check(c,"F2_01",dyn.moment==="1/4"&&dyn.left_error==="0"&&dyn.right_error==="0",dyn);
    check(c,"F2_02",fixed0.moment==="5/8",fixed0);
    check(c,"F2_03",JSON.stringify(fixed0)===JSON.stringify(fixed1),fixed1);
    check(c,"F2_04",JSON.stringify(hidden)===JSON.stringify(fixed0),hidden);
    check(c,"F2_05",R.text(R.sub(R.read(hidden.moment),R.read(dyn.moment)))==="3/8",
      R.text(R.sub(R.read(hidden.moment),R.read(dyn.moment))));c.passed=true;

    c=addCase("F3_completion_output_joint_law");
    const correlated=call("joint",{atoms,events:[
      {probability:"1/2",cell:0,factor:"1"},{probability:"1/2",cell:3,factor:"2"}]});
    const independent=call("joint",{atoms,events:[
      {probability:"1/4",cell:0,factor:"1"},{probability:"1/4",cell:0,factor:"2"},
      {probability:"1/4",cell:3,factor:"1"},{probability:"1/4",cell:3,factor:"2"}]});
    const opposite=call("joint",{atoms,events:[
      {probability:"1/2",cell:0,factor:"2"},{probability:"1/2",cell:3,factor:"1"}]});
    check(c,"F3_01",correlated.multiplied_moment==="9/8",correlated.multiplied_moment);
    check(c,"F3_02",independent.multiplied_moment==="15/16",independent.multiplied_moment);
    check(c,"F3_03",opposite.multiplied_moment==="3/4",opposite.multiplied_moment);
    check(c,"F3_04",[correlated,independent,opposite].every(x=>x.moment==="5/8"
      &&x.factor_mean==="3/2"&&x.left_error==="1/2"&&x.right_error==="1/2"),
      [correlated,independent,opposite]);c.passed=true;

    c=addCase("F4_computational_and_reachable_suffix");
    const need=[4,0,48,96,96,48,48,48,48,960,48,48,48,2,192];
    const q={position:"64",endpoint:"66",paid_mask:0,model_remaining:need,
      control_remaining:[192,384,1536,16],control_charge:[192,384,1536,16],
      clock:["1","2","3"]};
    const right=call("admit",q),left=call("admit",{...q,endpoint:"84"});
    check(c,"F4_01",right.endpoint==="66"&&right.latest_finish==="3",right);
    check(c,"F4_02",left.endpoint==="84"&&JSON.stringify(left.model_upper_reservation)
      ===JSON.stringify(need),left);
    for(const [name,input,error] of [
      ["F4_03",{...q,endpoint:"48"},"unreachable_suffix"],
      ["F4_04",{...q,paid_mask:1},"post_emit_not_ready"],
      ["F4_05",{...q,model_remaining:need.map((x,i)=>i===9?959:x)},"model_reserve"],
      ["F4_06",{...q,clock:["1","2","2"]},"clock_reserve"],
      ["F4_07",{...q,control_remaining:[191,384,1536,16]},"program_reserve"]]){
      const r=call("admit",input,error);check(c,name,!r.complete,r.first_error);
    }c.passed=true;

    c=addCase("F5_root_mu_not_rectangular");
    const eps=R.read("1/512"),base=R.div(R.sub(R.one,eps),R.Q(4n));
    const vertices=[];let rootSup=R.zero,aSup=R.zero,bSup=R.zero;
    for(let k=0;k<4;k++){
      const w=[];for(let i=0;i<4;i++){R.tick("atoms");w.push(i===k?R.add(base,eps):base);}
      const root=R.add(w[1],w[3]),aa=R.div(w[1],R.add(w[0],w[1])),
        bb=R.div(w[3],R.add(w[2],w[3]));
      if(R.cmp(root,rootSup)>0)rootSup=root;
      if(R.cmp(aa,aSup)>0)aSup=aa;if(R.cmp(bb,bSup)>0)bSup=bb;
      vertices.push({weights:w,root,aa,bb});
    }
    check(c,"F5_01",vertices.every(v=>R.cmp(R.sum(v.weights),R.one)===0),
      vertices.map(v=>v.weights.map(R.text)));
    check(c,"F5_02",R.text(rootSup)==="513/1024",R.text(rootSup));
    check(c,"F5_03",R.text(aSup)==="515/1026"&&R.text(bSup)==="515/1026",
      [R.text(aSup),R.text(bSup)]);
    const excess=R.sub(aSup,rootSup);
    check(c,"F5_04",R.text(excess)==="511/525312",R.text(excess));
    check(c,"F5_05",!vertices.some(v=>R.cmp(v.aa,aSup)===0&&R.cmp(v.bb,bSup)===0),
      vertices.map(v=>({A:R.text(v.aa),B:R.text(v.bb)})));c.passed=true;

    if(result.cases.length!==5||result.checks!==25||result.api.length!==18
      ||K.work.calls!==18||K.work.returned!==12||K.work.rejected!==6
      ||K.work.cell_rows!==16||K.work.observation_rows!==7||K.work.joint_atoms!==8
      ||K.work.model_vector_words!==75||K.work.control_vector_words!==32)
      R.fail("fixed_structural_counts");
    result.reference_work={...K.work};result.arithmetic_work={...R.work};
    result.caps={reference:{...K.limits},arithmetic:{...R.caps},integer_bits:4096};
    result.complete=true;
  }catch(e){
    result.complete=false;result.first_error=String(e.code||e.message);
    result.reference_work={...K.work};result.arithmetic_work={...R.work};
  }
  return result;
}
