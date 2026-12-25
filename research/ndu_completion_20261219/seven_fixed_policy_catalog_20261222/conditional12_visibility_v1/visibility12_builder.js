"use strict";
// Same fixed seven columns, partitioned only by a supplied public binary input bit.
function buildVisibility12Problem(decoded,pbits,cbits,ci,unitExponent,w,record={}){
  w.need(Array.isArray(pbits)&&Array.isArray(cbits),"visibility_partition_arrays");
  const P=pbits.length,K=cbits.length;
  function cells(n){record.cells=(record.cells||0)+n;w.need(record.cells<=131072,"visibility_builder_cell_cap");}
  w.need(Array.isArray(pbits)&&Array.isArray(cbits)&&P>=K&&K>=1&&P<=1078&&K<=512,"visibility_counts");
  w.need(pbits.every(x=>x===0||x===1)&&cbits.every(x=>x===0||x===1),"visibility_binary_partition");
  w.need(Array.isArray(ci)&&ci.length===K&&new Set(ci).size===K
    &&ci.every((i,k)=>Number.isSafeInteger(i)&&i>=0&&i<P&&cbits[k]===pbits[i]),"visibility_C_P_join");
  w.need(Number.isSafeInteger(unitExponent)&&unitExponent>=0&&unitExponent<=1074,"visibility_unit");
  w.need(Array.isArray(decoded)&&decoded.length===7,"visibility_seven_columns");
  w.tick("integer_ops");const unit=w.ck(1n<<BigInt(unitExponent)),rawCap=w.mul(18000n,unit);
  for(const d of decoded){
    w.need(d&&Array.isArray(d.values)&&d.values.length===P&&Array.isArray(d.raw)&&d.raw.length===P,"visibility_decoded_shape");
    for(let i=0;i<P;i++){
      const v=d.values[i];w.need(Array.isArray(v)&&v.length===4,"visibility_metric_shape");
      for(const x of [...v,d.raw[i]]){w.tick("coefficient_cells");w.ck(x,2098);}
      w.need(v[0]>0n&&v[1]<=0n&&v[2]>=0n&&v[3]>=0n&&v[3]<=unit
        &&d.raw[i]>=0n&&d.raw[i]<=rawCap,"visibility_metric_domain");
    }
    w.checkpoint();
  }
  cells(14+(4*K+14)*12+(4*K+14)+12*K+14*K);
  const C=Array.from({length:2},()=>Array(7).fill(0n));
  const A=Array.from({length:4*K},()=>Array(12).fill(0n));
  const raw=Array.from({length:K},()=>Array(12).fill(0n));
  const moments=Array.from({length:K},()=>Array.from({length:2},()=>Array(7).fill(0n)));
  const n=BigInt(K),v=BigInt(K-1);
  for(let a=0;a<7;a++)for(let i=0;i<P;i++)C[pbits[i]][a]=w.add(C[pbits[i]][a],decoded[a].values[i][0]);
  for(let r=0;r<2;r++)for(let a=0;a<7;a++){
    cells(K);
    const m=ci.map((i,k)=>cbits[k]===r?decoded[a].values[i][0]:0n),sum=m.reduce(w.add,0n);
    for(let k=0;k<K;k++)moments[k][r][a]=w.add(w.mul(v,sum),w.mul(n,m[k]));
    if(a===0)continue;
    for(let j=0;j<5;j++){
      cells(K);
      const d=ci.map((i,k)=>cbits[k]!==r?0n:w.sub(j===4?decoded[a].raw[i]:decoded[a].values[i][j],
        j===4?decoded[0].raw[i]:decoded[0].values[i][j])),sumD=d.reduce(w.add,0n);
      for(let k=0;k<K;k++){
        const value=w.add(w.mul(v,sumD),w.mul(n,d[k]));
        if(j===4)raw[k][6*r+a-1]=value;else A[j*K+k][6*r+a-1]=value;
      }
    }
    w.checkpoint();
  }
  const b=Array(4*K+14).fill(0n);
  for(let j=0;j<12;j++)A.push(Array.from({length:12},(_,k)=>k===j?-1n:0n));
  for(let r=0;r<2;r++){A.push(Array.from({length:12},(_,j)=>Math.floor(j/6)===r?1n:0n));b[4*K+12+r]=1n;}
  const problem={scope:unitExponent===1074&&P===1078&&K===512?"fixed_visibility_saved_F64":"synthetic_conditional_qualification",
    population:P,contexts:K,unit_exponent:unitExponent,C,A,b,raw,moments};
  checkConditional12Problem(problem,w);
  record.P_counts=[pbits.filter(x=>x===0).length,pbits.filter(x=>x===1).length];
  record.C_counts=[cbits.filter(x=>x===0).length,cbits.filter(x=>x===1).length];
  record.fixed_mask_in_all_metrics=true;record.complete=true;
  return problem;
}
function verifyVisibility12ConstantCollapse(p,original,w,record={}){
  const K=p.contexts;let checks=0;
  function equal(a,b){checks++;w.need(a===b,"visibility_constant_collapse");}
  w.need(original.population===p.population&&original.contexts===K&&original.unit_exponent===p.unit_exponent,"visibility_original_shape");
  for(let a=0;a<7;a++)equal(w.add(p.C[0][a],p.C[1][a]),original.C[a]);
  for(let i=0;i<4*K;i++)for(let a=0;a<6;a++)equal(w.add(p.A[i][a],p.A[i][6+a]),original.A[i][a]);
  for(let k=0;k<K;k++){
    for(let a=0;a<6;a++)equal(w.add(p.raw[k][a],p.raw[k][6+a]),original.raw[k][a]);
    for(let a=0;a<7;a++)equal(w.add(p.moments[k][0][a],p.moments[k][1][a]),original.moments[k][a]);
  }
  w.checkpoint();record.constant_collapse_checks=checks;record.constant_collapse_verified=true;
}
