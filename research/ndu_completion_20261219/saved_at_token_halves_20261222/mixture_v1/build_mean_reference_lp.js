function buildMeanReferenceLP(catalog) {
  "use strict";
  const need=(b,k)=>{if(!b)throw Error(k);};
  const work={rational_operations:0,gcd_steps:0,rows:0},caps={rational_operations:20000,gcd_steps:1000000,rows:32};
  function step(k){need(++work[k]<=caps[k],"build_cap:"+k);}
  function integer(n){need(typeof n==="bigint"&&(n<0n?-n:n).toString(2).length<=16384,"build_integer_bits");return n;}
  function gcd(a,b){a=a<0n?-a:a;while(b){step("gcd_steps");[a,b]=[b,a%b];}return a;}
  function R(n,d=1n){step("rational_operations");integer(n);integer(d);need(d>0n,"positive_denominator");const g=gcd(n,d);return [n/g,d/g];}
  const read=o=>{need(o&&/^-?(0|[1-9][0-9]*)$/.test(o.n)&&/^[1-9][0-9]*$/.test(o.d),"fraction");return R(BigInt(o.n),BigInt(o.d));};
  const add=(a,b)=>R(integer(a[0]*b[1]+b[0]*a[1]),integer(a[1]*b[1]));
  const sub=(a,b)=>R(integer(a[0]*b[1]-b[0]*a[1]),integer(a[1]*b[1]));
  const mul=(a,b)=>R(integer(a[0]*b[0]),integer(a[1]*b[1]));
  const json=a=>({n:a[0].toString(),d:a[1].toString()});
  const fold=(xs,ws)=>add(mul(xs[0],ws[0]),mul(xs[1],ws[1]));
  function ints(rs){
    let scale=1n;for(const r of rs)scale=integer(scale/gcd(scale,r[1])*r[1]);
    const nums=rs.map(r=>integer(r[0]*(scale/r[1])));
    need(scale.toString(2).length<=1024&&nums.every(n=>(n<0n?-n:n).toString(2).length<=1024),"coefficient_1024_bit_profile");
    return {values:nums.map(String),scale:String(scale)};
  }
  need(catalog.schema==="hepta.saved-at-token-halves.catalog.v1"&&catalog.passed===true&&catalog.completed===true&&catalog.first_error===null,"accepted_catalog");
  need(catalog.catalog.length===9&&catalog.comparisons.length===18&&catalog.contexts.length===2,"catalog_shape");
  const ids=[1059,205],cols=[1,7,3,5],variables=["Emit_low","continue_I_low","Emit_high","continue_I_high"];
  const zero=R(0n),one=R(1n),metrics=["negative_quality","pixel","normalized_linear_mac","raw_linear_mac"];
  const base=catalog.catalog[4];
  need(base.column===4&&base.table.join(",")==="original_at,original_at","reference_original_at");
  const coefficientByContext=ids.map((id,context)=>{
    need(base.contexts[context].identity===id,"context_order");
    return cols.map(column=>{
      const cell=catalog.catalog[column],v=cell.contexts[context],ref=base.contexts[context];
      need(cell.column===column&&v.identity===id,"column_context_join");
      const moment=[read(v.correlated_delta_vs_mean.lo),read(v.correlated_delta_vs_mean.hi)];
      need(moment[0][0]*moment[1][1]<=moment[1][0]*moment[0][1],"moment_order");
      const result={moment};
      for(const metric of metrics){const x=sub(read(v.scores[metric]),read(ref.scores[metric]));result[metric]=[x,x];}
      return result;
    });
  });
  const weights=[[R(513n,1024n),R(511n,1024n)],[R(511n,1024n),R(513n,1024n)]];
  const build=(side)=>{
    const rows=[];
    for(let k=0;k<4;k++){const a=[zero,zero,zero,zero];a[k]=R(-1n);rows.push({name:"nonnegative/"+variables[k],a,b:zero});}
    rows.push({name:"simplex/low",a:[one,one,zero,zero],b:one});
    rows.push({name:"simplex/high",a:[zero,zero,one,one],b:one});
    for(const metric of ["moment",...metrics])for(let vertex=0;vertex<2;vertex++){
      rows.push({name:metric+"/vertex/"+ids[vertex],a:cols.map((_,j)=>fold(coefficientByContext.map(c=>c[j][metric][side]),weights[vertex])),b:zero});
    }
    const objective=cols.map((_,j)=>fold(coefficientByContext.map(c=>c[j].moment[side]),[R(1n,2n),R(1n,2n)]));
    const goal=ints(objective);
    const projected=rows.map(row=>{step("rows");const q=ints([...row.a,row.b]);return {name:row.name,a:q.values.slice(0,4),b:q.values[4],scale:q.scale};});
    need(projected.length===16,"fixed_16_rows");
    return {side:side===0?"lower_relaxation":"upper_inner",variables,rows:projected,
      goal:{a:goal.values,scale:goal.scale},
      objective:"uniform P2 root moment difference versus original mean; no log"};
  };
  const lower=build(0),upper=build(1);
  for(let k=0;k<16;k++)if(!lower.rows[k].name.startsWith("moment/"))need(JSON.stringify(lower.rows[k])===JSON.stringify(upper.rows[k]),"all_nonmoment_rows_exact");
  const exactContext=coefficientByContext.map((c,i)=>({identity:ids[i],coefficients:c.map((s,j)=>({column:cols[j],variable:variables[j],...Object.fromEntries(Object.entries(s).map(([k,v])=>[k,{lo:json(v[0]),hi:json(v[1])}]))}))}));
  return {schema:"hepta.saved-at-token-halves.mean-reference-lp-input.v1",variables,baseline_column:4,
    referenced_extreme_columns:cols,coefficientByContext:exactContext,
    lower,upper,work,caps,coordinate_bounds:"x>=0; x0+x1<=1; x2+x3<=1",
    root_marginals:["[x0,1-x0-x1,x1]","[x2,1-x2-x3,x3]"],selector_coin_cost:null,
    model:0,exp:0,log:0,full_P1078_C512:false};
}
