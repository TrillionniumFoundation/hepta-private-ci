(() => {
  "use strict";
  let used = false;
  function run() {
    if (used) throw new Error("SINGLE_RUN_ALREADY_CONSUMED");
    used = true;
    const started = Date.now();
    const LIMIT = Object.freeze({
      wall_ms: 10000, rational_bits: 1024, intermediate_bits: 4096,
      rational_constructions: 150000, arithmetic_calls: 150000,
      gcd_iterations: 1000000, checks: 1024, output_ascii_bytes: 1000000
    });
    const counts = {
      rational_constructions:0, arithmetic_calls:0, gcd_iterations:0,
      candidate_coefficient_builds:0, candidate_matrix_builds:0,
      candidate_scan_calls:0, candidate_scan_cell_updates:0,
      reference_matrix_builds:0, reference_green_cell_integrals:0,
      reference_elementary_integrals:0, reference_renewal_solves:0,
      reference_stationary_solves:0, reference_gauss_jordan_solves:0,
      candidate_anchor_solves:0, candidate_stationary_updates:0,
      checks_attempted:0, checks_passed:0
    };
    const checks=[], groups=[], cases=[], notes={};
    function fail(code) { const e=new Error(code); e.code=code; throw e; }
    function tick() {
      if (Date.now()-started>LIMIT.wall_ms) fail("SOFTWARE_WALL_LIMIT");
      if (counts.rational_constructions>LIMIT.rational_constructions ||
          counts.arithmetic_calls>LIMIT.arithmetic_calls ||
          counts.gcd_iterations>LIMIT.gcd_iterations) fail("SOFTWARE_OPERATION_LIMIT");
    }
    function bits(x) { return (x<0n?-x:x).toString(2).length; }
    function R(n,d=1n) {
      counts.rational_constructions++; tick();
      if (typeof n!=="bigint" || typeof d!=="bigint") fail("RATIONAL_TYPE");
      if (d===0n) fail("ZERO_DENOMINATOR");
      if (bits(n)>LIMIT.intermediate_bits || bits(d)>LIMIT.intermediate_bits) fail("INTERMEDIATE_BIT_LIMIT");
      if (d<0n) { n=-n; d=-d; }
      let a=n<0n?-n:n, b=d;
      while(b!==0n) { counts.gcd_iterations++; tick(); const t=a%b; a=b; b=t; }
      const out={n:n/a,d:d/a};
      if(bits(out.n)>LIMIT.rational_bits || bits(out.d)>LIMIT.rational_bits) fail("RATIONAL_BIT_LIMIT");
      return out;
    }
    function add(a,b) { counts.arithmetic_calls++; return R(a.n*b.d+b.n*a.d,a.d*b.d); }
    function sub(a,b) { counts.arithmetic_calls++; return R(a.n*b.d-b.n*a.d,a.d*b.d); }
    function mul(a,b) { counts.arithmetic_calls++; return R(a.n*b.n,a.d*b.d); }
    function div(a,b) { counts.arithmetic_calls++; return R(a.n*b.d,a.d*b.n); }
    function eq(a,b) { return a.n===b.n && a.d===b.d; }
    function gt0(a) { return a.n>0n; }
    function nz(a) { return a.n!==0n; }
    function p2(k) {
      if(!Number.isInteger(k) || k< -32 || k>32) fail("POWER_EXPONENT_BOUND");
      return k>=0 ? R(1n<<BigInt(k)) : R(1n,1n<<BigInt(-k));
    }
    function wire(x) {
      if(x && typeof x==="object" && typeof x.n==="bigint" && typeof x.d==="bigint")
        return x.n.toString()+"/"+x.d.toString();
      if(Array.isArray(x)) return x.map(wire);
      if(x && typeof x==="object") {
        const out={}; for(const k of Object.keys(x)) out[k]=wire(x[k]); return out;
      }
      return x;
    }
    function check(id,pass) {
      tick(); counts.checks_attempted++;
      if(counts.checks_attempted>LIMIT.checks) fail("CHECK_COUNT_LIMIT");
      checks.push({id,passed:!!pass});
      if(!pass) fail("CHECK_FAILED:"+id);
      counts.checks_passed++;
    }
    function sameVector(a,b,id) {
      check(id+".length",a.length===b.length);
      for(let i=0;i<a.length;i++) check(id+"."+i,eq(a[i],b[i]));
    }
    function sameMatrix(a,b,id) {
      check(id+".rows",a.length===b.length);
      for(let i=0;i<a.length;i++) sameVector(a[i],b[i],id+".row"+i);
    }
    function dot(a,b) {
      if(a.length!==b.length || a.length>4) fail("DOT_DIMENSION");
      let t=R(0n); for(let i=0;i<a.length;i++) t=add(t,mul(a[i],b[i])); return t;
    }
    function sum(a) { let t=R(0n); for(const v of a) t=add(t,v); return t; }
    function transpose(a) { return a[0].map((_,j)=>a.map(row=>row[j])); }
    function basis(j) { return [0,1,2,3].map(i=>R(i===j?1n:0n)); }
    function group(id,f) {
      const before=counts.checks_passed;
      const record={id,passed:false,status:"started",checks:0}; groups.push(record);
      try { f(); record.passed=true; record.status="passed"; }
      catch(error) { record.status="failed"; throw error; }
      finally { record.checks=counts.checks_passed-before; }
    }
    let result;
    try {
      const zero=R(0n), one=R(1n), two=R(2n), half=R(1n,2n);
      const nodes=[1,3,4], d=R(1n,4n);
      notes.physical_input={
        D:one,beta:one,clock_s:one,q:two,gamma:R(3n),a_minus:one,a_plus:two,
        h_ln2:one,age_ln2:half,reset0_ln2:one,reset1_ln2:R(3n),reset_mid_ln2:two,
        activity_intervals_ln2:[[zero,two],[two,R(4n)],[R(4n),null]],
        node_order:["A:ln2","A:3ln2","A:4ln2","R:ln2/2"],
        projection:"two activity midpoints; full tail at 4ln2; one age midpoint",
        q_resolvent_only:true,fixed_T_model:false
      };
      function scanCoefficients() {
        counts.candidate_coefficient_builds++;
        const em=R(1n,2n),ep=R(3n,8n),cells=[];
        for(let l=0;l<4;l++) cells.push({
          left_ln2:l,right_ln2:l+1,input_index:l<2?0:1,
          a_decay:p2(-1),b_decay:p2(-2),E_minus:em,E_plus:ep,
          C:sub(em,mul(p2(-1-3*l),ep))
        });
        return {cells,kernel_scale:R(1n,3n),tail_scale:half,d:p2(-2),
          G_scale:R(3n,8n),age_H_scale:R(1n,4n),age_reset_scale:p2(-1)};
      }
      const coeff=scanCoefficients(); notes.candidate_coefficients=coeff;
      function candidateScan(w) {
        counts.candidate_scan_calls++;
        const P=[zero],S=new Array(5);
        for(let l=0;l<4;l++) {
          counts.candidate_scan_cell_updates++;
          const c=coeff.cells[l];
          P.push(add(mul(c.a_decay,P[l]),mul(c.C,w[c.input_index])));
        }
        S[4]=mul(coeff.tail_scale,w[2]);
        for(let l=3;l>=0;l--) {
          counts.candidate_scan_cell_updates++;
          const c=coeff.cells[l];
          S[l]=add(mul(c.E_plus,w[c.input_index]),mul(c.b_decay,S[l+1]));
        }
        const F=P.map((v,x)=>mul(coeff.kernel_scale,add(v,mul(sub(one,p2(-3*x)),S[x]))));
        return {P,S,F};
      }
      function candidateMatrix(kind,reset,probability) {
        counts.candidate_matrix_builds++;
        const columns=[],traces=[];
        for(let j=0;j<4;j++) {
          const w=basis(j),scan=candidateScan(w),G=mul(coeff.G_scale,w[3]);
          let fbar,ellbar;
          if(kind==="deterministic") {
            fbar=scan.F[reset]; ellbar=p2(-reset);
          } else if(kind==="random_reset_extension") {
            fbar=add(mul(sub(one,probability),scan.F[1]),mul(probability,scan.F[3]));
            ellbar=add(mul(sub(one,probability),p2(-1)),mul(probability,p2(-3)));
          } else fail("CANDIDATE_MODEL_KIND");
          const B=sub(one,mul(coeff.d,ellbar));
          const reset_value=div(add(fbar,mul(ellbar,G)),B);
          const out=nodes.map(x=>mul(two,add(scan.F[x],mul(p2(-x),add(G,mul(coeff.d,reset_value))))));
          out.push(mul(two,add(mul(coeff.age_H_scale,w[3]),mul(coeff.age_reset_scale,reset_value))));
          columns.push(out);
          traces.push({input:w,P:scan.P,S:scan.S,F:scan.F,G,ellbar,B,reset_value,output:out});
        }
        return {Q:transpose(columns),traces};
      }

      // Independent reference: direct integrals of R19 Eq. (6), no scan calls.
      function elementaryIntegral(k,l,u) {
        counts.reference_elementary_integrals++;
        if(k!==1 && k!==-2) fail("REFERENCE_EXPONENT_KIND");
        if(k===1 && u===null) fail("REFERENCE_DIVERGENT_INTEGRAL");
        const hi=u===null ? zero : p2(k*u);
        return div(sub(hi,p2(k*l)),R(BigInt(k)));
      }
      function greenCell(x,l,u) {
        counts.reference_green_cell_integrals++;
        let first=zero;
        if(l<x) {
          const hi=u===null ? x : Math.min(x,u);
          if(hi>l) first=add(first,mul(p2(-x),elementaryIntegral(1,l,hi)));
        }
        if(u===null || u>x) {
          const lo=Math.max(l,x);
          if(u===null || lo<u)
            first=add(first,mul(p2(2*x),elementaryIntegral(-2,lo,u)));
        }
        const image=mul(p2(-x),elementaryIntegral(-2,l,u));
        return div(sub(first,image),R(3n));
      }
      // Reference Gauss-Jordan eliminates above and below each normalized pivot.
      function referenceSolve(A,b) {
        counts.reference_gauss_jordan_solves++;
        const n=A.length;
        if(n<1 || n>4 || b.length!==n || A.some(r=>r.length!==n))
          fail("REFERENCE_SYSTEM_DIMENSION");
        const a=A.map((r,i)=>r.slice().concat([b[i]]));
        for(let col=0;col<n;col++) {
          let pivot=col;
          while(pivot<n && !nz(a[pivot][col])) pivot++;
          if(pivot===n) fail("REFERENCE_SINGULAR_SYSTEM");
          if(pivot!==col) { const t=a[col]; a[col]=a[pivot]; a[pivot]=t; }
          const p=a[col][col];
          for(let j=0;j<=n;j++) a[col][j]=div(a[col][j],p);
          for(let i=0;i<n;i++) if(i!==col) {
            const f=a[i][col];
            for(let j=0;j<=n;j++) a[i][j]=sub(a[i][j],mul(f,a[col][j]));
          }
        }
        return a.map(r=>r[n]);
      }
      function referenceMatrix(kind,reset,probability) {
        counts.reference_matrix_builds++;
        const intervals=[[0,2],[2,4],[4,null]];
        const K=[0,1,2,3,4].map(x=>intervals.map(([l,u])=>greenCell(x,l,u)));
        const columns=[],traces=[];
        for(let j=0;j<4;j++) {
          const w=basis(j),F=K.map(row=>dot(row,w.slice(0,3)));
          const G=mul(div(sub(one,p2(-2)),two),w[3]);
          const ageH=mul(div(sub(one,p2(-1)),two),w[3]);
          let A,b,sol,continuation;
          counts.reference_renewal_solves++;
          if(kind==="deterministic") {
            const ell=p2(-reset);
            A=[[sub(one,mul(p2(-2),ell))]];
            b=[add(F[reset],mul(ell,G))];
            sol=referenceSolve(A,b); continuation=sol[0];
          } else if(kind==="random_reset_extension") {
            const weights=[sub(one,probability),probability], locations=[1,3];
            A=locations.map((a,i)=>weights.map((weight,k)=>
              sub(i===k?one:zero,mul(mul(p2(-2),p2(-a)),weight))));
            b=locations.map(a=>add(F[a],mul(p2(-a),G)));
            sol=referenceSolve(A,b); continuation=dot(weights,sol);
          } else fail("REFERENCE_MODEL_KIND");
          const out=[1,3,4].map(x=>mul(two,
            add(add(F[x],mul(p2(-x),G)),mul(mul(p2(-x),p2(-2)),continuation))));
          out.push(mul(two,add(ageH,mul(p2(-1),continuation))));
          columns.push(out);
          traces.push({input:w,F,G,ageH,renewal_A:A,renewal_b:b,
            renewal_solution:sol,continuation,output:out});
        }
        return {Q:transpose(columns),green_coefficients:K,traces};
      }
      function referenceStationary(Q) {
        counts.reference_stationary_solves++;
        const A=[];
        for(let j=0;j<3;j++) A.push(Q.map((row,i)=>sub(row[j],i===j?one:zero)));
        A.push([one,one,one,one]);
        const b=[zero,zero,zero,one],pi=referenceSolve(A,b);
        return {A,b,pi};
      }
      // Candidate anchor: separate forward elimination and back substitution.
      function candidateAnchorSolve(A,b) {
        counts.candidate_anchor_solves++;
        if(A.length!==4 || b.length!==4 || A.some(row=>row.length!==4))
          fail("CANDIDATE_ANCHOR_DIMENSION");
        const a=A.map(r=>r.slice()),rhs=b.slice();
        for(let k=0;k<4;k++) {
          let p=k; while(p<4 && !nz(a[p][k])) p++;
          if(p===4) fail("CANDIDATE_SINGULAR_ANCHOR");
          if(p!==k) {
            const row=a[k]; a[k]=a[p]; a[p]=row;
            const val=rhs[k]; rhs[k]=rhs[p]; rhs[p]=val;
          }
          for(let i=k+1;i<4;i++) {
            const factor=div(a[i][k],a[k][k]);
            for(let j=k;j<4;j++) a[i][j]=sub(a[i][j],mul(factor,a[k][j]));
            rhs[i]=sub(rhs[i],mul(factor,rhs[k]));
          }
        }
        const x=[zero,zero,zero,zero];
        for(let i=3;i>=0;i--) {
          let v=rhs[i];
          for(let j=i+1;j<4;j++) v=sub(v,mul(a[i][j],x[j]));
          x[i]=div(v,a[i][i]);
        }
        return x;
      }
      function stationaryChecks(Q,pi,id) {
        check(id+".normalization",eq(sum(pi),one));
        for(let i=0;i<4;i++) check(id+".positive."+i,gt0(pi[i]));
        for(let j=0;j<4;j++)
          check(id+".stationary."+j,eq(dot(pi,Q.map(row=>row[j])),pi[j]));
      }
      let u,v,vMid,basePi,response,alpha,piU,sMix;
      const data={};
      group("g1_fixed_physical_parameters_and_positive_scan_coefficients",()=>{
        const P=notes.physical_input;
        check("gamma_squared",eq(mul(P.gamma,P.gamma),
          add(mul(P.beta,P.beta),mul(mul(mul(R(4n),P.D),P.q),P.clock_s))));
        check("gamma_positive",gt0(P.gamma));
        check("a_minus",eq(div(sub(P.gamma,P.beta),mul(two,P.D)),P.a_minus));
        check("a_plus",eq(div(add(P.gamma,P.beta),mul(two,P.D)),P.a_plus));
        check("decay_qh",eq(coeff.d,R(1n,4n)));
        check("decay_remaining_age",eq(coeff.age_reset_scale,half));
        sameVector(coeff.cells.map(c=>c.C),
          [R(5n,16n),R(61n,128n),R(509n,1024n),R(4093n,8192n)],"positive_C_exact");
        for(let i=0;i<4;i++) check("positive_C."+i,gt0(coeff.cells[i].C));
        check("tail_is_included",eq(coeff.tail_scale,half));
        check("G_full_age",eq(coeff.G_scale,R(3n,8n)));
        check("H_existing_age",eq(coeff.age_H_scale,R(1n,4n)));
        check("tail_covers_all_resets",4>=3 && 4>=2 && 4>=1);
      });
      group("g2_scan_vs_direct_green_and_independent_renewal",()=>{
        const specs=[
          {id:"reset_a0",kind:"deterministic",a:1,p:null},
          {id:"reset_a1",kind:"deterministic",a:3,p:null},
          {id:"reset_mid",kind:"deterministic",a:2,p:null},
          {id:"random_reset_extension",kind:"random_reset_extension",a:null,p:half}
        ];
        for(const spec of specs) {
          const c=candidateMatrix(spec.kind,spec.a,spec.p);
          const r=referenceMatrix(spec.kind,spec.a,spec.p);
          const record={id:spec.id,kind:spec.kind,reset_ln2:spec.a,probability:spec.p,
            candidate:c,reference:r};
          cases.push(record); data[spec.id]=record;
          sameMatrix(c.Q,r.Q,spec.id+".matrix");
          for(let i=0;i<4;i++) {
            check(spec.id+".mass."+i,eq(sum(c.Q[i]),one));
            for(let j=0;j<4;j++) check(spec.id+".positive."+i+"."+j,gt0(c.Q[i][j]));
          }
          for(let x=0;x<=4;x++) {
            const target=div(sub(one,p2(-x)),two);
            check(spec.id+".killed_mass."+x,eq(sum(r.green_coefficients[x]),target));
            check(spec.id+".scan_mass."+x,eq(sum(c.traces.map(t=>t.F[x])),target));
          }
          for(let j=0;j<4;j++) {
            const tr=c.traces[j];
            check(spec.id+".positive_reset_denominator."+j,gt0(tr.B));
            sameVector(tr.F,r.traces[j].F,spec.id+".killed_coefficients."+j);
            check(spec.id+".renewal_value."+j,eq(tr.reset_value,r.traces[j].continuation));
          }
        }
        const expectedQ0=[
          [R(41n,84n),R(5n,64n),R(1n,192n),R(3n,7n)],
          [R(19n,84n),R(7n,12n),R(1n,12n),R(3n,28n)],
          [R(19n,168n),R(1n,2n),R(1n,3n),R(3n,56n)],
          [R(41n,168n),R(5n,128n),R(1n,384n),R(5n,7n)]
        ];
        notes.hand_derived_Q0=expectedQ0;
        sameMatrix(data.reset_a0.candidate.Q,expectedQ0,"hand_Q0");
      });

      group("g3_true_endpoint_rank_one_and_mass",()=>{
        u=[mul(d,p2(-1)),mul(d,p2(-3)),mul(d,p2(-4)),p2(-1)];
        v=data.reset_a1.candidate.traces.map((t,j)=>
          mul(two,sub(t.reset_value,data.reset_a0.candidate.traces[j].reset_value)));
        vMid=data.reset_mid.candidate.traces.map((t,j)=>
          mul(two,sub(t.reset_value,data.reset_a0.candidate.traces[j].reset_value)));
        sameVector(u,[R(1n,8n),R(1n,32n),R(1n,64n),half],"u_exact");
        sameVector(v,[R(-176n,651n),R(97n,186n),R(5n,62n),R(-72n,217n)],"v_exact");
        sameVector(vMid,[R(-4n,105n),R(1n,4n),R(1n,60n),R(-8n,35n)],"v_mid_exact");
        check("v_mass_zero",eq(sum(v),zero));
        check("v_mid_mass_zero",eq(sum(vMid),zero));
        check("rank_exactly_one_nonzero_v",v.some(nz));
        for(let i=0;i<4;i++) {
          check("u_positive."+i,gt0(u[i]));
          for(let j=0;j<4;j++)
            check("endpoint_outer_product."+i+"."+j,
              eq(sub(data.reset_a1.candidate.Q[i][j],data.reset_a0.candidate.Q[i][j]),mul(u[i],v[j])));
        }
        notes.rank_one={u,v,v_mid:vMid,declared_safe_chord_domain:[zero,one],
          domain_reason:"both endpoint matrices entrywise strictly positive; convex combinations remain positive"};
      });
      function candidateStationaryUpdate(amplitude) {
        counts.candidate_stationary_updates++;
        const denominator=sub(one,mul(amplitude,alpha));
        if(!gt0(denominator)) fail("CANDIDATE_STATIONARY_DENOMINATOR");
        const response_scale=div(mul(amplitude,piU),denominator);
        return {amplitude,denominator,response_scale,
          pi:basePi.map((x,i)=>add(x,mul(response_scale,response[i])))};
      }
      group("g4_independent_stationary_reference_and_endpoint_update",()=>{
        for(const record of cases) {
          record.stationary_reference=referenceStationary(record.reference.Q);
          stationaryChecks(record.reference.Q,record.stationary_reference.pi,record.id+".reference_pi");
        }
        basePi=data.reset_a0.stationary_reference.pi;
        const Q0=data.reset_a0.candidate.Q;
        const H=Q0.map((row,i)=>row.map((x,j)=>add(sub(i===j?one:zero,x),basePi[j])));
        const A=transpose(H);
        response=candidateAnchorSolve(A,v);
        for(let i=0;i<4;i++) check("anchor_equation."+i,eq(dot(A[i],response),v[i]));
        check("response_zero_sum",eq(sum(response),zero));
        for(let j=0;j<4;j++) check("response_poisson."+j,
          eq(dot(response,Q0.map((row,i)=>sub(i===j?one:zero,row[j]))),v[j]));
        alpha=dot(response,u); piU=dot(basePi,u);
        const endpoint=candidateStationaryUpdate(one);
        check("endpoint_denominator_positive",gt0(endpoint.denominator));
        sameVector(endpoint.pi,data.reset_a1.stationary_reference.pi,"endpoint_pi_update");
        stationaryChecks(data.reset_a1.reference.Q,endpoint.pi,"endpoint_formula_pi");
        notes.anchor={baseline_pi:basePi,H,transpose_H:A,rhs:v,response,alpha,pi_u:piU,
          baseline_pi_source:"independent reference stationary solve of Q0; baseline is explicit input to update",
          candidate_solver:"forward elimination and back substitution; reference uses Gauss-Jordan"};
        notes.endpoint_stationary_update=endpoint;
      });
      group("g5_real_midpoint_is_not_any_endpoint_chord",()=>{
        const minor=sub(mul(v[0],vMid[1]),mul(v[1],vMid[0]));
        check("fixed_noncollinearity_minor",eq(minor,R(-466n,9765n)));
        check("minor_nonzero",nz(minor));
        const halfChord=data.reset_a0.candidate.Q.map((row,i)=>
          row.map((x,j)=>add(x,mul(half,mul(u[i],v[j])))));
        check("real_midpoint_differs_from_half_chord",
          !eq(data.reset_mid.candidate.Q[0][0],halfChord[0][0]));
        const minorFromMatrices=sub(
          mul(sub(data.reset_a1.reference.Q[0][0],data.reset_a0.reference.Q[0][0]),
              sub(data.reset_mid.reference.Q[0][1],data.reset_a0.reference.Q[0][1])),
          mul(sub(data.reset_a1.reference.Q[0][1],data.reset_a0.reference.Q[0][1]),
              sub(data.reset_mid.reference.Q[0][0],data.reset_a0.reference.Q[0][0])));
        check("independent_matrix_minor",eq(minorFromMatrices,mul(mul(u[0],u[0]),minor)));
        check("independent_matrix_minor_nonzero",nz(minorFromMatrices));
        notes.midpoint_counterexample={physical_reset_ln2:two,minor,
          first_row_matrix_minor:minorFromMatrices,half_chord:halfChord,
          conclusion:"the true deterministic reset midpoint is not on the entire affine endpoint matrix line",
          not_a_runtime_failure:true};
      });
      group("g6_explicit_random_reset_extension_and_probability_map",()=>{
        const B0=sub(one,mul(d,p2(-1))),B1=sub(one,mul(d,p2(-3)));
        const p=half,Bp=add(mul(sub(one,p),B0),mul(p,B1));
        sMix=div(mul(p,B1),Bp);
        sameVector([B0,B1,Bp],[R(7n,8n),R(31n,32n),R(59n,64n)],"mixture_denominators");
        check("mixture_chord_coordinate",eq(sMix,R(31n,59n)));
        check("mix_s_positive",gt0(sMix));
        check("mix_s_below_one",gt0(sub(one,sMix)));
        check("mix_s_not_p",!eq(sMix,p));
        const recoveredP=div(mul(sMix,B0),add(mul(sub(one,sMix),B1),mul(sMix,B0)));
        check("inverse_probability_map",eq(recoveredP,p));
        const chord=data.reset_a0.candidate.Q.map((row,i)=>
          row.map((x,j)=>add(x,mul(sMix,mul(u[i],v[j])))));
        sameMatrix(chord,data.random_reset_extension.reference.Q,"random_renewal_vs_chord");
        const naive=data.reset_a0.candidate.Q.map((row,i)=>
          row.map((x,j)=>add(x,mul(p,mul(u[i],v[j])))));
        check("p_is_not_s_at_matrix_level",!eq(naive[0][0],chord[0][0]));
        const mixedPi=candidateStationaryUpdate(sMix);
        sameVector(mixedPi.pi,data.random_reset_extension.stationary_reference.pi,"mixed_pi_update");
        stationaryChecks(data.random_reset_extension.reference.Q,mixedPi.pi,"mixed_formula_pi");
        notes.random_reset_extension={p,B0,B1,Bp,s:sMix,recovered_p:recoveredP,
          chord,naive_p_chord:naive,stationary_update:mixedPi,
          original_deterministic_reset_contract:false,
          condition:"each completed refractory period independently selects a0 or a1 with the fixed declared probability"};
      });
      const expectedSemanticCounts={
        candidate_coefficient_builds:1,candidate_matrix_builds:4,
        candidate_scan_calls:16,candidate_scan_cell_updates:128,
        reference_matrix_builds:4,reference_green_cell_integrals:60,
        reference_elementary_integrals:128,reference_renewal_solves:16,
        reference_stationary_solves:4,reference_gauss_jordan_solves:20,
        candidate_anchor_solves:1,candidate_stationary_updates:2
      };
      for(const k of Object.keys(expectedSemanticCounts))
        check("semantic_count."+k,counts[k]===expectedSemanticCounts[k]);
      check("completed_group_count",groups.length===6);
      notes.expected_semantic_counts=expectedSemanticCounts;
      result={schema:"hepta.r19.reset-rank-one.exact-controls.v1",accepted:true,
        protocol_id:"r19-reset-four-state-exact-v8-candidate001",
        groups,checks,counts,cases,notes};
    } catch(error) {
      result={schema:"hepta.r19.reset-rank-one.exact-controls.v1",accepted:false,
        protocol_id:"r19-reset-four-state-exact-v8-candidate001",
        error:{code:String(error.code||"UNEXPECTED_ERROR"),message:String(error.message||error).slice(0,512)},
        groups,checks,counts,cases,notes};
    }
    const out=wire(result);
    out.qualifications={
      this_control_invocations:1,original_R19_program_calls:0,native_calls:0,
      model_calls:0,training_calls:0,owner_writes:0,production_adoptions:0,
      fixed_T_simulations:0,real_user_trajectories:0
    };
    out.resources={
      software_limits:LIMIT,
      linux_cpu_limit_enforced:false,linux_address_space_limit_enforced:false,
      cpu_measurement_available:false,rss_measurement_available:false,
      candidate_and_reference_share_only_rational_arithmetic_and_fixed_inputs:true
    };
    out.timing={
      date_now_elapsed_ms:Date.now()-started,
      scope:"run entry through wire conversion; excludes final JSON length check, return, factory evaluation and orchestration",
      clock_monotonic_guarantee:false
    };
    const encoded=JSON.stringify(out);
    if(encoded.length>LIMIT.output_ascii_bytes) {
      return {schema:out.schema,accepted:false,protocol_id:out.protocol_id,
        error:{code:"OUTPUT_ASCII_LIMIT",encoded_length:encoded.length},
        groups:out.groups,checks:out.checks,counts:out.counts,
        qualifications:out.qualifications,resources:out.resources,timing:out.timing,
        bulk_numeric_notes_omitted_due_to_predeclared_output_cap:true};
    }
    return out;
  }
  return Object.freeze({run});
})()
