"use strict";
let consumed = false;
return function runOnce(executionId) {
  if (consumed) return {schema:"ndu.exact_qp.result.v1",ok:false,first_error:{code:"entry_already_consumed"},new_scientific_work:false};
  consumed = true;
  const ID = "ndu-direct-output-exact-qp-reference-v1";
  const LIMIT = {q:60000,integer:1000000,gcd:600000,comparisons:50000,bits:2048,structure:500000,
    solves:8,subsets:160,rank_calls:160,linear_solves:162,n:4,rows:7,matrix:8,checks:160,exp_bounds:1,
    record_bytes:4096,current_bytes:4096,retained_bytes:98304,result_bytes:131072,wall_ms:10000};
  const work = {q_attempts:0,q_completed:0,integer:0,gcd:0,comparisons:0,structure:0,
    solves:0,subsets:0,rank_calls:0,linear_solves:0,exp_bounds:0,max_actual_bits:0,
    max_preflight_bits:0,max_matrix_dimension:0,retained_bytes:0,wall_ms:0};
  const checks=[],history=[],completed=[];
  let current={stage:"entry"},Z,O;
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
  function bits(x){return x===0n?0:(x<0n?-x:x).toString(2).length;}
  function observed(x){const n=bits(x);work.max_actual_bits=Math.max(work.max_actual_bits,n);if(n>LIMIT.bits)fail("budget_exhausted","integer_bits");return x;}
  function preflight(n){work.max_preflight_bits=Math.max(work.max_preflight_bits,n);if(n>LIMIT.bits)fail("budget_exhausted","preflight_bits");}
  function iadd(a,b){count("integer",LIMIT.integer);preflight(Math.max(bits(a),bits(b))+1);return observed(a+b);}
  function ineg(a){count("integer",LIMIT.integer);preflight(bits(a));return observed(-a);}
  function imul(a,b){count("integer",LIMIT.integer);preflight(bits(a)+bits(b));return observed(a*b);}
  function idiv(a,b){count("integer",LIMIT.integer);if(b===0n)fail("arithmetic_error","division_by_zero");preflight(bits(a));return observed(a/b);}
  function imod(a,b){count("integer",LIMIT.integer);if(b===0n)fail("arithmetic_error","remainder_by_zero");return observed(a%b);}
  function gcd(a,b){a=a<0n?ineg(a):a;b=b<0n?ineg(b):b;while(b!==0n){count("gcd",LIMIT.gcd);const t=imod(a,b);a=b;b=t;}return a;}
  function Q(n,d=1n){
    count("q_attempts",LIMIT.q);observed(n);observed(d);if(d===0n)fail("arithmetic_error","zero_denominator");
    if(d<0n){n=ineg(n);d=ineg(d);}const g=gcd(n,d);
    const out={n:idiv(n,g),d:idiv(d,g)};work.q_completed++;return out;
  }
  function str(a){return a.d===1n?a.n.toString():a.n.toString()+"/"+a.d.toString();}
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
  function cmp(a,b){count("comparisons",LIMIT.comparisons);const l=imul(a.n,b.d),r=imul(b.n,a.d);return l<r?-1:l>r?1:0;}
  function sum(a){let s=Z;for(const x of a){tick();s=add(s,x);}return s;}
  function dot(a,b){if(a.length!==b.length)fail("invalid_input","dot_shape");let s=Z;for(let i=0;i<a.length;i++){tick();s=add(s,mul(a[i],b[i]));}return s;}
  function vec(a){return a.map(str);}
  function matvec(M,a){return M.map(r=>dot(r,a));}
  function snapshot(x){const s=JSON.stringify(x);if(byteLength(s)>LIMIT.current_bytes)fail("budget_exhausted","current_prefix_bytes");current=x;}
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
  const INPUTS = {"schema":"ndu.exact_qp.fixed_inputs.v1","execution_id":"ndu-direct-output-exact-qp-reference-v1","problems":[{"id":"shared_noise_jump","q":["3","4"],"R":[["2","2"],["2","5"]],"D":[["-1","0"],["0","-1"],["1","1"]],"d":["0","0","2"],"mu":"1"},{"id":"zero_budget_duplicate","q":["1","2"],"R":[["1","0"],["0","1"]],"D":[["-1","0"],["0","-1"],["1","0"],["0","1"],["1","0"]],"d":["0","0","0","1","0"],"mu":"1"},{"id":"three_coordinate_degeneracy","q":["2","2/5","2/5"],"R":[["1","0","0"],["0","1","0"],["0","0","1"]],"D":[["-1","0","0"],["0","-1","0"],["0","0","-1"],["1","1","0"],["1","0","1"]],"d":["0","0","0","1","1"],"mu":"1"},{"id":"four_output_three_resources","q":["8/3","13/6","5/3","5/4"],"R":[["2","1","1","1"],["1","2","1","1"],["1","1","2","1"],["1","1","1","2"]],"D":[["-1","0","0","0"],["0","-1","0","0"],["0","0","-1","0"],["0","0","0","-1"],["1","1","1","1"],["2","1","0","0"],["0","1","2","1"]],"d":["0","0","0","0","1","4/3","1"],"mu":"1"},{"id":"tight_residual","q":["4"],"R":[["2"]],"D":[["-1"],["1"]],"d":["0","1"],"mu":"2"},{"id":"downward_grid_derivative","q":["2"],"R":[["1"]],"D":[["-1"],["1"]],"d":["0","1"],"mu":"1"},{"id":"compensated_jump_correct","q":["0"],"R":[["1"]],"D":[["-1"],["1"]],"d":["0","1"],"mu":"1"},{"id":"mixed_jump_wrong","q":["1"],"R":[["1"]],"D":[["-1"],["1"]],"d":["0","1"],"mu":"1"}],"hamiltonian":{"p_z":"1","p_r":"1","H":"-1","b0":"0","B":["5","7"],"S0":"1","S":["1","2"],"c0":"0","c1":["0","0"],"Cc":[["1","0"],["0","1"]],"lambda0":"1","ell":["1","1"],"reset_gain":"-1"},"residual":{"a":["1/2"],"lambda":["0","2"]},"grid":{"delta":["2/3"]},"derivative":{"active_rows":[1],"q_dot":["2"],"R_dot":[["1"]],"D_dot":[["0"],["1"]],"d_dot":["0","3"]},"jump_convention":{"compensated_drift":"0","p_z":"1","gamma":"1","reset_gain":"1","ell":"1"},"stopping":{"alpha":"-1","T":"1","tau":"0","M":"1"},"notes":["All are declared finite mathematical inputs; no measured hardware, model, or task posterior is used.","Eight QP solves enumerate 160 subsets in total; independent normal sets only are solved.","Negative-L item tests a multiplier-bound misuse, not an NDU policy regression."]};
  const TRUTH = {"schema":"ndu.exact_qp.independent_truth.v1","derivation":"Hand algebra, recorded before implementation execution; not generated by the solver.","optima":{"shared_noise_jump":{"a":["7/6","1/3"],"F":"29/12","subsets":7},"zero_budget_duplicate":{"a":["0","1"],"F":"3/2","subsets":16},"three_coordinate_degeneracy":{"a":["1","0","0"],"F":"3/2","subsets":26},"tight_residual":{"a":["1"],"F":"3","subsets":3},"downward_grid_derivative":{"a":["1"],"F":"3/2","subsets":3},"compensated_jump_correct":{"a":["0"],"F":"0","subsets":3},"mixed_jump_wrong":{"a":["1"],"F":"1/2","subsets":3},"four_output_three_resources":{"a":["1/2","1/3","1/6","0"],"F":"59/36","subsets":99}},"hamiltonian":{"q":["3","4"],"R":[["2","2"],["2","5"]],"h0":"-3/2","H_star":"11/12","audit_a":["1","1"],"audit_H":"0"},"degenerate2":{"lambda":["0","0","1","1","0"],"support":[2,3],"dependent_subset":[2,4],"minimum_resource_normals":2},"degenerate3":{"lambda":["0","0","1/5","2/5","3/5"],"support":[2,3,4],"other_support":[1,3,4],"gradient":["1","2/5","2/5"],"minimum_resource_normals":2,"minimum_lower_normals":1},"residual":{"F_hat":"7/4","e":["1"],"slacks":["1/2","1/2"],"gap":"5/4","stationarity_term":"1/4","complementarity_term":"1","bound":"5/4"},"grid":{"a":["2/3"],"F":"10/9","u":["1/3"],"gap":"7/18","first_order":"1/3","quadratic":"1/18"},"derivative":{"a_dot":["2"],"active_lambda_dot":["-2"],"F_dot":"7/2","a_t":"(1+3t)/(1+t)","lambda_t":"(1-t)/(1+t)","branch":"|t|<1/10 suffices"},"jump":{"correct_q":"0","wrong_q":"1","correct_value_at_wrong":"-1/2"},"stopping":{"exp1_lower":"5/2","exp1_upper":"49/18","exp_minus1_lower":"18/49","exp_minus1_upper":"2/5","Gamma_tau":"1","exponent_at_tau":"0","exponent_at_T":"-1"},"totals":{"qp_solves":8,"subsets":160,"exp_bounds":1,"max_matrix_dimension":8},"actual":null,"four_output":{"lambda":["0","0","0","1/4","1/2","1/3","0"],"support":[3,4,5],"gradient":["7/6","5/6","1/2","1/4"],"slacks":["1/2","1/3","1/6","0","0","0","1/3"],"mu":"1"}};

  function copyMatrix(A){
    if(A.length>LIMIT.matrix||A.some(r=>r.length>LIMIT.matrix+1))fail("invalid_input","matrix_shape");
    tick(A.length+sumLengths(A));return A.map(r=>r.slice());
  }
  function sumLengths(A){let n=0;for(const r of A)n+=r.length;return n;}
  function rank(A,cols){
    count("rank_calls",LIMIT.rank_calls);const M=copyMatrix(A);let r=0;
    for(let c=0;c<cols&&r<M.length;c++){
      tick();let p=r;while(p<M.length&&M[p][c].n===0n){tick();p++;}
      if(p===M.length)continue;[M[p],M[r]]=[M[r],M[p]];
      for(let i=r+1;i<M.length;i++){
        tick();if(M[i][c].n===0n)continue;const f=div(M[i][c],M[r][c]);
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
      let p=k;while(p<n&&M[p][k].n===0n){tick();p++;}
      if(p===n)return null;[M[p],M[k]]=[M[k],M[p]];
      for(let i=k+1;i<n;i++){
        tick();if(M[i][k].n===0n)continue;const f=div(M[i][k],M[k][k]);
        for(let j=k+1;j<=n;j++){tick();M[i][j]=sub(M[i][j],mul(f,M[k][j]));}M[i][k]=Z;
      }
    }
    const x=Array(n);
    for(let i=n-1;i>=0;i--){let v=M[i][n];for(let j=i+1;j<n;j++){tick();v=sub(v,mul(M[i][j],x[j]));}x[i]=div(v,M[i][i]);}
    return x;
  }
  function psd(A){
    const M=copyMatrix(A),n=M.length;
    for(let k=0;k<n;k++){
      tick();const sign=cmp(M[k][k],Z);if(sign<0)return false;
      if(sign===0){for(let j=k+1;j<n;j++){tick();if(M[k][j].n!==0n)return false;}continue;}
      for(let i=k+1;i<n;i++)for(let j=i;j<n;j++){
        tick();const v=sub(M[i][j],div(mul(M[i][k],M[k][j]),M[k][k]));M[i][j]=v;M[j][i]=v;
      }
    }return true;
  }
  function parseProblem(raw){
    const n=raw.q.length,m=raw.D.length;
    if(n<1||n>LIMIT.n||m<n||m>LIMIT.rows||raw.R.length!==n||raw.d.length!==m||
       raw.R.some(r=>r.length!==n)||raw.D.some(r=>r.length!==n))fail("invalid_input","problem_shape");
    const p={id:raw.id,n,m,q:raw.q.map(read),R:raw.R.map(r=>r.map(read)),D:raw.D.map(r=>r.map(read)),d:raw.d.map(read),mu:read(raw.mu)};
    if(cmp(p.mu,Z)<=0)fail("invalid_input","mu_not_positive");
    for(let i=0;i<n;i++)if(p.d[i].n!==0n)fail("invalid_input","nonzero_nonnegativity_rhs");
    for(let i=0;i<n;i++)for(let j=0;j<n;j++)if(cmp(p.D[i][j],i===j?neg(O):Z)!==0)fail("invalid_input","missing_nonnegativity_row");
    for(let i=0;i<n;i++)for(let j=0;j<n;j++){tick();if(cmp(p.R[i][j],p.R[j][i])!==0)fail("invalid_input","R_not_symmetric");}
    const reduced=p.R.map((r,i)=>r.map((x,j)=>i===j?sub(x,p.mu):x));
    if(!psd(reduced))fail("invalid_input","R_minus_muI_not_PSD");return p;
  }
  function value(p,a){return sub(dot(p.q,a),div(dot(a,matvec(p.R,a)),read("2")));}
  function slacks(p,a){return p.d.map((x,i)=>sub(x,dot(p.D[i],a)));}
  function residual(p,a,lambda){
    const Ra=matvec(p.R,a),out=[];
    for(let i=0;i<p.n;i++){let t=Z;for(let j=0;j<p.m;j++){tick();t=add(t,mul(p.D[j][i],lambda[j]));}out.push(sub(sub(p.q[i],Ra[i]),t));}
    return out;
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
    count("solves",LIMIT.solves);snapshot({stage:"parse_problem",problem:raw.id});const p=parseProblem(raw);
    let accepted=null,acceptedCount=0,subsetsSeen=0,independent=0,dependent=0;
    subsets(p.m,p.n,J=>{
      count("subsets",LIMIT.subsets);subsetsSeen++;snapshot({stage:"rank",problem:p.id,J});
      const DJ=J.map(i=>p.D[i]);if(rank(DJ,p.n)!==J.length){dependent++;retain(history,{problem:p.id,J,status:"dependent"});return;}
      independent++;const k=p.n+J.length;
      tick(k*k);const A=Array.from({length:k},()=>Array(k).fill(Z)),b=p.q.concat(J.map(i=>p.d[i]));
      for(let i=0;i<p.n;i++)for(let j=0;j<p.n;j++)A[i][j]=p.R[i][j];
      for(let r=0;r<J.length;r++)for(let c=0;c<p.n;c++){A[c][p.n+r]=p.D[J[r]][c];A[p.n+r][c]=p.D[J[r]][c];}
      snapshot({stage:"solve_KKT",problem:p.id,J});const x=linearSolve(A,b);
      if(x===null)fail("internal_inconsistency","independent_KKT_singular");
      const a=x.slice(0,p.n),lambda=Array(p.m).fill(Z);for(let r=0;r<J.length;r++)lambda[J[r]]=x[p.n+r];
      const s=slacks(p,a),e=residual(p,a,lambda);
      if(e.some(t=>t.n!==0n))fail("internal_inconsistency","nonzero_KKT_residual");
      if(lambda.some((v,j)=>mul(v,s[j]).n!==0n))fail("internal_inconsistency","nonzero_KKT_complementarity");
      const feasible=s.every(v=>cmp(v,Z)>=0),dual=lambda.every(v=>cmp(v,Z)>=0);
      const record={problem:p.id,J,status:feasible&&dual?"accepted":"rejected",a:vec(a),lambda:vec(lambda),slacks:vec(s),primal_feasible:feasible,dual_nonnegative:dual};
      snapshot({stage:"validated_candidate",...record});retain(history,record);
      if(feasible&&dual){
        acceptedCount++;if(accepted&&a.some((v,i)=>cmp(v,accepted.a[i])!==0))fail("internal_inconsistency","distinct_KKT_optima");
        if(!accepted)accepted={a,lambda,F:value(p,a),J};
      }
    });
    if(!accepted)fail("reference_failure","no_feasible_KKT_candidate");
    const result={p,...accepted,acceptedCount,subsetsSeen,independent,dependent};
    retain(completed,{problem:p.id,a:vec(result.a),F:str(result.F),subsets:subsetsSeen,independent,dependent,accepted:acceptedCount});
    snapshot({stage:"solve_complete",problem:p.id,a:vec(result.a),F:str(result.F)});return result;
  }

  function checkOptimum(r){
    const t=TRUTH.optima[r.p.id];eqv(r.p.id+":a",r.a,t.a);eq(r.p.id+":F",r.F,t.F);
    check(r.p.id+":subsets",r.subsetsSeen===t.subsets,{actual:r.subsetsSeen,expected:t.subsets});
    check(r.p.id+":accepted",r.acceptedCount>0,{accepted:r.acceptedCount});
  }
  function witness(r,raw,id){
    const lambda=raw.map(read),s=slacks(r.p,r.a),e=residual(r.p,r.a,lambda);
    eqv(id+":stationarity",e,Array(r.p.n).fill("0"));eq(id+":complementarity",dot(lambda,s),"0");
    check(id+":nonnegative",lambda.every(x=>cmp(x,Z)>=0)&&s.every(x=>cmp(x,Z)>=0));
  }
  function retainedSupport(id,J){return history.some(x=>x.problem===id&&x.status==="accepted"&&JSON.stringify(x.J)===JSON.stringify(J));}
  function localHamiltonian(){
    const r=INPUTS.hamiltonian;
    const h={pz:read(r.p_z),pr:read(r.p_r),H:read(r.H),b0:read(r.b0),B:r.B.map(read),S0:read(r.S0),S:r.S.map(read),
      c0:read(r.c0),c1:r.c1.map(read),Cc:r.Cc.map(x=>x.map(read)),lambda0:read(r.lambda0),ell:r.ell.map(read),gain:read(r.reset_gain)};
    const q=h.B.map((v,i)=>add(add(sub(mul(v,h.pz),mul(h.pr,h.c1[i])),mul(mul(h.S[i],h.S0),h.H)),mul(h.ell[i],h.gain)));
    const R=h.Cc.map((r,i)=>r.map((v,j)=>sub(mul(h.pr,v),mul(mul(h.S[i],h.S[j]),h.H))));
    const h0=add(add(sub(mul(h.b0,h.pz),mul(h.pr,h.c0)),div(mul(mul(h.S0,h.S0),h.H),read("2"))),mul(h.lambda0,h.gain));
    function direct(a){
      const cost=add(add(h.c0,dot(h.c1,a)),div(dot(a,matvec(h.Cc,a)),read("2")));
      const sigma=add(h.S0,dot(h.S,a)),lambda=add(h.lambda0,dot(h.ell,a));
      return add(add(sub(mul(add(h.b0,dot(h.B,a)),h.pz),mul(h.pr,cost)),div(mul(h.H,mul(sigma,sigma)),read("2"))),mul(lambda,h.gain));
    }return {q,R,h0,direct};
  }
  function cases(){
    snapshot({stage:"shared_noise_and_jump"});
    const h=localHamiltonian(),th=TRUTH.hamiltonian;
    eqv("Hamiltonian:q",h.q,th.q);for(let i=0;i<h.R.length;i++)eqv("Hamiltonian:R:"+i,h.R[i],th.R[i]);
    eq("Hamiltonian:h0",h.h0,th.h0);
    const shared=solveQP({...INPUTS.problems[0],q:vec(h.q),R:h.R.map(vec)});checkOptimum(shared);
    eq("Hamiltonian:direct_at_optimum",h.direct(shared.a),th.H_star);
    eq("Hamiltonian:compiled_at_optimum",add(shared.F,h.h0),th.H_star);
    eq("Hamiltonian:direct_audit_point",h.direct(th.audit_a.map(read)),th.audit_H);

    const zero=solveQP(INPUTS.problems[1]);checkOptimum(zero);witness(zero,TRUTH.degenerate2.lambda,"zero_budget_witness");
    check("zero_budget:required_support_retained",retainedSupport(zero.p.id,TRUTH.degenerate2.support));
    check("zero_budget:duplicate_rank_rejected",history.some(x=>x.problem===zero.p.id&&x.status==="dependent"&&JSON.stringify(x.J)===JSON.stringify(TRUTH.degenerate2.dependent_subset)));
    check("zero_budget:two_resource_multipliers",history.filter(x=>x.problem===zero.p.id&&x.status==="accepted").every(x=>x.lambda.slice(2).filter(v=>v!=="0").length>=2));

    const corner=solveQP(INPUTS.problems[2]);checkOptimum(corner);witness(corner,TRUTH.degenerate3.lambda,"three_coordinate_witness");
    const cornerRa=matvec(corner.p.R,corner.a);
    eqv("three_coordinate:gradient",corner.p.q.map((x,i)=>sub(x,cornerRa[i])),TRUTH.degenerate3.gradient);
    check("three_coordinate:first_support",retainedSupport(corner.p.id,TRUTH.degenerate3.support));
    check("three_coordinate:second_support",retainedSupport(corner.p.id,TRUTH.degenerate3.other_support));
    check("three_coordinate:resources_and_lower",history.filter(x=>x.problem===corner.p.id&&x.status==="accepted").every(x=>x.lambda.slice(3).filter(v=>v!=="0").length>=2&&x.lambda.slice(0,3).filter(v=>v!=="0").length>=1));

    const four=solveQP(INPUTS.problems[3]);checkOptimum(four);witness(four,TRUTH.four_output.lambda,"four_output_witness");
    const fourRa=matvec(four.p.R,four.a);
    eqv("four_output:gradient",four.p.q.map((x,i)=>sub(x,fourRa[i])),TRUTH.four_output.gradient);
    eqv("four_output:slacks",slacks(four.p,four.a),TRUTH.four_output.slacks);
    check("four_output:required_support_retained",retainedSupport(four.p.id,TRUTH.four_output.support));
    check("four_output:eight_dimensional_KKT_solved",history.some(x=>x.problem===four.p.id&&x.J.length===4&&x.status!=="dependent"));

    const rr=solveQP(INPUTS.problems[4]);checkOptimum(rr);
    const ah=INPUTS.residual.a.map(read),lh=INPUTS.residual.lambda.map(read),sh=slacks(rr.p,ah),eh=residual(rr.p,ah,lh),tr=TRUTH.residual;
    check("residual:primal_feasible",sh.every(x=>cmp(x,Z)>=0));check("residual:dual_nonnegative",lh.every(x=>cmp(x,Z)>=0));
    eq("residual:F_hat",value(rr.p,ah),tr.F_hat);eqv("residual:e",eh,tr.e);eqv("residual:slacks",sh,tr.slacks);
    const inv=linearSolve(rr.p.R,eh);if(inv===null)fail("internal_inconsistency","R_inverse_unresolved");
    const stationarity=div(dot(eh,inv),read("2")),complement=dot(lh,sh),bound=add(stationarity,complement),gap=sub(rr.F,value(rr.p,ah));
    eq("residual:stationarity_term",stationarity,tr.stationarity_term);eq("residual:complementarity_term",complement,tr.complementarity_term);
    eq("residual:mu_term",div(dot(eh,eh),mul(read("2"),rr.p.mu)),tr.stationarity_term);
    eq("residual:gap",gap,tr.gap);eq("residual:bound",bound,tr.bound);
    check("residual:omission_is_false",cmp(gap,stationarity)>0);check("residual:complete_bound",cmp(gap,bound)<=0);

    const gr=solveQP(INPUTS.problems[5]);checkOptimum(gr);
    const delta=INPUTS.grid.delta.map(read),ag=gr.a.map((a,i)=>{
      if(cmp(delta[i],Z)<=0)fail("invalid_input","grid_not_positive");
      const r=div(a,delta[i]);if(cmp(r,Z)<0)fail("invalid_input","grid_requires_nonnegative");
      return mul(delta[i],Q(idiv(r.n,r.d)));
    });
    const grRa=matvec(gr.p.R,gr.a),u=gr.a.map((a,i)=>sub(a,ag[i])),gradient=gr.p.q.map((x,i)=>sub(x,grRa[i]));
    const first=dot(gradient,u),quadratic=div(dot(u,matvec(gr.p.R,u)),read("2")),tg=TRUTH.grid;
    check("grid:feasible",slacks(gr.p,ag).every(x=>cmp(x,Z)>=0));
    eqv("grid:a",ag,tg.a);eqv("grid:u",u,tg.u);eq("grid:F",value(gr.p,ag),tg.F);
    eq("grid:gap",sub(gr.F,value(gr.p,ag)),tg.gap);eq("grid:first_order",first,tg.first_order);eq("grid:quadratic",quadratic,tg.quadratic);
    eq("grid:identity",add(first,quadratic),tg.gap);check("grid:first_order_positive",cmp(first,Z)>0);

    const dr=INPUTS.derivative,J=dr.active_rows,qd=dr.q_dot.map(read),Rd=dr.R_dot.map(r=>r.map(read)),Dd=dr.D_dot.map(r=>r.map(read)),dd=dr.d_dot.map(read);
    const gs=slacks(gr.p,gr.a);
    check("derivative:accepted_independent_branch",JSON.stringify(J)===JSON.stringify(gr.J));
    check("derivative:strict_multipliers",J.every(row=>cmp(gr.lambda[row],Z)>0&&gs[row].n===0n));
    check("derivative:strict_other_slacks",gs.every((v,i)=>J.includes(i)||cmp(v,Z)>0));
    const n=gr.p.n,k=n+J.length,AA=Array.from({length:k},()=>Array(k).fill(Z)),rhs=[];
    for(let i=0;i<n;i++){
      for(let j=0;j<n;j++)AA[i][j]=gr.p.R[i][j];
      let v=sub(qd[i],dot(Rd[i],gr.a));for(const row of J)v=sub(v,mul(Dd[row][i],gr.lambda[row]));rhs.push(v);
    }
    for(let r=0;r<J.length;r++){
      for(let i=0;i<n;i++){AA[i][n+r]=gr.p.D[J[r]][i];AA[n+r][i]=gr.p.D[J[r]][i];}
      rhs.push(sub(dd[J[r]],dot(Dd[J[r]],gr.a)));
    }
    snapshot({stage:"stable_branch_derivative",active_rows:J});
    const dx=linearSolve(AA,rhs);if(dx===null)fail("reference_failure","derivative_singular");
    eqv("derivative:a_dot",dx.slice(0,n),TRUTH.derivative.a_dot);eqv("derivative:lambda_dot",dx.slice(n),TRUTH.derivative.active_lambda_dot);
    const fd=add(sub(dot(gr.a,qd),div(dot(gr.a,matvec(Rd,gr.a)),read("2"))),dot(J.map(i=>gr.lambda[i]),rhs.slice(n)));
    eq("derivative:F_dot",fd,TRUTH.derivative.F_dot);

    const jc=INPUTS.jump_convention,pz=read(jc.p_z),ell=read(jc.ell),gain=read(jc.reset_gain),gamma=read(jc.gamma),b=read(jc.compensated_drift);
    const qCorrect=add(mul(b,pz),mul(ell,sub(gain,mul(pz,gamma)))),qWrong=add(mul(b,pz),mul(ell,gain));
    eq("compensated_jump:q",qCorrect,TRUTH.jump.correct_q);eq("mixed_jump:q",qWrong,TRUTH.jump.wrong_q);
    const correct=solveQP({...INPUTS.problems[6],q:[str(qCorrect)]});checkOptimum(correct);
    const wrong=solveQP({...INPUTS.problems[7],q:[str(qWrong)]});checkOptimum(wrong);
    eq("mixed_jump:actual_generator_at_wrong",value(correct.p,wrong.a),TRUTH.jump.correct_value_at_wrong);
    check("mixed_jump:wrong_choice_strictly_worse",cmp(value(correct.p,wrong.a),correct.F)<0);

    snapshot({stage:"negative_L_random_stop_counterexample"});count("exp_bounds",LIMIT.exp_bounds);
    const stop=INPUTS.stopping,alpha=read(stop.alpha),T=read(stop.T),tau=read(stop.tau),M=read(stop.M),ts=TRUTH.stopping;
    eq("stopping:exponent_tau",mul(alpha,tau),ts.exponent_at_tau);eq("stopping:exponent_T",mul(alpha,T),ts.exponent_at_T);
    const lo=add(add(O,O),read("1/2")),firstOmitted=read("1/6"),tail=div(firstOmitted,sub(O,read("1/4"))),hi=add(lo,tail);
    eq("stopping:exp1_lower",lo,ts.exp1_lower);eq("stopping:exp1_upper",hi,ts.exp1_upper);
    eq("stopping:exp_minus1_lower",div(O,hi),ts.exp_minus1_lower);eq("stopping:exp_minus1_upper",div(O,lo),ts.exp_minus1_upper);
    eq("stopping:Gamma_tau",M,ts.Gamma_tau);
    check("stopping:negative_L_bound_false",cmp(M,div(O,lo))>0);
    check("stopping:positive_omitted_tail",cmp(firstOmitted,Z)>0);
    const Lplus=cmp(alpha,Z)>0?alpha:Z;eq("stopping:corrected_exponent",mul(Lplus,T),"0");
    check("totals:qp_solves",work.solves===TRUTH.totals.qp_solves,{actual:work.solves,expected:TRUTH.totals.qp_solves});
    check("totals:subsets",work.subsets===TRUTH.totals.subsets,{actual:work.subsets,expected:TRUTH.totals.subsets});
    check("totals:exp_bounds",work.exp_bounds===TRUTH.totals.exp_bounds,{actual:work.exp_bounds,expected:TRUTH.totals.exp_bounds});
    check("totals:matrix_dimension",work.max_matrix_dimension===TRUTH.totals.max_matrix_dimension,{actual:work.max_matrix_dimension,expected:TRUTH.totals.max_matrix_dimension});
  }
  function finish(ok,error){
    const message=error?String(error.message||error):"";
    const result={schema:"ndu.exact_qp.result.v1",execution_id:ID,ok,
      first_error:error?{code:typeof error.code==="string"?error.code:"unexpected_error",message:message.slice(0,512),message_truncated:message.length>512}:null,
      scope:"Declared exact-rational reference only; no model, owner, H, Rust or old reference entry.",
      limits:LIMIT,work,completed,history,checks,current,
      counts:{completed_qp:completed.length,retained_candidates:history.length,checks:checks.length,failed_checks:checks.filter(x=>!x.ok).length},
      counter_scope:"Q normalization attempts/completions; wrapped integer arithmetic; explicit Q comparisons/GCD steps; structure ticks; actual operand/intermediate magnitude bits. Not all VM allocations or instructions."};
    if(byteLength(JSON.stringify(result))>LIMIT.result_bytes)throw new Error("result_byte_guard");
    return result;
  }
  try{
    if(executionId!==ID)fail("invalid_execution_id","fixed_execution_id_required");
    Z=Q(0n);O=Q(1n);
    if(INPUTS.problems.length!==LIMIT.solves)fail("invalid_input","fixed_problem_count");
    cases();snapshot({stage:"complete",mathematical_entry_calls:1});return finish(true,null);
  }catch(error){return finish(false,error);}
};
