function solveMeanReferenceFourDimensionalLP(input){
  "use strict";
  const caps={primal_bases:3640,dual_bases:3640,determinants:40000,bareiss_updates:600000,row_evaluations:60000,integer_checks:4000000,gcd_steps:1000000};
  const work=Object.fromEntries(Object.keys(caps).map(k=>[k,0]));
  const out={schema:"hepta.saved-at-token-halves.mean-reference-lp-solve.v1",passed:false,first_error:null,phase:"admission",solutions:[],work,caps,
    profile:"counterfactual_fixed_linear_MAC",selector_coin_cost:null,new_model:0,new_exp:0,new_log:0};
  const need=(x,k)=>{if(!x)throw Error(k);};
  function hit(k){need(work[k]<caps[k],"cap:"+k);work[k]++;}
  function I(n){hit("integer_checks");need(typeof n==="bigint"&&(n<0n?-n:n).toString(2).length<=16384,"integer_16384_bits");return n;}
  function parse(s){need(typeof s==="string"&&s.length<=310&&/^-?(0|[1-9][0-9]*)$/.test(s)&&s!=="-0","canonical_decimal");const n=I(BigInt(s));need((n<0n?-n:n).toString(2).length<=1024,"input_coefficient_1024_bits");return n;}
  function rational(n,d){I(n);I(d);need(d>0n,"rational_denominator");let a=n<0n?-n:n,b=d;while(b){hit("gcd_steps");[a,b]=[b,a%b];}return {n:String(n/a),d:String(d/a)};}
  function determinant(matrix){
    hit("determinants");need(matrix.length===4&&matrix.every(r=>r.length===4),"matrix4");
    const a=matrix.map(r=>r.slice());let sign=1n,previous=1n;
    for(let k=0;k<3;k++){
      let pivotRow=k;while(pivotRow<4&&a[pivotRow][k]===0n)pivotRow++;
      if(pivotRow===4)return 0n;
      if(pivotRow!==k){[a[pivotRow],a[k]]=[a[k],a[pivotRow]];sign=-sign;}
      const pivot=a[k][k];
      for(let i=k+1;i<4;i++){
        for(let j=k+1;j<4;j++){
          hit("bareiss_updates");const value=I(I(a[i][j]*pivot)-I(a[i][k]*a[k][j]));
          need(previous!==0n&&value%previous===0n,"fraction_free_exact_division");
          a[i][j]=I(value/previous);
        }
        a[i][k]=0n;
      }
      previous=pivot;
    }
    return I(sign*a[3][3]);
  }
  function cramer(a,b){
    let d=determinant(a);if(d===0n)return null;
    const n=[];for(let j=0;j<4;j++)n.push(determinant(a.map((r,i)=>r.map((v,k)=>k===j?b[i]:v))));
    if(d<0n){d=-d;for(let j=0;j<4;j++)n[j]=-n[j];}return {n,d};
  }
  function* combinations4(xs){for(let a=0;a<xs.length-3;a++)for(let b=a+1;b<xs.length-2;b++)for(let c=b+1;c<xs.length-1;c++)for(let d=c+1;d<xs.length;d++)yield [xs[a],xs[b],xs[c],xs[d]];}
  function dot(a,b){let n=0n;for(let j=0;j<4;j++)n=I(n+I(a[j]*b[j]));return n;}
  const names=["nonnegative/Emit_low","nonnegative/continue_I_low","nonnegative/Emit_high","nonnegative/continue_I_high","simplex/low","simplex/high",
    "moment/vertex/1059","moment/vertex/205","negative_quality/vertex/1059","negative_quality/vertex/205",
    "pixel/vertex/1059","pixel/vertex/205","normalized_linear_mac/vertex/1059","normalized_linear_mac/vertex/205","raw_linear_mac/vertex/1059","raw_linear_mac/vertex/205"];
  function one(problem){
    need(problem.rows.length===16&&problem.rows.every((r,i)=>r.name===names[i]&&r.a.length===4),"fixed_rows");
    const rows=problem.rows.map(r=>({name:r.name,a:r.a.map(parse),b:parse(r.b),scale:parse(r.scale)}));
    need(rows.every(r=>r.scale>0n),"positive_row_scale");
    const d=problem.goal.a.map(parse),scale=parse(problem.goal.scale);need(d.length===4&&scale>0n,"objective_scale");
    for(let i=0;i<4;i++)need(rows[i].b===0n&&rows[i].scale===1n&&rows[i].a.every((v,j)=>v===(i===j?-1n:0n)),"fixed_nonnegative");
    need(rows[4].b===1n&&rows[5].b===1n&&rows[4].a.join(",")==="1,1,0,0"&&rows[5].a.join(",")==="0,0,1,1","fixed_simplexes");
    need(rows.slice(6).every(r=>r.b===0n),"reference_difference_zero_rhs");
    let best=null,nonsingular=0,feasible=0;
    for(const basis of combinations4(Array.from({length:16},(_,i)=>i))){
      hit("primal_bases");const x=cramer(basis.map(i=>rows[i].a),basis.map(i=>rows[i].b));if(x===null)continue;nonsingular++;
      let valid=true;for(const row of rows){hit("row_evaluations");if(dot(row.a,x.n)>I(row.b*x.d)){valid=false;break;}}
      if(!valid)continue;feasible++;const objective=dot(d,x.n);
      if(best===null||I(objective*best.x.d)<I(best.objective*x.d))best={basis,x,objective};
    }
    need(best!==null,"compact_nonempty_polytope");
    const active=[],slacks=[];for(let i=0;i<16;i++){hit("row_evaluations");const s=I(rows[i].b*best.x.d-dot(rows[i].a,best.x.n));need(s>=0n,"primal_all_rows");
      slacks.push({name:rows[i].name,scaled_slack:rational(s,best.x.d),original_units_slack:rational(s,I(best.x.d*rows[i].scale))});if(s===0n)active.push(i);}
    let dual=null;
    for(const basis of combinations4(active)){
      hit("dual_bases");
      const transpose=Array.from({length:4},(_,j)=>basis.map(i=>rows[i].a[j]));
      const candidate=cramer(transpose,d.map(v=>-v));
      if(candidate===null||candidate.n.some(v=>v<0n))continue;
      const lambdas=Array(16).fill(0n);basis.forEach((row,k)=>{lambdas[row]=candidate.n[k];});
      for(let j=0;j<4;j++){let z=I(d[j]*candidate.d);for(let i=0;i<16;i++)z=I(z+I(lambdas[i]*rows[i].a[j]));need(z===0n,"dual_stationarity");}
      let dualValue=0n;for(let i=0;i<16;i++){
        dualValue=I(dualValue-I(rows[i].b*lambdas[i]));
        need(I(lambdas[i]*I(rows[i].b*best.x.d-dot(rows[i].a,best.x.n)))===0n,"complementarity");
      }
      need(I(best.objective*candidate.d)===I(dualValue*best.x.d),"zero_primal_dual_gap");
      dual={basis,lambdas:rows.map((row,i)=>({name:row.name,value:rational(lambdas[i],I(candidate.d*scale))})),
        value:rational(dualValue,I(candidate.d*scale)),raw:{numerators:lambdas.map(String),denominator:String(candidate.d),objective_scale:String(scale)}};
      break;
    }
    need(dual!==null,"nonnegative_exact_dual_found");
    return {side:problem.side,nonsingular_bases:nonsingular,feasible_bases:feasible,
      chosen_primal_basis:best.basis,active_rows:active,point:best.x.n.map(n=>rational(n,best.x.d)),
      raw_point:{numerators:best.x.n.map(String),denominator:String(best.x.d)},
      objective_delta:rational(best.objective,I(best.x.d*scale)),slacks,dual,exact_zero_gap:true};
  }
  try{
    need(input.schema==="hepta.saved-at-token-halves.mean-reference-lp-input.v1"&&input.variables.length===4,"fixed_input");
    out.phase="lower_relaxation";out.solutions.push(one(input.lower));
    out.phase="upper_inner";out.solutions.push(one(input.upper));
    const l=out.solutions[0],u=out.solutions[1];
    const samePoint=l.point.every((r,i)=>r.n===u.point[i].n&&r.d===u.point[i].d);
    need(BigInt(l.objective_delta.n)*BigInt(u.objective_delta.d)<=BigInt(u.objective_delta.n)*BigInt(l.objective_delta.d),"correct_value_bracket");
    out.bound={lo:l.objective_delta,hi:u.objective_delta,same_bound_LP_point:samePoint};
    out.passed=true;out.phase="complete";
  }catch(error){out.first_error={type:error.name,message:String(error.message)};}
  return out;
}
