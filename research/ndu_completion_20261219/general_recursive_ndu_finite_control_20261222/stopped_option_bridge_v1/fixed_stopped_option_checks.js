"use strict";
// Fixed closed cases only. Root executes once after immutable-source review.
function runStoppedOptionBridgeV1(makeArithmetic,makeFinite,makeAlgebra) {
  const arithmeticCaps={integer_ops:200000,gcd_steps:100000,rational_ops:30000,
    comparisons:10000,input_rationals:1024,states:0,actions:0,atoms:0,
    neural_units:0,q32_products:0,policies:0};
  const stepCaps={integer_ops:20000,gcd_steps:10000,rational_ops:3000,
    comparisons:1000,input_rationals:512,states:0,actions:1,atoms:2,
    neural_units:0,q32_products:0,policies:0};
  const partial={fixtures:[],checks:[],finite_calls:[],designated_rejections:[]};
  let q=null,al=null,phase="dependency_binding";
  try {
    if(typeof makeArithmetic!=="function"||typeof makeFinite!=="function"||
       typeof makeAlgebra!=="function")throw Object.assign(new Error("dependency_type"),{code:"dependency_type"});
    q=makeArithmetic(arithmeticCaps);al=makeAlgebra(q);
    const finite=makeFinite(makeArithmetic);
    const {zero:Z,one:O,read:R,text:T,add,sub,mul,div,cmp,Q,sum}=q;
    const half=R("1/2"),quarter=R("1/4"),two=R("2"),three=R("3");
    const ps=[half,half],eq=(x,y)=>cmp(x,y)===0;
    function check(id,actual,expected) {
      al.tick("checks");
      const passed=JSON.stringify(actual)===JSON.stringify(expected);
      partial.checks.push({id,actual,expected,passed});
      if(!passed)q.fail("assertion_"+id);
    }
    function cq(id,actual,expected){check(id,T(actual),expected);}
    function rejected(id,f,expected) {
      let code=null;try{f();}catch(e){code=typeof e.code==="string"?e.code:"unexpected_exception";}
      al.tick("designated_rejections");
      partial.designated_rejections.push({id,actual:code,expected});
      if(code!==expected)q.fail("rejection_contract_"+id);
      return code;
    }
    function atom(p,y,discount,instant,cost) {
      return {p:T(p),m:"0",r:T(instant),beta:T(sub(O,discount)),gamma:"0",
        relu:[],cost_units:cost,y:T(y)};
    }
    function step(id,atoms,budget,expectedStatus) {
      al.tick("finite_api");
      const request={operation:"step",payload:{bounds:["0","4"],budget_units:budget,
        action:{id,kind:"emit",h:"1",noise_dimension:0,variance_floor:"0",
          require_full_span:false,atoms}}};
      const record={id,request,response:null};partial.finite_calls.push(record);
      record.response=finite.execute(request,stepCaps);
      if(record.response.status!==expectedStatus)q.fail("finite_status_"+id);
      if(expectedStatus==="rejected"){
        al.tick("designated_rejections");
        partial.designated_rejections.push({id,actual:record.response.first_error,expected:"pathwise_budget"});
        if(record.response.first_error!=="pathwise_budget")q.fail("finite_rejection_"+id);
      }
      return record.response;
    }

    phase="F1_first_passage_duration";
    const d2=al.discount(2),d1=al.discount(1),d3=al.discount(3);
    const expectedD=al.expectation([O],[two]);
    const expectedR=al.expectation(ps,[O,three]);
    const valueD=al.affine(Z,2,O);
    const branchR=[al.affine(Z,1,O),al.affine(Z,3,O)];
    const valueR=al.expectation(ps,branchR);
    const averageDurationWrong=al.affine(Z,2,O);
    const meanDiscountR=al.expectation(ps,[d1,d3]);
    const fixed=al.branch(Z,Z,two,two,three,two);
    const long=al.branch(Z,Z,three,three,three,two);
    const aD=[atom(O,Z,d2,sub(O,d2),8)];
    const aR=[atom(half,Z,d1,sub(O,d1),4),atom(half,Z,d3,sub(O,d3),12)];
    const fd=step("F1_D",aD,12,"complete"),fr=step("F1_R",aR,12,"complete");
    const bad=step("F1_R_path_cap",aR,8,"rejected");
    cq("F1_01",expectedD,"2");cq("F1_02",expectedR,"2");
    cq("F1_03",valueD,"3/4");cq("F1_04",valueR,"11/16");
    cq("F1_05",sub(valueD,valueR),"1/16");cq("F1_06",averageDurationWrong,"3/4");
    cq("F1_07",d2,"1/4");cq("F1_08",meanDiscountR,"5/16");
    cq("F1_09",expectedR,"2");check("F1_10",fixed.feasible,true);
    check("F1_11",long.feasible,false);
    check("F1_12",fd.result.value,"3/4");check("F1_13",fr.result.value,"11/16");
    check("F1_14",fd.result.physical_expected_cost,"8");
    check("F1_15",fr.result.physical_expected_cost,"8");
    check("F1_16",bad.first_error,"pathwise_budget");
    partial.fixtures.push({id:"F1",scope:"hidden-threshold continuous clock, integrated affine driver",
      same_endpoint:{terminal:"0",reset:"same_cache"},
      duration_D:"2",duration_R:["1","3"],probability_R:["1/2","1/2"],
      mean_duration:T(expectedD),mean_cost:T(expectedR),D:T(valueD),R:T(valueR),
      average_duration_substitution:T(averageDurationWrong),positive_long_branch_rejected:true,
      resource_units:"step cost_units are quarters of declared toy resource"});

    phase="F2_information_timing";
    const phi0=al.quadratic(Z,half),phi1=al.quadratic(O,half);
    const terminalMean=al.expectation(ps,[Z,O]);
    const early=al.expectation(ps,[phi0,phi1]),late=al.quadratic(terminalMean,half);
    const c0=al.expectation(ps,[phi0,phi0]),c1=al.expectation(ps,[phi1,phi1]);
