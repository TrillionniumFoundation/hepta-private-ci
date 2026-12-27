"use strict";
// Function body for a Root-owned V8 loader. Merely loading this source runs no check.
function runE2FilterExactV1() {
  const caps = Object.freeze({bits:64, arithmetic:8192, gcd_remainders:4096,
    assertions:64, filter_calls:3, values:8, branches:3,
    detail_chars:256, output_chars:65536});
  const work = {arithmetic:0, gcd_remainders:0, assertions:0, max_bits:0,
    filter_calls:0, rational_divisions:0, observation_denominator_divisions:0};
  const out = {schema:"hepta.ndu.e2-entropic-filter.exact.v1", complete:false,
    scope:"fixed two-state rational filtering; no random draws or model execution",
    intended_invocations:1, values:{}, branches:[], checks:[], first_error:null};
  let phase = "initialization";
  function need(ok, message) { if (!ok) throw new Error(message); }
  function bits(a) { const v=a<0n ? -a : a; return v===0n ? 0 : v.toString(2).length; }
  function note(a) {
    need(typeof a==="bigint", "integer_type");
    const n=bits(a); work.max_bits=Math.max(work.max_bits,n);
    need(n<=caps.bits, "integer_bit_cap"); return a;
  }
  function calc(op,a,b) {
    note(a); note(b); need(work.arithmetic<caps.arithmetic, "arithmetic_cap");
    need(["+","-","*","/","%"].includes(op), "operation");
    if (op==="*") need(bits(a)+bits(b)<=caps.bits, "product_bit_preflight");
    if (op==="+" || op==="-")
      need(Math.max(bits(a),bits(b))+1<=caps.bits, "sum_bit_preflight");
    if (op==="/" || op==="%") need(b!==0n, "integer_zero_divisor");
    if (op==="%") {
      need(work.gcd_remainders<caps.gcd_remainders, "gcd_cap");
      work.gcd_remainders++;
    }
    work.arithmetic++;
    const v=op==="+"?a+b:op==="-"?a-b:op==="*"?a*b:op==="/"?a/b:a%b;
    return note(v);
  }
  function q(n,d=1n) {
    note(n); note(d); need(d!==0n, "rational_zero_denominator");
    if(d<0n){n=-n;d=-d;}
    let a=n<0n?-n:n, b=d;
    while(b!==0n){const r=calc("%",a,b);a=b;b=r;}
    return Object.freeze({n:calc("/",n,a),d:calc("/",d,a)});
  }
  function add(a,b){return q(calc("+",calc("*",a.n,b.d),calc("*",b.n,a.d)),calc("*",a.d,b.d));}
  function mul(a,b){return q(calc("*",a.n,b.n),calc("*",a.d,b.d));}
  function div(a,b){
    need(b.n!==0n,"rational_zero_divisor");work.rational_divisions++;
    return q(calc("*",a.n,b.d),calc("*",a.d,b.n));
  }
  function eq(a,b){return a.n===b.n&&a.d===b.d;}
  function lt(a,b){return calc("*",a.n,b.d)<calc("*",b.n,a.d);}
  function le(a,b){return calc("*",a.n,b.d)<=calc("*",b.n,a.d);}
  function show(a){return a.n.toString()+"/"+a.d.toString();}
  function vec(a){return a.map(show);}
  function sum(a){return a.reduce(add,q(0n));}
  function dot(a,b){
    need(a.length===2&&b.length===2,"two_state_dot");
    return add(mul(a[0],b[0]),mul(a[1],b[1]));
  }
  function left(a,A){
    need(A.length===2&&A.every(r=>r.length===2),"two_state_matrix");
    return [dot(a,[A[0][0],A[1][0]]),dot(a,[A[0][1],A[1][1]])];
  }
  function save(name,value){
    need(/^[A-Za-z0-9_]{1,64}$/.test(name),"value_name");
    need(!(name in out.values)&&Object.keys(out.values).length<caps.values,"value_cap_or_duplicate");
    need(JSON.stringify(value).length<=512,"value_size");out.values[name]=value;return value;
  }
  function test(id,ok,detail){
    need(work.assertions<caps.assertions,"assertion_cap");work.assertions++;
    const s=String(detail);need(s.length<=caps.detail_chars,"detail_cap");
    need(/^[A-Z][0-9]{2}$/.test(id),"check_id");
    const r={id,passed:Boolean(ok),detail:s};
    need(JSON.stringify(r).length<=512,"check_record_size");out.checks.push(r);
    need(ok,"check_failed:"+id);
  }
  function exact(id,actual,expected){test(id,eq(actual,expected),show(actual)+" == "+show(expected));}
  function exactv(id,actual,expected){
    test(id,actual.length===expected.length&&actual.every((v,i)=>eq(v,expected[i])),
      JSON.stringify(vec(actual))+" == "+JSON.stringify(vec(expected)));
  }
  function observedDivide(a,D){
    need(D.n>0n,"positive_observation_mass");
    work.observation_denominator_divisions++;return div(a,D);
  }
  function filterStep(b,xi,Q,K){
    need(work.filter_calls<caps.filter_calls,"filter_call_cap");work.filter_calls++;
    const B=left(b,Q), D=sum(B);
    if(D.n===0n) return {status:"impossible_observation",D};
    need(D.n>0n,"physical_observation_nonnegative");
    const C=left(xi,K), Csum=sum(C), oldm=sum(xi);
    need(Csum.n>0n&&oldm.n>0n,"positive_finite_tilt");
    const bp=B.map(x=>observedDivide(x,D)), xp=C.map(x=>observedDivide(x,D));
    const m=sum(xp), beta=xp.map(x=>div(x,m)), Kbar=div(Csum,oldm);
    return {status:"reachable",D,b:bp,xi:xp,m,beta,Kbar,C};
  }
  function recordBranch(name,p){
    need(/^[a-z]{1,16}$/.test(name),"branch_name");
    need(out.branches.length<caps.branches,"branch_cap");
    const r={name,status:p.status,D:show(p.D)};
    if(p.status==="reachable") Object.assign(r,{b:vec(p.b),xi:vec(p.xi),
      m:show(p.m),beta:vec(p.beta),Kbar:show(p.Kbar)});
    need(JSON.stringify(r).length<=1024,"branch_size");out.branches.push(r);
  }
  try {
    const Z=q(0n), O=q(1n), TWO=q(2n), H=q(1n,2n);
    const b=Object.freeze([H,H]), xi=Object.freeze([H,TWO]);
    const diag=(a,d)=>Object.freeze([Object.freeze([a,Z]),Object.freeze([Z,d])]);
    const Qu=diag(q(3n,4n),q(1n,4n)), Ku=diag(q(3n,4n),H);
    const Qv=diag(q(1n,4n),q(3n,4n)), Kv=Qv, Qz=diag(Z,Z), Kz=Qz;
    const F=Object.freeze([O,q(4n)]);
    function inputText(){return JSON.stringify({b:vec(b),xi:vec(xi),F:vec(F),
      Qu:Qu.map(vec),Ku:Ku.map(vec),Qv:Qv.map(vec),Kv:Kv.map(vec),Qz:Qz.map(vec),Kz:Kz.map(vec)});}
    const originalInputs=inputText(), m0=sum(xi);
    save("inputs",JSON.parse(originalInputs));
    phase="kernel_admission";
    exact("A01",sum(b),O);exact("A02",m0,q(5n,2n));
    test("A03",[0,1].every(z=>eq(add(sum(Qu[z]),sum(Qv[z])),O)),"physical Q rows sum to one");
    test("A04",[[Qu,Ku],[Qv,Kv],[Qz,Kz]].every(([Q,K])=>[0,1].every(z=>
      [0,1].every(t=>le(Z,Q[z][t])&&le(Q[z][t],K[z][t])&&le(K[z][t],mul(TWO,Q[z][t]))))),
      "nonnegative Q <= K <= 2Q; finite increment rewards in [-ln(2),0]");
    test("A05",[0,1].every(z=>(b[z].n>0n)===(xi[z].n>0n)),"physical and tilted supports agree");
    test("A06",[Qu,Ku,Qv,Kv].every(A=>eq(A[0][1],Z)&&eq(A[1][0],Z)),"hidden state is stationary");
    phase="reachable_observations";
    const u=filterStep(b,xi,Qu,Ku), v=filterStep(b,xi,Qv,Kv);
    recordBranch("u",u);recordBranch("v",v);
    function checkPosterior(prefix,p,expected){
      exact(prefix+"01",p.D,H);exactv(prefix+"02",p.b,expected.b);
      exactv(prefix+"03",p.xi,expected.xi);exact(prefix+"04",p.m,expected.m);
      exactv(prefix+"05",p.beta,expected.beta);exact(prefix+"06",p.Kbar,expected.Kbar);
      exact(prefix+"07",sum(p.b),O);exact(prefix+"08",sum(p.beta),O);
      exact(prefix+"09",p.m,div(mul(m0,p.Kbar),p.D));
    }
    checkPosterior("U",u,{b:[q(3n,4n),q(1n,4n)],xi:[q(3n,4n),TWO],
      m:q(11n,4n),beta:[q(3n,11n),q(8n,11n)],Kbar:q(11n,20n)});
    checkPosterior("V",v,{b:[q(1n,4n),q(3n,4n)],xi:[q(1n,4n),q(3n)],
      m:q(13n,4n),beta:[q(1n,13n),q(12n,13n)],Kbar:q(13n,20n)});
    phase="physical_tower";
    const Dsum=add(u.D,v.D), Ksum=add(u.Kbar,v.Kbar);
    const momentPast=add(mul(u.D,u.m),mul(v.D,v.m));
    const Wu=dot(u.xi,F), Wv=dot(v.xi,F);
    const rootW=add(mul(u.D,Wu),mul(v.D,Wv));
    const risk=add(mul(u.D,u.b[1]),mul(v.D,v.b[1]));
    save("tower",{Dsum:show(Dsum),Ksum:show(Ksum),moment_past:show(momentPast),
      Wu:show(Wu),Wv:show(Wv),root_moment:show(rootW),physical_risk:show(risk)});
    exact("T01",Dsum,O);exact("T02",Ksum,q(6n,5n));
    test("T03",!eq(Ksum,O),"tilted observation masses are not probabilities");
    exact("T04",momentPast,q(3n));exact("T05",add(sum(u.C),sum(v.C)),q(3n));
    exact("T06",Wu,q(35n,4n));exact("T07",Wv,q(49n,4n));
    exact("T08",rootW,q(21n,2n));exact("T09",add(dot(u.C,F),dot(v.C,F)),rootW);
    exact("T10",risk,H);exact("T11",b[1],H);
    phase="wrong_substitution_controls";
    const betaRisk=add(mul(u.D,u.beta[1]),mul(v.D,v.beta[1]));
    const tu=div(u.Kbar,Ksum),tv=div(v.Kbar,Ksum);
    const tiltRisk=add(mul(tu,u.b[1]),mul(tv,v.b[1]));
    const tiltW=add(mul(tu,Wu),mul(tv,Wv));
    const rawTiltW=add(mul(u.Kbar,Wu),mul(v.Kbar,Wv));
    const wrongXi=u.C.map(x=>div(x,u.Kbar));
    const doubleTiltRisk=add(mul(tu,u.beta[1]),mul(tv,v.beta[1]));
    save("wrong_substitutions",{beta_as_physical_risk:show(betaRisk),tilted_weights:vec([tu,tv]),
      tilted_weights_physical_risk:show(tiltRisk),tilted_weights_moment:show(tiltW),
      raw_tilted_weights_moment:show(rawTiltW),wrong_u_xi:vec(wrongXi),
      double_tilt_risk:show(doubleTiltRisk)});
    exact("W01",betaRisk,q(118n,143n));test("W02",!eq(betaRisk,risk),"beta is not physical risk");
    exactv("W03",[tu,tv],[q(11n,24n),q(13n,24n)]);
    exact("W04",tiltRisk,q(25n,48n));exact("W05",tiltW,q(511n,48n));
    test("W06",!eq(tiltW,rootW),"renormalized tilted observations give wrong root moment");
    exact("W07",rawTiltW,q(511n,40n));
    exactv("W08",wrongXi,[q(15n,22n),q(20n,11n)]);exact("W09",sum(wrongXi),m0);
    test("W10",wrongXi.some((x,i)=>!eq(x,u.xi[i])),"Kbar cannot replace the physical denominator D");
    exact("W11",doubleTiltRisk,q(5n,6n));
    phase="zero_probability_observation";
    const before=work.observation_denominator_divisions;
    const z=filterStep(b,xi,Qz,Kz);recordBranch("zero",z);
    test("Z01",z.status==="impossible_observation","zero-law observation is NA");
    exact("Z02",z.D,Z);
    test("Z03",["b","xi","m","beta","Kbar","C"].every(k=>!(k in z)),"no fabricated zero-mass posterior");
    test("Z04",work.observation_denominator_divisions===before,"no conditioning division for D=0");
    test("Z05",inputText()===originalInputs,"fixed input serialization unchanged");
    test("Z06",work.filter_calls===3,"two reachable observations and one impossible observation");
    phase="finalization";
    need(out.checks.length===52&&work.assertions===52,"exact_check_count_52");
    need(out.branches.length===3,"exact_branch_count_3");out.complete=true;
  } catch(e) {
    out.first_error={phase,name:String(e&&e.name||"Error").slice(0,64),
      message:String(e&&e.message||e).slice(0,caps.detail_chars)};
  }
  out.work={...work};out.caps={...caps};
  out.passed_checks=out.checks.filter(x=>x.passed).length;
  out.output_characters=0;
  for(let i=0;i<3;i++) out.output_characters=JSON.stringify(out).length;
  if(out.output_characters>caps.output_chars){
    out.complete=false;
    if(out.first_error===null) out.first_error={phase:"finalization",name:"Error",message:"output_cap"};
    for(let i=0;i<3;i++) out.output_characters=JSON.stringify(out).length;
  }
  return out;
}
return Object.freeze({runE2FilterExactV1});
