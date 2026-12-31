/* Exact saved-trace reviewer. No H, square root, model, or baseline execution.
   Call verifySavedSeeded with the complete parsed original reports and freeze.
   The already qualified strict_h v2 H-enclosure theorem remains an assumption. */
function verifySavedSeeded(actual, inputs, freeze, oldV2, g002, outer) {
  let checks = 0, completedSteps = 0, accepted = 0, rejected = 0;
  const need = (v, label) => { checks++; if (!v) throw Error(label); };
  const abs = x => x < 0n ? -x : x;
  const gcd = (a,b) => { a=abs(a); b=abs(b); while(b) { const t=a%b; a=b; b=t; } return a; };
  const Q = (n,d=1n) => { need(d!==0n,"nonzero rational denominator"); if(d<0n){n=-n;d=-d;} const g=gcd(n,d); return {n:n/g,d:d/g}; };
  const add = (a,b) => Q(a.n*b.d+b.n*a.d,a.d*b.d);
  const sub = (a,b) => Q(a.n*b.d-b.n*a.d,a.d*b.d);
  const mul = (a,b) => Q(a.n*b.n,a.d*b.d);
  const div = (a,b) => Q(a.n*b.d,a.d*b.n);
  const cmp = (a,b) => {const d=a.n*b.d-b.n*a.d;return d<0n?-1:d>0n?1:0;};
  const eq = (a,b) => cmp(a,b)===0;
  const lo = (a,b) => cmp(a,b)<=0?a:b, hi = (a,b) => cmp(a,b)>=0?a:b;
  const Z=Q(0n), ONE=Q(1n), TWO=Q(2n), FOUR=Q(4n), MINUS4=Q(-4n);
  const pair = p => {need(Array.isArray(p)&&p.length===2&&p.every(x=>typeof x==="string"),"fraction pair");
    const q=Q(BigInt(p[0]),BigInt(p[1])); need(q.n.toString()===p[0]&&q.d.toString()===p[1],"canonical rational"); return q;};
  const packed = q => [q.n.toString(),q.d.toString()];
  const canonical = x => Array.isArray(x)?x.map(canonical):(x&&typeof x==="object"?
    Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x);
  const same = (a,b,label) => need(JSON.stringify(canonical(a))===JSON.stringify(canonical(b)),label);
  const sameQ = (p,q,label) => need(eq(pair(p),q),label);
  const band = p => {need(Array.isArray(p)&&p.length===2,"band");const r=p.map(pair);need(cmp(r[0],r[1])<=0,"ordered band");return r;};
  const sameBand = (p,b,label) => {sameQ(p[0],b[0],label+" lower");sameQ(p[1],b[1],label+" upper");};
  const word = text => {need(typeof text==="string"&&/^[0-9a-f]{16}$/.test(text),"binary64 word");
    const bits=BigInt("0x"+text), e=Number((bits>>52n)&2047n), f=bits&((1n<<52n)-1n);
    need(e!==2047,"finite anchor");const sign=bits>>63n?-1n:1n, s=e===0?f:(1n<<52n)+f;
    const shift=e===0?-1074:e-1075;return shift<0?Q(sign*s,1n<<BigInt(-shift)):Q(sign*(s<<BigInt(shift)));};
  const floor = q => q.n>=0n?q.n/q.d:-((-q.n+q.d-1n)/q.d);
  const ceil = q => -floor(Q(-q.n,q.d));
  const rounded = (q,scale,lower) => Q(lower?floor(mul(q,Q(scale))):ceil(mul(q,Q(scale))),scale);
  const bits = q => Math.max(abs(q.n).toString(2).length,q.d.toString(2).length);
  const displacement = (d,m,M,lower) => div(d,lower?(d.n<0n?m:M):(d.n<0n?M:m));
  const getPath = (obj,path) => path.replace(/^report\./,"").split(".").reduce((v,k)=>v[k],obj);
  need(actual.schema==="strict-seeded-H-fixed36-qualification-v1"&&actual.status==="QUALIFIED_SEEDED_H_36","actual schema/status");
  need(actual.primary_error===null&&actual.integrity_error===null,"no hidden primary or integrity error");
  need(actual.rows.length===36&&inputs.cases.length===36,"complete fixed menu");
  same(actual.input_sources,inputs.old_sources,"retained scientific source identities");
  same(actual.source_before,actual.source_after,"source before/after");
  const expectedSources=Object.fromEntries(freeze.files.map(f=>[f.name,[f.bytes,f.sha256]]));
  same(actual.source_before,expectedSources,"complete source freeze join");
  for(const k of ["old_inverse_calls_reexecuted","risk_sqrt_or_isqrt_calls","new_model_calls","provider_calls"])need(actual[k]===0,"zero "+k);
  const totals={old_H:0,new_H:0,old_grid:0,new_grid:0,paired:0,all_H:0};
  const rows=[], slower=[], g002Rows=[];
  for(let cindex=0;cindex<inputs.cases.length;cindex++) {
    const c=inputs.cases[cindex], row=actual.rows[cindex], j=row.journal;
    need(row.id===c.id,"frozen row order");same(row.input,c,"frozen full case");
    need(j.target===c.target&&j.output_bits===c.q&&j.anchor_word===c.anchor_word,"journal input identity");
    if(j.work)totals.all_H+=j.work.h_calls;
    if(c.expect==="REJECTED") {
      need(row.status==="REJECTED"&&row.error===c.error&&row.error_type==="IntervalFailure","exact refusal");
      need(j.status==="FAILED"&&j.error===c.error&&j.error_type===row.error_type,"complete refused prefix");
      need(j.h_anchor_calls_started===0&&j.h_anchor_calls_completed===0&&j.steps.length===0,"fixed refusals precede anchor");
      if(c.id==="rejection:uncertified_domain") {
        const hb=band(j.domain.h_interval);
        need(j.domain.method==="STRICT_H_AT_MINUS_FOUR"&&j.domain.additional_h_calls===1&&j.domain.status==="COMPLETE","refused domain trace");
        need(cmp(pair(c.rhs[0]),hb[1])<0&&j.work.h_calls===1,"refused domain predicate");
      } else if(j.work) need(j.work.h_calls===0,"no undocumented rejected H call");
      rejected++;rows.push({id:c.id,status:"REJECTED",error:row.error});continue;
    }
    const out=row.result, rhs=c.rhs.map(pair), tolerance=Q(1n,1n<<BigInt(c.q)), scale=1n<<BigInt(c.q+24);
    need(Number.isInteger(c.q)&&c.q>=16&&c.q<=128,"q contract");
    need(rhs.every(x=>bits(x)<=2048)&&cmp(rhs[0],rhs[1])<=0,"external fraction contract");
    const A=c.target==="SOURCE_COEFFICIENT_REAL_LIFT"?word("3ff051eb851eb852"):
      (need(c.target==="PROFILE_PARAMETER_REAL_LIFT","explicit H target"),add(ONE,word("3f947ae147ae147b")));
    const B=word("3f747ae147ae147b"), m=sub(A,B), anchor=word(c.anchor_word);
    need(cmp(m,ONE)>0&&cmp(A,TWO)<0&&cmp(B,Z)>0&&cmp(B,Q(1n,128n))<0,"fixed profile bounds");
    need(cmp(MINUS4,anchor)<=0&&cmp(anchor,Z)<=0,"negative anchor");
    need(cmp(sub(rhs[1],rhs[0]),div(mul(m,tolerance),FOUR))<=0&&cmp(rhs[1],Z)<=0,"RHS width/sign");
    sameQ(j.anchor_exact,anchor,"exact saved anchor");
    sameQ(j.slope_low,m,"slope lower");sameQ(j.slope_high_negative_domain,A,"negative-domain slope upper");
    sameQ(j.tolerance,tolerance,"journal tolerance");
    need(row.status===out.status&&out.status==="ENCLOSED"&&j.status==="ENCLOSED","accepted status");
    need(out.target===c.target&&out.anchor_word===c.anchor_word,"target/anchor preserved");
    same(out.rhs,c.rhs,"same actual RHS");same(j.rhs,c.rhs,"same journal RHS");
    same(j.result,out,"full retained result duplicate");same(j.steps,out.steps,"full retained steps duplicate");
    same(j.work,out.work,"full retained work duplicate");same(j.domain,out.domain,"domain duplicate");
    const domain=out.domain, lowerBoundary=mul(MINUS4,m);
    if(domain.method==="H(-4)<=-4*m") {
      sameQ(domain.lower_boundary_upper_bound,lowerBoundary,"cheap domain bound");
      need(cmp(rhs[0],lowerBoundary)>=0&&domain.additional_h_calls===0,"cheap domain predicate");
    } else {
      need(domain.method==="STRICT_H_AT_MINUS_FOUR"&&domain.status==="COMPLETE"&&domain.additional_h_calls===1,"strict domain kind");
      const b=band(domain.h_interval);need(cmp(rhs[0],lowerBoundary)<0&&cmp(rhs[0],b[1])>=0,"explicit lower-domain predicate");
      need(cmp(sub(b[1],b[0]),Q(128n,scale))<=0,"domain H theorem width");
    }
    if(c.require_domain_method)need(domain.method===c.require_domain_method,"required explicit branch");
    const maximum=2+Math.ceil((c.q+4)/8), steps=out.steps;
    need(out.maximum_anchor_midpoint_calls===maximum&&j.maximum_anchor_midpoint_calls===maximum,"proved finite bound");
    need(steps.length===out.anchor_midpoint_calls&&steps.length===j.h_anchor_calls_started&&
      steps.length===j.h_anchor_calls_completed&&steps.length<=maximum,"complete finite counts");
    let current=eq(rhs[0],Z)&&eq(rhs[1],Z)?[Z,Z]:[MINUS4,Z];
    for(let k=0;k<steps.length;k++) {
      const s=steps[k],center=k===0?anchor:div(add(current[0],current[1]),TWO);
      need(s.index===k&&s.kind===(k===0?"SAVED_WORD_ANCHOR":"MIDPOINT")&&s.status==="BRACKET_COMPLETE","complete step order");
      sameBand(s.before,current,"previous bracket");sameQ(s.center,center,"anchor or midpoint");
      need(cmp(MINUS4,center)<=0&&cmp(center,Z)<=0,"H center domain");
      const hb=band(s.h_interval);
      need(hb.every(x=>scale%x.d===0n),"H endpoints on working grid");
      need(cmp(sub(hb[1],hb[0]),Q(128n,scale))<=0,"retained H theorem width");
      if(eq(center,Z))need(eq(hb[0],Z)&&eq(hb[1],Z),"H(0) exact");
      const residual=[sub(rhs[0],hb[1]),sub(rhs[1],hb[0])];
      sameBand(s.residual,residual,"signed residual endpoints");
      const raw=[add(center,displacement(residual[0],m,A,true)),add(center,displacement(residual[1],m,A,false))];
      need(cmp(raw[0],raw[1])<=0,"inverse slope order");sameBand(s.unrounded,raw,"signed slope enclosure");
      need(raw.every(x=>bits(x)<=3345),"new Fraction proven bit bound");
      const next=[hi(current[0],rounded(raw[0],scale,true)),lo(current[1],rounded(raw[1],scale,false))];
      need(cmp(current[0],next[0])<=0&&cmp(next[0],next[1])<=0&&cmp(next[1],current[1])<=0,"nested outward intersection");
      sameBand(s.after,next,"complete outward dyadic step");
      if(k>0) {
        const rho=div(B,mul(TWO,m)), epsilon=sub(hb[1],hb[0]);
        const bound=add(add(mul(rho,sub(current[1],current[0])),div(sub(rhs[1],rhs[0]),m)),
          add(div(mul(TWO,epsilon),m),Q(2n,scale)));
        need(cmp(sub(next[1],next[0]),bound)<=0,"proved midpoint width recurrence");
      }
      current=next;completedSteps++;
    }
    sameBand(out.bracket,current,"final bracket");sameQ(out.width,sub(current[1],current[0]),"final width");
    sameQ(out.tolerance,tolerance,"same tolerance");
    need(cmp(sub(current[1],current[0]),tolerance)<=0,"requested final accuracy");
    need(out.anchor_is_estimate_only===true&&out.machine_H_program_interval_claim===false,"real-target semantics");
    need(out.risk_evaluations===0&&out.model_calls===0,"no hidden risk/model");
    const w=out.work;
    need(w.target===c.target&&w.working_bits===c.q+24&&w.exp_degree===c.q+24+((c.q+24)%2)&&w.log_terms===Math.floor((c.q+33)/2),"H working profile");
    need(w.h_calls===steps.length+domain.additional_h_calls&&w.h_calls<=maximum+1,"all H calls including domain");
    need(w.operations<210000&&w.operation_limit===1000000&&w.integer_bits_limit===16384&&w.maximum_integer_bits<=16384,"finite recorded work limits");
    const rowResult={id:c.id,status:"ENCLOSED",q:c.q,new_H_calls:w.h_calls,steps:steps.length,new_grid_operations:w.operations,
      width:packed(sub(current[1],current[0]))};
    if(c.saved_baseline) {
      const baseline=c.saved_baseline, originalRaw=getPath(baseline.source==="strict_h_v2_actual"?oldV2:g002,baseline.path);
      const oldPair = value => {
        if(Array.isArray(value))return packed(pair(value));
        need(value&&typeof value==="object"&&Object.keys(value).sort().join(",")==="denominator,numerator",
          "original named Fraction encoding");
        return packed(pair([value.numerator,value.denominator]));
      };
      const original={...originalRaw,rhs:originalRaw.rhs.map(oldPair),bracket:originalRaw.bracket.map(oldPair),
        width:oldPair(originalRaw.width),tolerance:oldPair(originalRaw.tolerance)};
      need(original.status==="ENCLOSED"&&original.target===c.target,"original baseline target/status");
      same(original.rhs,c.rhs,"original baseline RHS");same(original.bracket,baseline.bracket,"original complete bracket join");
      same(original.width,baseline.width,"original width");sameQ(original.tolerance,tolerance,"original accuracy");
      need(original.work.h_calls===baseline.h_calls&&original.work.operations===baseline.grid_operations&&original.iterations===baseline.iterations,"original actual work join");
      const ob=band(original.bracket);need(cmp(hi(current[0],ob[0]),lo(current[1],ob[1]))<=0,"same-target root bands intersect");
      const expected={saved_old_H_calls:baseline.h_calls,new_H_calls:w.h_calls,saved_old_grid_operations:baseline.grid_operations,
        new_grid_operations:w.operations,saved_old_width:baseline.width,new_width:packed(sub(current[1],current[0])),
        root_bands_intersect:true,entire_intervals_need_not_equal:true};
      same(row.comparison,expected,"complete comparison recomputed");
      totals.old_H+=baseline.h_calls;totals.new_H+=w.h_calls;totals.old_grid+=baseline.grid_operations;totals.new_grid+=w.operations;totals.paired++;
      rowResult.old_H_calls=baseline.h_calls;rowResult.old_grid_operations=baseline.grid_operations;
      if(w.h_calls>baseline.h_calls)slower.push({id:c.id,old_H_calls:baseline.h_calls,new_H_calls:w.h_calls});
      if(c.id.startsWith("g002:"))g002Rows.push({id:c.id,old_H_calls:baseline.h_calls,new_H_calls:w.h_calls});
    }
    rows.push(rowResult);accepted++;
  }
  need(accepted===24&&rejected===12&&actual.accepted===24&&actual.rejected===12&&
    actual.cases_started===36&&actual.cases_completed===36,"complete counts");
  need(totals.paired===22&&totals.old_H===1668&&totals.new_H===170&&totals.all_H===191,"all actual call totals");
  const comparison={cases:22,saved_old_H_calls:totals.old_H,new_H_calls:totals.new_H,
    saved_old_grid_operations:totals.old_grid,new_grid_operations:totals.new_grid,
    host_walltime_speedup_claim:false,H_grid_counters_do_not_count_every_Python_fraction_operation:true};
  same(actual.paired_comparison,comparison,"all comparison totals");same(outer.paired_comparison,comparison,"outer result join");
  need(actual.all_recorded_new_H_calls_including_rejections===totals.all_H&&outer.status==="PASS"&&outer.sources_unchanged===true,"owner/actual join");
  return {schema:"seeded-H-independent-saved-trace-review-v1",status:"PASS",predicate_checks:checks,cases:36,
    accepted,rejected,complete_anchor_midpoint_steps:completedSteps,all_recorded_H_calls:totals.all_H,paired_comparison:comparison,
    g002_comparison:g002Rows,slower_cases_preserved:slower,rows,new_H_calls:0,new_isqrt_calls:0,new_model_calls:0,
    new_old_inverse_calls:0,scope:"Exact source/input/baseline joins and every saved signed-slope/outward-grid step. H enclosure correctness uses the pinned, independently reviewed strict_h v2 theorem; H is not re-evaluated."};
}
export { verifySavedSeeded };
