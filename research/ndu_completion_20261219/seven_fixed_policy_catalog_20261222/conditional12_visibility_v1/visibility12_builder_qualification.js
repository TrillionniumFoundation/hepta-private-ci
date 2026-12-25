"use strict";
// Four new table-construction cases; no real packet, feature file, or floating search.
function runVisibility12BuilderQualification(){
  const start=Date.now(),deadline=start+20000,rows=[];
  const names=["B01_observed_bit_improves_constant_tie","B02_relabel_bit_not_ID",
    "B03_empty_block_collapses_to_constant","B04_nonbinary_feature_rejected"];
  const expected=["return","return","return","visibility_binary_partition"];
  function need(ok,name){if(!ok)throw Error("visibility_builder_oracle:"+name);}
  function tables(){
    return Array.from({length:7},(_,a)=>({values:Array.from({length:2},(_,i)=>{
      if(a===0||a>=3)return [16n,-8n,8n,8n];
      const good=(a===1&&i===0)||(a===2&&i===1);
      return good?[8n,-12n,4n,4n]:[24n,-4n,12n,12n];
    }),raw:Array.from({length:2},(_,i)=>a===0||a>=3?128n:
      (a===1&&i===0)||(a===2&&i===1)?64n:192n)}));
  }
  function original(){
    const A=Array.from({length:8},()=>Array(6).fill(0n)),raw=Array.from({length:2},()=>Array(6).fill(0n));
    for(let j=0;j<4;j++)for(let k=0;k<2;k++){
      const unit=j===0?16n:8n;
      A[2*j+k][0]=k===0?-unit:unit;A[2*j+k][1]=-A[2*j+k][0];
    }
    raw[0][0]=-128n;raw[0][1]=128n;raw[1][0]=128n;raw[1][1]=-128n;
    const moments=[[64n,48n,80n,64n,64n,64n,64n],[64n,80n,48n,64n,64n,64n,64n]];
    return {population:2,contexts:2,unit_exponent:4,C:Array(7).fill(32n),A,raw,moments};
  }
  function fraction(p,n,d=1){need(p[0]===String(n)&&p[1]===String(d),"fraction");}
  function fixture(bits,w,record){
    const d=tables();record.cells=7*2*5;
    const p=buildVisibility12Problem(d,bits,bits,[0,1],4,w,record);
    verifyVisibility12ConstantCollapse(p,original(),w,record);
    return p;
  }
  const cases=[
    (w,r)=>{const p=fixture([0,1],w,r),m=8;
      need(p.C[0][0]===16n&&p.C[0][1]===8n&&p.C[1][2]===8n,"masked_primary");
      need(p.moments[0][0][0]===48n&&p.moments[0][1][0]===16n
        &&p.moments[0][0][1]===24n&&p.moments[0][1][2]===8n,"joint_same_mu_coefficients");
      const basis=[m+12,m+13,...Array.from({length:12},(_,j)=>j).filter(j=>j!==0&&j!==7).map(j=>m+j)];
      const v=checkSuppliedConditional12Basis(p,basis,w).verified;
      need(v.optimality==="exact_conditional_matrix_optimum"&&v.all_four_metrics_and_raw_MAC_feasible,"conditional_optimum");
      fraction(v.primary_objective,1,2);fraction(v.same_mu_ratio.value,1,2);
      need(original().C.every(x=>x===32n),"all_constant_columns_have_same_objective");
      return {verified:v,constant_uniform_objective:["1","1"],
        scope:"synthetic fixed tables; conditional improvement is not a claim about the actual seven columns"};},
    (w,r)=>{const p=fixture([1,0],w,r),m=8;
      const basis=[m+12,m+13,...Array.from({length:12},(_,j)=>j).filter(j=>j!==1&&j!==6).map(j=>m+j)];
      const v=checkSuppliedConditional12Basis(p,basis,w).verified;
      need(v.optimality==="exact_conditional_matrix_optimum","relabelled_optimum");
      fraction(v.primary_objective,1,2);fraction(v.same_mu_ratio.value,1,2);
      need(p.C[0][2]===8n&&p.C[1][1]===8n,"feature_assignment_is_only_partition");
      return v;},
    (w,r)=>{const p=fixture([0,0],w,r);
      need(p.C[1].every(v=>v===0n)&&p.moments.every(t=>t[1].every(v=>v===0n)),"empty_state");
      const v=checkSuppliedConditional12Basis(p,Array.from({length:12},(_,j)=>8+j),w).verified;
      need(v.optimality==="exact_conditional_matrix_optimum"&&v.no_uniform_improvement,"constant_tie");
      fraction(v.primary_objective,1);fraction(v.same_mu_ratio.value,1);return v;},
    (w,r)=>fixture([0,2],w,r)
  ];
  let first_error=null;
  for(let i=0;i<4;i++){
    const row={name:names[i],expected:expected[i],observed:null,passed:false,builder:{},integer_work:null,value:null};rows.push(row);
    try{
      const w=makeConditional12Work({},deadline);row.integer_work=w.state;
      row.value=cases[i](w,row.builder);row.observed="return";
    }catch(error){
      if(row.integer_work===null&&error&&error.work)row.integer_work=error.work;
      row.observed=error&&error.code||String(error&&error.message||error);
      row.error={message:String(error&&error.message||error)};
    }
    row.passed=row.observed===expected[i];
    if(!row.passed){first_error={name:row.name,expected:row.expected,observed:row.observed};break;}
  }
  for(let i=rows.length;i<4;i++)rows.push({name:names[i],expected:expected[i],observed:"not_run",passed:false});
  const result={schema:"hepta.visibility-conditional12.builder-qualification.v1",
    passed:first_error===null&&rows.every(r=>r.passed),first_error,cases:rows,
    expected_cases:4,expected_returns:3,expected_rejections:1,elapsed_ms:Date.now()-start,
    shared_ms:20000,real_data_reads:0,models:0,AD:0,original28_reexecuted:false};
  const text=JSON.stringify(result)+"\n";if(text.length>1048576)throw Error("builder_qualification_output_cap");
  return {result,text};
}
