"use strict";
let consumed = false;
return function runOnce(executionId) {
  if (consumed) return {schema:"ndu.compact_indefinite_qp.result.v1",ok:false,first_error:{code:"entry_already_consumed"},new_mathematical_work:false};
  consumed = true;
  const ID = "ndu-compact-indefinite-exact-qp-reference-v1";
  const LIMIT = {"q":60000,"integer":1000000,"integer_comparisons":1000000,"gcd":600000,"comparisons":50000,"bits":2048,"structure":500000,"solves":4,"subsets":76,"rank_calls":76,"linear_solves":76,"validation_probes":2,"n":4,"rows":7,"matrix":8,"checks":160,"record_bytes":4096,"current_bytes":4096,"active_bytes":4096,"retained_bytes":98304,"result_bytes":131072,"wall_ms":10000};
  const work = {q_attempts:0,q_completed:0,integer:0,integer_comparisons:0,gcd:0,comparisons:0,structure:0,
    solves:0,subsets:0,rank_calls:0,linear_solves:0,validation_probes:0,max_actual_bits:0,
    max_preflight_bits:0,max_matrix_dimension:0,retained_bytes:0,wall_ms:0};
  const checks=[],history=[],completed=[];
  let current={stage:"entry"},active=null,Z,O,TWO;
  const began=Date.now(); let last=began;
  function fail(code,detail) { const e=new Error(detail||code);e.code=code;throw e; }
  function count(name,max,amount=1) {
    work[name]+=amount;
    if(work[name]>max)fail("budget_exhausted",name);
    const now=Date.now();if(now<last)fail("clock_unresolved","clock_moved_backwards");
    last=now;work.wall_ms=now-began;if(work.wall_ms>LIMIT.wall_ms)fail("budget_exhausted","wall_ms");
  }
  function tick(n=1){count("structure",LIMIT.structure,n);}
  function byteLength(s){let n=0;for(const ch of s){const c=ch.codePointAt(0);n+=c<128?1:c<2048?2:c<65536?3:4;}return n;}
  function bits(x){const s=x.toString(2);return s==="0"?0:s[0]==="-"?s.length-1:s.length;}
  function observed(x){const n=bits(x);work.max_actual_bits=Math.max(work.max_actual_bits,n);if(n>LIMIT.bits)fail("budget_exhausted","integer_bits");return x;}
  function preflight(n){work.max_preflight_bits=Math.max(work.max_preflight_bits,n);if(n>LIMIT.bits)fail("budget_exhausted","preflight_bits");}
  function icmp(a,b){count("integer_comparisons",LIMIT.integer_comparisons);observed(a);observed(b);return a<b?-1:a>b?1:0;}
  function iadd(a,b){count("integer",LIMIT.integer);preflight(Math.max(bits(a),bits(b))+1);return observed(a+b);}
  function ineg(a){count("integer",LIMIT.integer);preflight(bits(a));return observed(-a);}
  function imul(a,b){count("integer",LIMIT.integer);preflight(bits(a)+bits(b));return observed(a*b);}
  function idiv(a,b){count("integer",LIMIT.integer);if(icmp(b,0n)===0)fail("arithmetic_error","division_by_zero");preflight(bits(a));return observed(a/b);}
  function imod(a,b){count("integer",LIMIT.integer);if(icmp(b,0n)===0)fail("arithmetic_error","remainder_by_zero");return observed(a%b);}
  function gcd(a,b){a=icmp(a,0n)<0?ineg(a):a;b=icmp(b,0n)<0?ineg(b):b;while(icmp(b,0n)!==0){count("gcd",LIMIT.gcd);const t=imod(a,b);a=b;b=t;}return a;}
  function Q(n,d=1n){
    count("q_attempts",LIMIT.q);observed(n);observed(d);if(icmp(d,0n)===0)fail("arithmetic_error","zero_denominator");
    if(icmp(d,0n)<0){n=ineg(n);d=ineg(d);}const g=gcd(n,d);
    const out={n:idiv(n,g),d:idiv(d,g)};work.q_completed++;return out;
  }
  function str(a){return icmp(a.d,1n)===0?a.n.toString():a.n.toString()+"/"+a.d.toString();}
  function read(s){
    tick();if(typeof s!=="string"||s.length>64||! /^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s))fail("invalid_input","fraction_syntax");
    const p=s.split("/"),a=Q(BigInt(p[0]),p.length===2?BigInt(p[1]):1n);
    if(str(a)!==s)fail("invalid_input","noncanonical_fraction");return a;
  }
  function add(a,b){return Q(iadd(imul(a.n,b.d),imul(b.n,a.d)),imul(a.d,b.d));}
  function sub(a,b){return Q(iadd(imul(a.n,b.d),ineg(imul(b.n,a.d))),imul(a.d,b.d));}
  function mul(a,b){return Q(imul(a.n,b.n),imul(a.d,b.d));}
  function div(a,b){return Q(imul(a.n,b.d),imul(a.d,b.n));}
  function neg(a){return Q(ineg(a.n),a.d);}
  function abs(a){return icmp(a.n,0n)<0?neg(a):a;}
  function zero(a){return icmp(a.n,0n)===0;}
  function cmp(a,b){count("comparisons",LIMIT.comparisons);return icmp(imul(a.n,b.d),imul(b.n,a.d));}
  function sum(a){let s=Z;for(const x of a){tick();s=add(s,x);}return s;}
  function dot(a,b){if(a.length!==b.length)fail("invalid_input","dot_shape");let s=Z;for(let i=0;i<a.length;i++){tick();s=add(s,mul(a[i],b[i]));}return s;}
  function vec(a){tick(a.length);return a.map(str);}
  function matvec(M,a){tick(M.length);return M.map(r=>dot(r,a));}
  function snapshot(x){const s=JSON.stringify(x);if(byteLength(s)>LIMIT.current_bytes)fail("budget_exhausted","current_prefix_bytes");current=x;}
  function keepActive(x){if(byteLength(JSON.stringify(x))>LIMIT.active_bytes)fail("budget_exhausted","active_prefix_bytes");active=x;}
  function retain(target,x){
    const n=byteLength(JSON.stringify(x));if(n>LIMIT.record_bytes||work.retained_bytes+n>LIMIT.retained_bytes)fail("budget_exhausted","retained_record_bytes");
    work.retained_bytes+=n;target.push(x);
  }
  function check(id,ok,detail=null){
    if(checks.length>=LIMIT.checks)fail("budget_exhausted","checks");
    retain(checks,{id,ok,detail});if(!ok)fail("assertion_failed",id);
  }
  function eq(id,a,expected){check(id,cmp(a,read(expected))===0,{actual:str(a),expected});}
  function eqv(id,a,expected){check(id,a.length===expected.length&&a.every((x,i)=>cmp(x,read(expected[i]))===0),{actual:vec(a),expected});}

  function copyMatrix(A){
    if(A.length>LIMIT.matrix||A.some(r=>r.length>LIMIT.matrix+1))fail("invalid_input","matrix_shape");
    let cells=0;for(const r of A)cells+=r.length;tick(A.length+cells);return A.map(r=>r.slice());
  }
  function rank(A,cols){
    count("rank_calls",LIMIT.rank_calls);const M=copyMatrix(A);let r=0;
    for(let c=0;c<cols&&r<M.length;c++){
      tick();let p=r;while(p<M.length&&zero(M[p][c])){tick();p++;}
      if(p===M.length)continue;[M[p],M[r]]=[M[r],M[p]];
      for(let i=r+1;i<M.length;i++){
        tick();if(zero(M[i][c]))continue;const f=div(M[i][c],M[r][c]);
        for(let j=c+1;j<cols;j++){tick();M[i][j]=sub(M[i][j],mul(f,M[r][j]));}M[i][c]=Z;
      }r++;
    }return r;
  }
  function linearSolve(A,b){
    count("linear_solves",LIMIT.linear_solves);const n=A.length;
    if(n<1||n>LIMIT.matrix||b.length!==n||A.some(r=>r.length!==n))fail("invalid_input","linear_shape");
    work.max_matrix_dimension=Math.max(work.max_matrix_dimension,n);
    tick(n*(n+1));const M=A.map((r,i)=>r.concat([b[i]]));
    for(let k=0;k<n;k++){
      let p=k;while(p<n&&zero(M[p][k])){tick();p++;}
      if(p===n)return {kind:"singular_not_uniquely_solved",pivot_column:k,dimension:n};
      [M[p],M[k]]=[M[k],M[p]];
      for(let i=k+1;i<n;i++){
        tick();if(zero(M[i][k]))continue;const f=div(M[i][k],M[k][k]);
        for(let j=k+1;j<=n;j++){tick();M[i][j]=sub(M[i][j],mul(f,M[k][j]));}M[i][k]=Z;
      }
    }
    const x=Array(n);
    for(let i=n-1;i>=0;i--){let v=M[i][n];for(let j=i+1;j<n;j++){tick();v=sub(v,mul(M[i][j],x[j]));}x[i]=div(v,M[i][i]);}
    return {kind:"unique",x};
  }
  function shapeVector(a,n){return Array.isArray(a)&&a.length===n;}
  function shapeMatrix(A,n,m){return Array.isArray(A)&&A.length===n&&A.every(r=>shapeVector(r,m));}
  function parseProblem(raw){
    if(!raw||!Array.isArray(raw.q)||!Array.isArray(raw.D))fail("invalid_input","problem_shape");
    const n=raw.q.length,m=raw.D.length;
    if(typeof raw.id!=="string"||raw.id.length<1||raw.id.length>64||n<1||n>LIMIT.n||m<1||m>LIMIT.rows||
      !shapeMatrix(raw.R,n,n)||!shapeMatrix(raw.D,m,n)||!shapeVector(raw.d,m))fail("invalid_input","problem_shape");
    const p={id:raw.id,n,m,q:raw.q.map(read),R:raw.R.map(r=>r.map(read)),D:raw.D.map(r=>r.map(read)),d:raw.d.map(read)};
    for(let i=0;i<n;i++)for(let j=0;j<n;j++){tick();if(cmp(p.R[i][j],p.R[j][i])!==0)fail("invalid_input","R_not_symmetric");}
    const b=raw.box;if(b===undefined||b===null)fail("domain_unresolved","missing_box_evidence");
    if(!shapeVector(b.lower,n)||!shapeVector(b.upper,n)||!shapeVector(b.feasible_witness,n)||
      !shapeMatrix(b.lower_multipliers,n,m)||!shapeMatrix(b.upper_multipliers,n,m))fail("invalid_input","box_evidence_shape");
    const lo=b.lower.map(read),hi=b.upper.map(read),a0=b.feasible_witness.map(read);
    const lower=b.lower_multipliers.map(r=>r.map(read)),upper=b.upper_multipliers.map(r=>r.map(read));
    for(let i=0;i<n;i++){
      tick();if(cmp(lo[i],hi[i])>0)fail("invalid_input","reversed_box");
      if(lower[i].some(v=>cmp(v,Z)<0)||upper[i].some(v=>cmp(v,Z)<0))fail("invalid_input","negative_box_multiplier");
      for(let c=0;c<n;c++){
        let lv=Z,uv=Z;
        for(let j=0;j<m;j++){tick();lv=add(lv,mul(lower[i][j],p.D[j][c]));uv=add(uv,mul(upper[i][j],p.D[j][c]));}
        if(cmp(lv,c===i?neg(O):Z)!==0||cmp(uv,c===i?O:Z)!==0)fail("invalid_input","false_box_normal_identity");
      }
      if(cmp(dot(lower[i],p.d),neg(lo[i]))>0||cmp(dot(upper[i],p.d),hi[i])>0)fail("invalid_input","false_box_rhs_bound");
    }
    if(slacks(p,a0).some(v=>cmp(v,Z)<0))fail("invalid_input","infeasible_initial_point");
    if(a0.some((x,i)=>cmp(x,lo[i])<0||cmp(x,hi[i])>0))fail("internal_inconsistency","witness_outside_verified_box");
    return {...p,a0,boxLower:lo,boxUpper:hi};
  }
  function value(p,a){return sub(dot(p.q,a),div(dot(a,matvec(p.R,a)),TWO));}
  function slacks(p,a){return p.d.map((x,i)=>sub(x,dot(p.D[i],a)));}
  function residual(p,a,lambda){
    const Ra=matvec(p.R,a),out=[];
    for(let i=0;i<p.n;i++){let t=Z;for(let j=0;j<p.m;j++){tick();t=add(t,mul(p.D[j][i],lambda[j]));}out.push(sub(sub(p.q[i],Ra[i]),t));}
    return out;
  }
  function boxUpper(p){
    const B=p.boxLower.map((x,i)=>{tick();const l=abs(x),h=abs(p.boxUpper[i]);return cmp(l,h)>0?l:h;});
    let linear=Z,quadratic=Z;
    for(let i=0;i<p.n;i++){
      tick();linear=add(linear,mul(abs(p.q[i]),B[i]));
      for(let j=0;j<p.n;j++){tick();quadratic=add(quadratic,mul(abs(p.R[i][j]),mul(B[i],B[j])));}
    }return add(linear,div(quadratic,TWO));
  }
  function subsets(m,n,visit){
    const J=[];
    function choose(start,left){
      tick();if(left===0){visit(J.slice());return;}
      for(let i=start;i<=m-left;i++){tick();J.push(i);choose(i+1,left-1);J.pop();}
    }
    for(let size=0;size<=Math.min(m,n);size++)choose(0,size);
  }
  function solveQP(raw){
    keepActive(null);count("solves",LIMIT.solves);snapshot({stage:"parse_problem",problem:raw.id});const p=parseProblem(raw);
    const stats={subsets:0,independent:0,dependent:0,singular:0,unique:0,accepted:0};
    keepActive({problem:p.id,evidence_valid:true,complete:false,a:vec(p.a0),lower:null,upper:null,counts:{...stats}});
    let best={a:p.a0,F:value(p,p.a0),source:"initial_feasible_witness",J:null};
    keepActive({...active,lower:str(best.F)});
    const coarse=boxUpper(p);
    if(cmp(best.F,coarse)>0)fail("internal_inconsistency","lower_above_box_upper");
    function sync(complete=false){keepActive({problem:p.id,evidence_valid:true,complete,a:vec(best.a),lower:str(best.F),
      upper:str(complete?best.F:coarse),upper_kind:complete?"complete_enumeration":"coordinate_box",
      source:best.source,J:best.J,counts:{...stats}});}
    sync();
    subsets(p.m,p.n,J=>{
      count("subsets",LIMIT.subsets);stats.subsets++;snapshot({stage:"rank",problem:p.id,J,subset_index:stats.subsets});
      const DJ=J.map(i=>p.D[i]);
      if(rank(DJ,p.n)!==J.length){stats.dependent++;retain(history,{problem:p.id,J,status:"dependent_normals"});sync();return;}
      stats.independent++;const k=p.n+J.length;
      tick(k*k);const A=Array.from({length:k},()=>Array(k).fill(Z)),b=p.q.concat(J.map(i=>p.d[i]));
      for(let i=0;i<p.n;i++)for(let j=0;j<p.n;j++)A[i][j]=p.R[i][j];
      for(let r=0;r<J.length;r++)for(let c=0;c<p.n;c++){A[c][p.n+r]=p.D[J[r]][c];A[p.n+r][c]=p.D[J[r]][c];}
      snapshot({stage:"solve_KKT",problem:p.id,J});const solved=linearSolve(A,b);
      if(solved.kind==="singular_not_uniquely_solved"){
        stats.singular++;retain(history,{problem:p.id,J,status:solved.kind,pivot_column:solved.pivot_column,dimension:k});sync();return;
      }
      stats.unique++;const x=solved.x,a=x.slice(0,p.n),lambda=Array(p.m).fill(Z);
      for(let r=0;r<J.length;r++)lambda[J[r]]=x[p.n+r];
      const s=slacks(p,a),e=residual(p,a,lambda);
      if(e.some(t=>!zero(t)))fail("internal_inconsistency","nonzero_KKT_residual");
      if(lambda.some((v,j)=>!zero(mul(v,s[j]))))fail("internal_inconsistency","nonzero_KKT_complementarity");
      const feasible=s.every(v=>cmp(v,Z)>=0),dual=lambda.every(v=>cmp(v,Z)>=0),F=value(p,a);
      const record={problem:p.id,J,status:feasible&&dual?"accepted":"rejected",a:vec(a),lambda:vec(lambda),
        slacks:vec(s),F:str(F),primal_feasible:feasible,dual_nonnegative:dual};
      snapshot({stage:"validated_candidate",...record});retain(history,record);
      if(feasible&&dual){
        stats.accepted++;if(cmp(F,coarse)>0)fail("internal_inconsistency","candidate_above_box_upper");
        if(cmp(F,best.F)>0)best={a,F,source:"accepted_KKT",J:J.slice()};
      }
      sync();
    });
    if(stats.accepted===0)fail("reference_failure","no_nonsingular_feasible_KKT_candidate");
    sync(true);const out={p,...best,coarse,stats:{...stats}};
    retain(completed,{problem:p.id,a:vec(best.a),F:str(best.F),source:best.source,J:best.J,
      lower:str(best.F),upper:str(best.F),upper_kind:"complete_enumeration",coarse_upper:str(coarse),...stats});
    snapshot({stage:"solve_complete",problem:p.id,a:vec(best.a),F:str(best.F)});return out;
  }

  const INPUTS = {"schema":"ndu.compact_indefinite_qp.inputs.v1","scope":{"n_max":4,"total_constraint_rows_max":7,"symmetric_R":true,"nonempty_and_compact_evidence_required":true},"problems":[{"id":"flat_four_output_simplex","q":["0","0","0","0"],"R":[["0","0","0","0"],["0","0","0","0"],["0","0","0","0"],["0","0","0","0"]],"D":[["-1","0","0","0"],["0","-1","0","0"],["0","0","-1","0"],["0","0","0","-1"],["1","1","1","1"]],"d":["0","0","0","0","1"],"box":{"lower":["0","0","0","0"],"upper":["1","1","1","1"],"feasible_witness":["0","0","0","0"],"lower_multipliers":[["1","0","0","0","0"],["0","1","0","0","0"],["0","0","1","0","0"],["0","0","0","1","0"]],"upper_multipliers":[["0","1","1","1","1"],["1","0","1","1","1"],["1","1","0","1","1"],["1","1","1","0","1"]]}},{"id":"nonconcave_KKT_minimum","q":["-1"],"R":[["-2"]],"D":[["-1"],["1"]],"d":["0","1"],"box":{"lower":["0"],"upper":["1"],"feasible_witness":["0"],"lower_multipliers":[["1","0"]],"upper_multipliers":[["0","1"]]}},{"id":"lower_dimensional_singular_R","q":["0","1"],"R":[["0","0"],["0","2"]],"D":[["-1","0"],["0","-1"],["1","0"],["0","1"]],"d":["0","0","0","1"],"box":{"lower":["0","0"],"upper":["0","1"],"feasible_witness":["0","0"],"lower_multipliers":[["1","0","0","0"],["0","1","0","0"]],"upper_multipliers":[["0","0","1","0"],["0","0","0","1"]]}},{"id":"indefinite_four_output","q":["-1","1","0","0"],"R":[["-2","0","0","0"],["0","2","0","0"],["0","0","2","0"],["0","0","0","2"]],"D":[["-1","0","0","0"],["0","-1","0","0"],["0","0","-1","0"],["0","0","0","-1"],["1","1","1","1"]],"d":["0","0","0","0","1"],"box":{"lower":["0","0","0","0"],"upper":["1","1","1","1"],"feasible_witness":["0","0","0","0"],"lower_multipliers":[["1","0","0","0","0"],["0","1","0","0","0"],["0","0","1","0","0"],["0","0","0","1","0"]],"upper_multipliers":[["0","1","1","1","1"],["1","0","1","1","1"],["1","1","0","1","1"],["1","1","1","0","1"]]}}],"validation_probes":[{"id":"missing_box_evidence","base_problem":"nonconcave_KKT_minimum","change":"omit_box","expected_error":"domain_unresolved"},{"id":"false_upper_implication","base_problem":"nonconcave_KKT_minimum","change":"upper_multiplier_to_zero","expected_error":"invalid_input"}]};
  const TRUTH = {"schema":"ndu.compact_indefinite_qp.truth.v1","provenance":"Fixed independent hand algebra; no solver or reference entry invoked to obtain these expectations.","problems":{"flat_four_output_simplex":{"a":["0","0","0","0"],"F":"0","coarse_upper":"0","source":"initial_feasible_witness","J":null,"subsets":31,"independent":31,"dependent":0,"singular":26,"unique":5,"accepted":5,"global_candidate_records":5},"nonconcave_KKT_minimum":{"a":["0"],"F":"0","coarse_upper":"2","source":"initial_feasible_witness","J":null,"subsets":3,"independent":3,"dependent":0,"singular":0,"unique":3,"accepted":3,"global_candidate_records":2},"lower_dimensional_singular_R":{"a":["0","1/2"],"F":"1/4","coarse_upper":"2","source":"accepted_KKT","J":[0],"subsets":11,"independent":9,"dependent":2,"singular":3,"unique":6,"accepted":2,"global_candidate_records":2},"indefinite_four_output":{"a":["0","1/2","0","0"],"F":"1/4","coarse_upper":"6","source":"accepted_KKT","J":[0],"subsets":31,"independent":31,"dependent":0,"singular":3,"unique":28,"accepted":12,"global_candidate_records":4}},"details":{"flat_basis_J":[0,1,2,3],"flat_basis_lambda":["0","0","0","0","0"],"flat_unique_vertices":5,"nonconcave_empty_J_a":["1/2"],"nonconcave_empty_J_F":"-1/4","nonconcave_empty_J_gap":"1/4","nonconcave_lower_lambda":["1","0"],"nonconcave_upper_lambda":["0","1"],"lowdim_basis_J":[0],"lowdim_lambda":["0","0","0","0"],"lowdim_basis_KKT_determinant":"-2","lowdim_vertex_values":["0","0"],"indefinite_empty_J_a":["1/2","1/2","0","0"],"indefinite_empty_J_F":"0","indefinite_empty_J_gap":"1/4","indefinite_extended_J":[0,2,3],"indefinite_extended_lambda":["1","0","0","0","0"],"indefinite_singular_J":[[1,2,4],[1,3,4],[2,3,4]]},"totals":{"qp_solves":4,"subsets":76,"rank_calls":76,"linear_solves":74,"validation_probes":2,"dependent":2,"singular":32,"unique":42,"accepted":22,"max_matrix_dimension":8,"checks":90},"reasons":{"flat":"Every objective is zero. All 31 normal subsets are independent. The 26 subsets with fewer than 4 rows leave a zero-curvature direction; the 5 bases yield the 5 vertices with zero multipliers.","nonconcave":"F=a^2-a on [0,1]; endpoints have value 0, stationary midpoint has -1/4. All three KKT systems are unique and primal/dual feasible.","lowdim":"The complete constraints force a1=0 and 0<=a2<=1. F=a2-a2^2=1/4-(a2-1/2)^2. Opposite-normal pairs are dependent; only the two zero-multiplier a1 bases yield accepted unique solutions.","indefinite":"F=a1^2-a1+a2-a2^2-a3^2-a4^2. Removing a3,a4 improves unless already zero. For a1<=1/2, the best a2=1/2 yields <=1/4, uniquely at a1=0. For a1>=1/2, best a2=1-a1 yields 0. With no sum normal, 8 subsets excluding the a2 lower row are accepted; with the sum normal, 4 nonsingular subsets are accepted and 3 are singular."}};
  function rowsFor(id){const out=[];for(const r of history){tick();if(r.problem===id)out.push(r);}return out;}
  function rowFor(id,J){
    const key=JSON.stringify(J);for(const r of history){tick();if(r.problem===id&&JSON.stringify(r.J)===key)return r;}
    fail("reference_failure","expected_subset_record_missing");
  }
  function checkProblem(r){
    const t=TRUTH.problems[r.p.id],id=r.p.id;
    if(!t)fail("invalid_input","missing_independent_truth");
    eqv(id+":a",r.a,t.a);eq(id+":F",r.F,t.F);eq(id+":coarse_upper",r.coarse,t.coarse_upper);
    for(const k of ["subsets","independent","dependent","singular","unique","accepted"]){
      tick();check(id+":"+k,r.stats[k]===t[k],{actual:r.stats[k],expected:t[k]});
    }
    check(id+":selection_source",r.source===t.source,{actual:r.source,expected:t.source});
    check(id+":tie_subset",JSON.stringify(r.J)===JSON.stringify(t.J),{actual:r.J,expected:t.J});
    let globalRecords=0;
    for(const row of rowsFor(id)){tick();if(row.status==="accepted"&&cmp(read(row.F),read(t.F))===0)globalRecords++;}
    check(id+":global_candidate_records",globalRecords===t.global_candidate_records,{actual:globalRecords,expected:t.global_candidate_records});
    const saved=completed[completed.length-1];
    check(id+":complete_bounds",saved.problem===id&&saved.lower===t.F&&saved.upper===t.F&&saved.upper_kind==="complete_enumeration");
  }
  function validationProbes(){
    const base=INPUTS.problems[1];
    for(const probe of INPUTS.validation_probes){
      count("validation_probes",LIMIT.validation_probes);snapshot({stage:"validation_probe",probe:probe.id});
      if(probe.base_problem!==base.id)fail("invalid_input","probe_base");
      let raw;
      if(probe.change==="omit_box"){tick();raw={...base};delete raw.box;}
      else if(probe.change==="upper_multiplier_to_zero"){tick(4);raw={...base,box:{...base.box,upper_multipliers:[["0","0"]]}};}
      else fail("invalid_input","unknown_validation_probe");
      let caught=null;
      try{parseProblem(raw);}catch(e){
        if(e.code!=="invalid_input"&&e.code!=="domain_unresolved")throw e;
        caught=e.code;
      }
      check("validation:"+probe.id,caught===probe.expected_error,{actual:caught,expected:probe.expected_error});
    }
  }
  function cases(){
    const results=[];
    for(const raw of INPUTS.problems){tick();const r=solveQP(raw);results.push(r);checkProblem(r);}
    const [flat,nonconcave,lowdim,indefinite]=results,d=TRUTH.details;
    const flatRows=rowsFor(flat.p.id),flatBasis=rowFor(flat.p.id,d.flat_basis_J);
    check("flat:empty_singular",rowFor(flat.p.id,[]).status==="singular_not_uniquely_solved");
    const vertices=new Set();for(const row of flatRows){tick();if(row.status==="accepted")vertices.add(JSON.stringify(row.a));}
    check("flat:distinct_vertices",vertices.size===d.flat_unique_vertices,{actual:vertices.size,expected:d.flat_unique_vertices});
    eqv("flat:zero_multiplier_full_basis",flatBasis.lambda.map(read),d.flat_basis_lambda);
    eqv("flat:basis_origin",flatBasis.a.map(read),TRUTH.problems.flat_four_output_simplex.a);

    const minimum=rowFor(nonconcave.p.id,[]);
    check("nonconcave:minimum_is_accepted_KKT",minimum.status==="accepted");
    eqv("nonconcave:minimum_point",minimum.a.map(read),d.nonconcave_empty_J_a);
    eq("nonconcave:minimum_value",read(minimum.F),d.nonconcave_empty_J_F);
    check("nonconcave:zero_residual_does_not_imply_optimal",residual(nonconcave.p,minimum.a.map(read),minimum.lambda.map(read)).every(zero));
    eq("nonconcave:positive_true_gap_at_zero_residual",sub(nonconcave.F,read(minimum.F)),d.nonconcave_empty_J_gap);
    eqv("nonconcave:lower_lambda",rowFor(nonconcave.p.id,[0]).lambda.map(read),d.nonconcave_lower_lambda);
    eqv("nonconcave:upper_lambda",rowFor(nonconcave.p.id,[1]).lambda.map(read),d.nonconcave_upper_lambda);

    const lowBasis=rowFor(lowdim.p.id,d.lowdim_basis_J);
    check("lowdim:empty_support_is_singular",rowFor(lowdim.p.id,[]).status==="singular_not_uniquely_solved");
    eqv("lowdim:zero_multiplier_basis_point",lowBasis.a.map(read),TRUTH.problems.lower_dimensional_singular_R.a);
    eqv("lowdim:basis_lambda",lowBasis.lambda.map(read),d.lowdim_lambda);
    eq("lowdim:first_vertex_insufficient",value(lowdim.p,["0","0"].map(read)),d.lowdim_vertex_values[0]);
    eq("lowdim:second_vertex_insufficient",value(lowdim.p,["0","1"].map(read)),d.lowdim_vertex_values[1]);
    const lowDependent=rowsFor(lowdim.p.id).filter(r=>r.status==="dependent_normals").map(r=>r.J);
    check("lowdim:dependent_opposite_normals",JSON.stringify(lowDependent)===JSON.stringify([[0,2],[1,3]]),{actual:lowDependent});

    const indEmpty=rowFor(indefinite.p.id,[]),indBasis=rowFor(indefinite.p.id,d.indefinite_extended_J);
    check("indefinite:empty_is_feasible_nonoptimal_KKT",indEmpty.status==="accepted");
    eqv("indefinite:empty_point",indEmpty.a.map(read),d.indefinite_empty_J_a);
    eq("indefinite:empty_value",read(indEmpty.F),d.indefinite_empty_J_F);
    eq("indefinite:empty_true_gap",sub(indefinite.F,read(indEmpty.F)),d.indefinite_empty_J_gap);
    eqv("indefinite:extended_basis_point",indBasis.a.map(read),TRUTH.problems.indefinite_four_output.a);
    eqv("indefinite:extended_zero_multipliers",indBasis.lambda.map(read),d.indefinite_extended_lambda);
    const indSingular=rowsFor(indefinite.p.id).filter(r=>r.status==="singular_not_uniquely_solved").map(r=>r.J);
    check("indefinite:three_singular_blocks",JSON.stringify(indSingular)===JSON.stringify(d.indefinite_singular_J),{actual:indSingular});

    validationProbes();
    for(const [counter,expected] of [["solves","qp_solves"],["subsets","subsets"],["rank_calls","rank_calls"],["linear_solves","linear_solves"],["validation_probes","validation_probes"]]){
      tick();check("totals:"+counter,work[counter]===TRUTH.totals[expected],{actual:work[counter],expected:TRUTH.totals[expected]});
    }
    for(const key of ["dependent","singular","unique","accepted"]){
      let actual=0;for(const r of results){tick();actual+=r.stats[key];}
      check("totals:"+key,actual===TRUTH.totals[key],{actual,expected:TRUTH.totals[key]});
    }
    check("totals:max_matrix_dimension",work.max_matrix_dimension===TRUTH.totals.max_matrix_dimension,{actual:work.max_matrix_dimension,expected:TRUTH.totals.max_matrix_dimension});
    check("totals:history",history.length===TRUTH.totals.subsets,{actual:history.length,expected:TRUTH.totals.subsets});
    check("totals:checks",checks.length+1===TRUTH.totals.checks,{actual_including_this:checks.length+1,expected:TRUTH.totals.checks});
  }
  function finish(ok,error){
    const message=error?String(error.message||error):"";
    const result={schema:"ndu.compact_indefinite_qp.result.v1",execution_id:ID,ok,
      first_error:error?{code:typeof error.code==="string"?error.code:"unexpected_error",message:message.slice(0,512),message_truncated:message.length>512}:null,
      scope:"Four fixed compact exact quadratic configurations only; no arbitrary-dimension claim, model, H, Rust or old entry.",
      limits:LIMIT,work,completed,history,checks,current,active,
      counts:{completed_qp:completed.length,retained_subset_records:history.length,checks:checks.length,failed_checks:checks.filter(x=>!x.ok).length},
      counter_scope:"Q normalization; all BigInt arithmetic and comparisons including GCD, zero/sign and rational cross-products; explicit structure ticks; actual and conservative preflight magnitude bits. JS metadata/indices/string inspection are not arithmetic-work claims."};
    if(byteLength(JSON.stringify(result))>LIMIT.result_bytes)throw new Error("result_byte_guard");
    return result;
  }
  try{
    if(executionId!==ID)fail("invalid_execution_id","fixed_execution_id_required");
    Z=Q(0n);O=Q(1n);TWO=Q(2n);
    if(INPUTS.problems.length!==LIMIT.solves||INPUTS.validation_probes.length!==LIMIT.validation_probes)fail("invalid_input","fixed_case_count");
    cases();snapshot({stage:"complete",mathematical_entry_calls:1});return finish(true,null);
  }catch(error){return finish(false,error);}
};
