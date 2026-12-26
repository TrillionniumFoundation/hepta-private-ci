"use strict";

function runCrediblePortfolioFixed(rule, fixtures, binding) {
  const records=[];
  let started=0,returned=0,checks=0,complete=0,rejected=0,first_error=null;
  function need(ok,msg){if(!ok)throw new Error(msg);}
  function at(o,path){
    for(const key of path.split(".")){
      need(o!==null&&typeof o==="object"&&Object.prototype.hasOwnProperty.call(o,key),"missing_expected_path:"+path);
      o=o[key];
    }
    return o;
  }
  try {
    need(typeof rule==="function","rule_function");
    need(binding&&binding.run_key==="credible_policy_fixed16_v1","binding_run_key");
    need(binding.core_sha256==="a10e34b2b316509adbc8f2da4b0784a052edbdf74a88f5759fd3c331603ffb36","binding_core");
    need(binding.fixtures_sha256==="850d10c7a4d9354e8195f7f33f423e8938446a5980e311257eb8c89e7e054bde","binding_fixtures");
    need(fixtures&&fixtures.schema==="hepta.credible-policy-rule.fixed-fixtures.v1","fixture_schema");
    need(fixtures.cases.length===16&&fixtures.fixed.calls===16&&fixtures.fixed.checks===111,"fixed_counts");
    need(fixtures.fixed.complete===12&&fixtures.fixed.rejected===4,"fixed_verdict_counts");
    need(new Set(fixtures.cases.map(c=>c.id)).size===16,"unique_fixed_ids");
    for(const c of fixtures.cases){
      started++;
      const actual=rule(JSON.stringify(c.input));returned++;
      const rec={id:c.id,actual,completed_checks:0};
      records.push(rec);
      for(const [path,want] of Object.entries(c.expected)){
        need(JSON.stringify(at(actual,path))===JSON.stringify(want),"expected:"+c.id+":"+path);
        checks++;rec.completed_checks++;
      }
      if(actual.complete===true)complete++;else rejected++;
    }
    need(started===16&&returned===16&&checks===111&&complete===12&&rejected===4,"complete_fixed_counts");
  } catch(e) {first_error={message:String(e&&e.message||e)};}
  return {
    schema:"hepta.credible-policy-rule.fixed-result.v1",
    complete:first_error===null,first_error,binding,started,returned,checks,
    completed_rule_calls:complete,rejected_rule_calls:rejected,records,
    scope:{synthetic_hand_fixtures_only:true,scientific_data_reads:0,model_or_fit_calls:0,
      old_oracle_calls:0,random_draws:0,H_host_Rust_HIA:0,
      generalization_of_any_existing_policy:false}
  };
}
