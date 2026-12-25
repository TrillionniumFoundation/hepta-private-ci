function verifyAllObjectiveCorners(input,solution){
  "use strict";
  const work={corners:0,determinants:0,determinant_terms:0,integer_checks:0,gcd_steps:0};
  const caps={corners:16,determinants:80,determinant_terms:1920,integer_checks:40000,gcd_steps:100000};
  const need=(b,k)=>{if(!b)throw Error(k);};
  function hit(k){need(work[k]<caps[k],"cap:"+k);work[k]++;}
  function I(n){hit("integer_checks");need((n<0n?-n:n).toString(2).length<=16384,"bits");return n;}
  function rat(n,d){need(d>0n,"denominator");let a=n<0n?-n:n,b=d;while(b){hit("gcd_steps");[a,b]=[b,a%b];}return {n:String(n/a),d:String(d/a)};}
  const less=(a,b)=>I(BigInt(a.n)*BigInt(b.d))<I(BigInt(b.n)*BigInt(a.d));
  const perms=[];for(let a=0;a<4;a++)for(let b=0;b<4;b++)for(let c=0;c<4;c++)for(let d=0;d<4;d++){const p=[a,b,c,d];if(new Set(p).size!==4)continue;let inv=0;for(let i=0;i<4;i++)for(let j=i+1;j<4;j++)if(p[i]>p[j])inv++;perms.push([p,inv%2?-1n:1n]);}
  function det(matrix){hit("determinants");let n=0n;for(const [p,sign]of perms){hit("determinant_terms");let term=sign;for(let i=0;i<4;i++)term=I(term*matrix[i][p[i]]);n=I(n+term);}return n;}
  function cramer(a,b){let den=det(a);need(den!==0n,"independent_basis");const ns=Array.from({length:4},(_,j)=>det(a.map((r,i)=>r.map((x,k)=>k===j?b[i]:x))));if(den<0n){den=-den;for(let j=0;j<4;j++)ns[j]=-ns[j];}return {ns,den};}
  need(solution.passed===true&&solution.bound.same_bound_LP_point===true,"accepted_solutions");
  const basis=solution.solutions[1].dual.basis;
  need(basis.join(",")==="3,4,5,11"&&input.lower.goal.scale===input.upper.goal.scale,"fixed_common_basis_and_scale");
  for(const i of basis)need(!input.upper.rows[i].name.startsWith("moment/")&&JSON.stringify(input.upper.rows[i])===JSON.stringify(input.lower.rows[i]),"basis_is_exact_nonmoment");
  const rows=input.upper.rows.map(r=>({name:r.name,a:r.a.map(BigInt),b:BigInt(r.b)})),x=solution.solutions[1].point.map(r=>[BigInt(r.n),BigInt(r.d)]);
  for(const i of basis){let numerator=0n,den=1n;for(let j=0;j<4;j++){numerator=I(numerator*x[j][1]+rows[i].a[j]*x[j][0]*den);den=I(den*x[j][1]);}need(numerator===rows[i].b*den,"basis_active_at_candidate");}
  const a=Array.from({length:4},(_,j)=>basis.map(i=>rows[i].a[j])),scale=BigInt(input.upper.goal.scale),corners=[];
  let minLambda=null;
  for(let mask=0;mask<16;mask++){
    hit("corners");const objective=Array.from({length:4},(_,j)=>BigInt(((mask>>j)&1?input.upper:input.lower).goal.a[j]));
    const z=cramer(a,objective.map(n=>-n));need(z.ns.every(n=>n>0n),"strictly_positive_corner_dual");
    for(let j=0;j<4;j++){let total=I(objective[j]*z.den);for(let k=0;k<4;k++)total=I(total+I(z.ns[k]*rows[basis[k]].a[j]));need(total===0n,"fresh_corner_stationarity");}
    const lambdas=z.ns.map(n=>rat(n,I(z.den*scale)));
    for(const value of lambdas)if(minLambda===null||less(value,minLambda))minLambda=value;
    corners.push({mask,strict_positive:true,objective_integer_coefficients:objective.map(String),dual:lambdas});
  }
  need(work.corners===16&&work.determinants===80&&work.determinant_terms===1920,"fixed_corner_counts");
  return {schema:"hepta.saved-at-token-halves.objective-box-dual.v1",passed:true,basis,names:basis.map(i=>rows[i].name),
    corners,minimum_scaled_row_dual:minLambda,proof:"lambda(d) is linear; positive at all box corners, hence positive for every true objective within the saved coefficient box. Only exact nonmoment rows carry dual mass.",
    conclusion:"The certified candidate is the unique true uniform-root-moment minimizer in this finite counterfactual catalog, provided its independently checked same-mu moment gates hold.",
    work,caps,new_exp:0,new_model:0};
}
