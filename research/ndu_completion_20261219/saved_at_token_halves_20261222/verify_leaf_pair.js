function verifyAtCatalogByLeafPair(result,originalLaws,rewardStudy){
  "use strict";
  const D=1n<<208n,COST_DELTA=4928n,need=(x,k)=>{if(!x)throw Error(k);};
  const tally={rows:0,all_leaf_checks:0,pair_checks:0,unchanged_checks:0,cost_identities:0,ordering_checks:0};
  function H(s){need(typeof s==="string"&&/^0x[0-9a-f]+$/.test(s),"hex");return BigInt(s);}
  const frac=r=>[BigInt(r.n),BigInt(r.d)];
  const le=(a,b)=>a[0]*b[1]<=b[0]*a[1],lt=(a,b)=>a[0]*b[1]<b[0]*a[1];
  function reduce(n,d){let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return {n:String(n/a),d:String(d/a)};}
  need(result.passed===true&&result.catalog.length===9&&result.new_law_tables.length===18,"complete_result");
  const bucketFacts=[];
  for(let ctx=0;ctx<2;ctx++){
    const old=originalLaws[ctx].law.leaves.map(l=>H(l.numerator_hex)),score=rewardStudy.groups[2+ctx].result.leaves;
    let expectedOldCost=0n;for(let k=0;k<320;k++)expectedOldCost+=old[k]*BigInt(score[k].observed_linear_mac);
    const facts=[0,1].map(b=>{let prefix=0n,ti=0n;for(let i=0;i<10;i++)for(let j=5*b;j<5*b+5;j++){const k=10+10*i+j;prefix+=old[k]+old[k+100];ti+=old[k+100];}return {bucket:b===0?"j<5":"j>=5",T_prefix_mass:reduce(prefix,D),original_TI_mass:reduce(ti,D),conditional_TI_given_bucket_T:reduce(ti,prefix)};});
    bucketFacts.push({index:ctx,identity:originalLaws[ctx].identity,buckets:facts});
    for(const row of result.new_law_tables.filter(r=>r.index===ctx)){
      tally.rows++;const ns=row.complete_leaf_mass_numerators_hex.map(H);
      let cost=0n,deltaTIMass=0n,total=0n;
      for(let k=0;k<320;k++){tally.all_leaf_checks++;total+=ns[k];cost+=ns[k]*BigInt(score[k].observed_linear_mac);
        if(k<10||k>=210){need(ns[k]===old[k],"unchanged_leaf");tally.unchanged_checks++;}}
      for(let i=0;i<10;i++)for(let j=0;j<10;j++){
        tally.pair_checks++;const k=10+10*i+j,mode=row.table[j<5?0:1],pair=old[k]+old[k+100];
        const e=mode==="Emit"?pair:mode==="continue_I"?0n:old[k],v=mode==="Emit"?0n:mode==="continue_I"?pair:old[k+100];
        need(ns[k]===e&&ns[k+100]===v,"independent_pair_mass_formula");
        deltaTIMass+=v-old[k+100];
      }
      need(total===D&&cost-expectedOldCost===COST_DELTA*deltaTIMass,"cost_4928_times_TI_mass");tally.cost_identities++;
    }
  }
  const best=result.catalog[0],bh=frac(best.uniform_root_moment.hi);
  for(let k=1;k<9;k++){need(lt(bh,frac(result.catalog[k].uniform_root_moment.lo)),"strict_M_minimum_Emit_Emit");tally.ordering_checks++;}
  need(result.comparisons.filter(c=>c.comparator==="initial_baseline"&&c.all_four_hard_nonpositive&&c.raw_linear_MAC_nonpositive).map(c=>c.column).join(",")==="0,1,2,3,4,5","baseline_feasible_columns");
  need(result.comparisons.filter(c=>c.comparator==="mean600"&&c.all_four_hard_nonpositive&&c.raw_linear_MAC_nonpositive).map(c=>c.column).join(",")==="4","mean_comparator_feasible_column");
  const m4=result.comparisons.find(c=>c.comparator==="mean600"&&c.column===4);
  for(const s of Object.values(m4.supports))need(s.lo.n==="0"&&s.hi.n==="0","unchanged_all_gates_zero");
  need(tally.rows===18&&tally.all_leaf_checks===5760&&tally.pair_checks===1800&&tally.unchanged_checks===2160&&tally.cost_identities===18&&tally.ordering_checks===8,"bounded_complete_counts");
  return {schema:"hepta.saved-at-token-halves.independent-pair-check.v1",passed:true,tally,
    comparison:"merge original T/TI pair rather than re-multiply node counts",bucketFacts,
    strictly_smallest_uniform_M_column:0,baseline_feasible_columns:[0,1,2,3,4,5],
    mean_feasible_columns:[4],new_model:0,new_exp:0,new_log:0};
}
