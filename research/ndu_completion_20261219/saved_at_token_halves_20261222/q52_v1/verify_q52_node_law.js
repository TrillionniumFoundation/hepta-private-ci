function verifyQ52AtNodeLaw(originalLaws,quantizedPoint,leafResult){
  "use strict";const Q=1n<<52n,D=1n<<208n,need=(b,k)=>{if(!b)throw Error(k);};
  const k=BigInt(quantizedPoint.continue_I_count);
  need(quantizedPoint.validated===true&&leafResult.passed===true&&BigInt(quantizedPoint.grid)===Q&&0n<k&&k<Q,"accepted_q52");
  const result={schema:"hepta.saved-at-token-halves.q52-node-law.v1",passed:false,contexts:[],work:{nodes:0,at_replacements:0,leaf_checks:0,ticket_boundary_checks:0},physical_overhead:null};
  const key=p=>p.join(",");
  for(let ctx=0;ctx<2;ctx++){
    const old=originalLaws[ctx],mixed=leafResult.contexts[ctx],nodes=new Map();
    const at=[];
    need(old.policy==="mean600"&&old.index===ctx&&mixed.index===ctx&&old.identity===mixed.identity,"same_context");
    need(BigInt(mixed.mass_denominator_hex)===D*Q,"root_mixture_denominator");
    for(const row of old.law.nodes){
      result.work.nodes++;let counts=row.counts.map(BigInt);
      if(row.prefix.length===3&&row.prefix[1]===1){
        const j=row.prefix[2];counts=j<5?[Q-k,0n,k]:[Q,0n,0n];result.work.at_replacements++;
        need(counts[1]===0n&&counts[0]+counts[2]===Q,"legal_count_partition");
        at.push({prefix:row.prefix,counts:counts.map(String)});
      }
      nodes.set(key(row.prefix),counts);
    }
    let total=0n;const ns=[];
    for(let j=0;j<320;j++){
      result.work.leaf_checks++;const leaf=old.law.leaves[j];let mass=1n;
      for(let d=0;d<leaf.choices.length;d++){const counts=nodes.get(key(leaf.choices.slice(0,d)));need(counts!==undefined,"complete_prefix");mass*=counts[leaf.choices[d]];}
      mass<<=BigInt(52*(4-leaf.choices.length));
      const fromRoot=BigInt(mixed.complete_leaf_mass_numerators_hex[j]);need(fromRoot%Q===0n&&mass===fromRoot/Q,"conditional_count_equals_root_mixture_mass");
      ns.push("0x"+mass.toString(16));total+=mass;
    }
    need(total===D,"Q52_four_level_normalized");
    result.contexts.push({index:ctx,identity:old.identity,mass_denominator_hex:"0x"+D.toString(16),source_law_sha256:mixed.source_law_sha256,
      inherited_nodes:41,replacement_at_nodes:at,complete_leaf_mass_numerators_hex:ns,maximum_internal_tickets:4,
      root_control_coin_consumed:0,root_model_selector:"original fixed mean-only root counts",physical_sampling_executed:false});
  }
  const tests=[];
  for(let j=0;j<10;j++)for(const ticket of [0n,Q-k-1n,Q-k,Q-1n]){
    result.work.ticket_boundary_checks++;const expected=j>=5||ticket<Q-k?0:2;
    const counts=j<5?[Q-k,0n,k]:[Q,0n,0n];let cumulative=0n,selected=null;
    for(let a=0;a<3;a++){cumulative+=counts[a];if(ticket<cumulative){selected=a;break;}}
    need(selected===expected&&selected!==1&&counts[selected]>0n,"fixed_ticket_interval");
    tests.push({j,ticket:String(ticket),selected});
  }
  need(result.work.nodes===282&&result.work.at_replacements===200&&result.work.leaf_checks===640&&result.work.ticket_boundary_checks===40,"fixed_work_counts");
  result.passed=true;result.ticket_boundary_cases=tests;return result;
}
