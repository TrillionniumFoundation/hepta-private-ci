"use strict";
// Independent complete action-word oracle for three declared count-utility profiles.
// Reuses the fixed rational arithmetic only. No model, host, RNG, DP memo or label IO.
function runPenPortfolioExactOracleV1(makeArithmetic) {
  const R = makeArithmetic({integer_ops:200000,gcd_steps:100000,rational_ops:10000,
    comparisons:2000,input_rationals:128,states:64,actions:512,atoms:512,policies:128});
  const work = {state_roots:0,visits:0,terminal_words:0,backward_actions:0,probe_backward_actions:0,assertions:0};
  const limits = {state_roots:40,visits:4096,terminal_words:88,backward_actions:352,probe_backward_actions:12,assertions:15};
  function tick(k,n=1) {
    if (n > limits[k]-work[k]) R.fail("portfolio_oracle_cap_"+k);
    work[k]+=n;
  }
  function check(ok,name) {
    tick("assertions"); if(!ok) R.fail("portfolio_oracle_"+name);
  }
  function profile(id) {
    return {id,total:id===1?2:1,discount:id===3?R.read("1/2"):R.one,
      refineFee:id===1?R.read("1/64"):R.zero,
      emitFee:id===1?R.read("1/64"):id===3?R.one:R.zero};
  }
  function terminal(p,k) {
    const a=k[0]>0?1:0,b=k[1]>0?1:0;
    const n=p.id===1?4+a+b-4*a*b:p.id===2?4+a+2*b:(a+b>0?8:0);
    return R.Q(BigInt(n));
  }
  function words(p,k,paid,prefix,output) {
    tick("visits");
    if(prefix.length>4||output.length>14) R.fail("fixed_word_shape");
    if(paid===3) { if(output.length>=14)R.fail("fixed_outcome_cap"); output.push({k:[...k],word:[...prefix]}); return; }
    for(let c=0;c<4;c++) {
      const i=c%2;if(paid&(1<<i))continue;
      const next=[...k];let mask=paid;
      if(c<2) {
        if(k[i]===1||k[0]+k[1]===p.total)continue;
        next[i]++; 
      } else mask|=1<<i;
      prefix.push(c);words(p,next,mask,prefix,output);prefix.pop();
    }
  }
  function evaluate(p,entry,charge) {
    let y=terminal(p,entry.k);
    for(let j=entry.word.length-1;j>=0;j--) {
      if(charge) {tick("backward_actions");R.tick("actions");} else tick("probe_backward_actions");
      y=entry.word[j]<2?R.sub(R.mul(p.discount,y),p.refineFee):R.sub(y,p.emitFee);
    }
    return y;
  }
  const result=[],roots=[];
  for(let id=1;id<=3;id++) {
    const p=profile(id),rows=[];let number=0;
    for(let a=0;a<=1;a++)for(let b=0;b<=1;b++)for(let paid=0;paid<4;paid++) {
      if(a+b>p.total)continue;
      tick("state_roots");R.tick("states");
      const all=[];words(p,[a,b],paid,[],all);
      let best=null,chosen=null;
      for(const entry of all) {
        tick("terminal_words");R.tick("policies");
        const y=evaluate(p,entry,true);
        if(best===null||R.cmp(y,best)>0){best=y;chosen=entry;}
      }
      const den=64n*(1n<<BigInt(p.total));
      const product=R.I("*",best[0],den);
      if(R.I("%",product,best[1])!==0n)R.fail("dyadic_exact_export");
      rows.push({case:id,points:[a,b],paid,numerator:R.I("/",product,best[1]).toString(),
        denominator:den.toString(),action:chosen.word[0]??null,
        complete_action_words:all.length});
      number+=all.length;
      if(a===0&&b===0&&paid===0) {
        roots.push({case:id,value:R.text(best),first_action:chosen.word[0],
          selected_word:chosen.word,stops:chosen.k,all_root_words:all.length});
      }
    }
    check(number===(id===1?42:23),"all_words_"+id);
    check(rows.length===(id===1?16:12),"all_states_"+id);
    result.push(...rows);
  }
  check(roots[0].value==="317/64","interaction_root");
  check(roots[0].selected_word.join(",")==="0,2,3","interaction_choice");
  check(roots[1].value==="6"&&roots[1].first_action===1,"shared_budget_choice");
  check(roots[2].value==="3"&&roots[2].first_action===0,"global_discount_choice");
  const p=profile(1);
  check(R.text(evaluate(p,{k:[1,1],word:[0,1,2,3]},false))==="31/16","independent_greedy");
  check(R.text(evaluate(p,{k:[0,0],word:[2,3]},false))==="127/32","unrefined_baseline");
  const q=profile(3);
  check(R.text(evaluate(q,{k:[1,0],word:[0,2,3]},false))==="3","refine_before_emit");
  check(R.text(evaluate(q,{k:[1,0],word:[3,0,2]},false))==="5/2","emit_before_refine");
  check(work.state_roots===40&&work.terminal_words===88,"complete_inventory");
  return {schema:"hepta.pen-portfolio.exact-oracle.v1",numeric_scope:"fixed_exact_synthetic_profile",
    scope:"declared synthetic count utilities; no real task or physical-price claim",
    rows:result,roots,work,limits,rational_work:{...R.work},rational_limits:{...R.caps},
    physical_price:null,real_task_utility:null,model_calls:0};
}
