"use strict";
function runFixedRecursiveTraining(api, fixturesText) {
 const work={calls_started:0,calls_returned:0,checks:0,comparison_nodes:0,
  completed_cases:0,specified_rejects:0,accepted_updates:0,precompletion_serialized_characters:0};
 const out={schema:"hepta.recursive-training.fixed-result.v1",complete:false,passed:false,
  first_error:null,work,records:[],aggregate_core_work:{},actual_scope:"Pure finite rational qualification only; no real task or continuous solver."};
 function need(ok,s){if(!ok)throw Error(s);}
 function same(a,b,depth=0){
  work.comparison_nodes++;need(work.comparison_nodes<=50000&&depth<=16,"comparison_budget");
  if(a===null||b===null)return a===b;
  if(typeof a!==typeof b)return false;
  if(typeof a!=="object")return a===b;
  if(Array.isArray(a)!==Array.isArray(b))return false;
  if(Array.isArray(a)){
   need(a.length<=256&&b.length<=256,"array_compare_cap");
   if(a.length!==b.length)return false;
   for(let i=0;i<a.length;i++)if(!same(a[i],b[i],depth+1))return false;
   return true;
  }
  const ka=Object.keys(a).sort(),kb=Object.keys(b).sort();
  need(ka.length<=64&&kb.length<=64,"object_compare_cap");
  if(ka.length!==kb.length)return false;
  for(let i=0;i<ka.length;i++)if(ka[i]!==kb[i]||!same(a[ka[i]],b[kb[i]],depth+1))return false;
  return true;
 }
 function at(obj,path){
  need(typeof path==="string"&&path.length<=128,"check_path_cap");
  const ps=path.split(".");need(ps.length<=8,"check_path_depth");
  let v=obj;
  for(const p of ps){need(/^[A-Za-z_0-9]+$/.test(p)&&v!==null&&typeof v==="object"&&Object.prototype.hasOwnProperty.call(v,p),"check_path_missing");v=v[p];}
  return v;
 }
 try{
  need(typeof api==="function","api");
  need(typeof fixturesText==="string"&&fixturesText.length<=65536,"fixtures_text_cap");
  const f=JSON.parse(fixturesText);
  need(f&&f.schema==="hepta.recursive-training.fixtures.v1"&&f.expected_invocations===5&&f.expected_checks===43,"fixtures_schema");
  need(Array.isArray(f.cases)&&f.cases.length===5,"five_cases");
  for(let i=0;i<5;i++){
   const c=f.cases[i];need(c.id==="F"+(i+1)&&typeof c.input_text==="string"&&c.input_text.length<=4096,"fixed_case");
   need(Array.isArray(c.checks)&&c.checks.length<=16,"checks_per_case");
   const rec={id:c.id,input_text:c.input_text,returned:false,result:null,checks:[]};
   out.records.push(rec);work.calls_started++;
   const r=api(c.input_text);
   work.calls_returned++;rec.returned=true;rec.result=r;
   need(r&&r.schema==="hepta.recursive-training.result.v1"&&r.case_id===c.id,"result_identity");
   const serialized=JSON.stringify(r);need(serialized.length<=131072,"per_result_character_cap");
   if(r.complete)work.completed_cases++;else work.specified_rejects++;
   if(r.accepted)work.accepted_updates++;
   const keys=Object.keys(r.work);need(keys.length<=32,"work_field_cap");
   for(const k of keys){
    const v=r.work[k];need(Number.isSafeInteger(v)&&v>=0,"integer_work");
    if(k==="max_bits")out.aggregate_core_work[k]=Math.max(out.aggregate_core_work[k]||0,v);
    else out.aggregate_core_work[k]=(out.aggregate_core_work[k]||0)+v;
   }
   for(const check of c.checks){
    need(work.checks<43,"fixed_check_cap");work.checks++;
    const actual=at(r,check.path),pass=same(actual,check.equals);
    rec.checks.push({path:check.path,pass,actual,expected:check.equals});
    need(pass,"check_"+c.id+"_"+check.path);
   }
  }
  need(work.calls_started===5&&work.calls_returned===5&&work.checks===43,"fixed_call_check_totals");
  need(work.completed_cases===3&&work.specified_rejects===2&&work.accepted_updates===1,"fixed_dispositions");
  const sw=out.aggregate_core_work;
  need(sw.programs===9&&sw.state_events===54&&sw.refines===6&&sw.emits===12&&
   sw.terminal_atoms===36&&sw.risk_terms===72&&sw.capital_checks===72&&sw.phi_calls===48&&
   sw.critic_updates===6&&sw.actor_updates===2&&sw.bound_rows===4,"fixed_structural_totals");
  work.precompletion_serialized_characters=JSON.stringify(out).length;
  need(work.precompletion_serialized_characters<=524288,"all_result_character_cap");
  out.complete=true;out.passed=true;
 }catch(e){
  out.complete=false;out.passed=false;
  if(out.first_error===null)out.first_error={type:e&&e.name?e.name:"Error",message:String(e&&e.message?e.message:e)};
 }
 return out;
}
