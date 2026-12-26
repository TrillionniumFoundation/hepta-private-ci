"use strict";
// Run only after Root accepts the native record and executes the separate fixed JS oracle.
// No model, compiler, rational solver, host, or fixture execution here.
function comparePenPortfolioRowsV1(rust, oracle) {
  const work = {rows:0,field_groups:0,scalar_values:0};
  const result = {schema:"hepta.pen-portfolio.row-comparison.v1",passed:false,first_error:null,
    work,limits:{rows:40,field_groups:280,scalar_values:320},
    source_scope:"three fixed synthetic count-utility profiles; not task-quality calibration",
    physical_price:null,real_task_utility:null};
  function need(ok, name) { if(!ok) throw new Error(name); }
  function ordered(rows) {
    need(Array.isArray(rows)&&rows.length===40,"exact_forty_rows");
    const byKey=new Map();
    for(const row of rows) {
      need(row&&typeof row==="object"&&!Array.isArray(row)&&
        Object.keys(row).sort().join(",")==="action,case,complete_action_words,denominator,numerator,paid,points",
        "exact_row_fields");
      need(Number.isInteger(row.case)&&row.case>=1&&row.case<=3&&
        Array.isArray(row.points)&&row.points.length===2&&
        row.points.every(x=>Number.isInteger(x)&&x>=0&&x<=1)&&
        Number.isInteger(row.paid)&&row.paid>=0&&row.paid<4,"state_fields");
      need(row.points[0]+row.points[1]<=(row.case===1?2:1)&&
        typeof row.numerator==="string"&&/^(?:0|-?[1-9][0-9]{0,15})$/.test(row.numerator)&&
        row.denominator===(row.case===1?"256":"128")&&
        (row.action===null||(Number.isInteger(row.action)&&row.action>=0&&row.action<=3))&&
        (row.action===null)===(row.paid===3)&&
        Number.isInteger(row.complete_action_words)&&row.complete_action_words>=1&&
        row.complete_action_words<=14,"bounded_exact_value_fields");
      const key=[row.case,...row.points,row.paid].join(":");
      need(!byKey.has(key),"duplicate_state");byKey.set(key,row);
    }
    const ordered=[];
    for(let c=1;c<=3;c++)for(let a=0;a<2;a++)for(let b=0;b<2;b++)for(let p=0;p<4;p++) {
      if(a+b>(c===1?2:1))continue;
      const row=byKey.get([c,a,b,p].join(":"));need(row!==undefined,"missing_state");ordered.push(row);
    }
    return ordered;
  }
  try {
    need(rust?.schema==="hepta.pen-portfolio.dp-rows.v1"&&rust.states===40&&
      rust.complete_action_words===88&&rust.real_task_utility===null,"native_record_identity");
    need(oracle?.schema==="hepta.pen-portfolio.exact-oracle.v1"&&oracle.model_calls===0&&
      oracle.work.state_roots===40&&oracle.work.terminal_words===88&&oracle.work.assertions===15&&
      oracle.real_task_utility===null,"independent_fixed_oracle_result");
    const left=ordered(rust.rows),right=ordered(oracle.rows);
    const fields=["case","points","paid","numerator","denominator","action","complete_action_words"];
    for(let i=0;i<40;i++) {
      work.rows++;
      for(const key of fields) {
        work.field_groups++;work.scalar_values+=key==="points"?2:1;
        need(JSON.stringify(left[i][key])===JSON.stringify(right[i][key]),"row_"+i+"_"+key);
      }
    }
    need(work.rows===40&&work.field_groups===280&&work.scalar_values===320,"comparison_account");
    result.passed=true;
  } catch(error) { result.first_error={name:error.name,message:error.message}; }
  return result;
}
