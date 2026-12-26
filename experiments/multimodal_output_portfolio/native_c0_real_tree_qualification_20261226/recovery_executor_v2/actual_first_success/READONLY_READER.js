// Read-only verification of the complete saved RESULT; no model or solver.
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;}
function Q(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g};}
function add(a,b){return Q(a.n*b.d+b.n*a.d,a.d*b.d);}
function neg(a){return {n:-a.n,d:a.d};}
function sub(a,b){return add(a,neg(b));}
function mul(a,b){return Q(a.n*b.n,a.d*b.d);}
function div(a,b){return Q(a.n*b.d,a.d*b.n);}
function abs(a){return a.n<0n?neg(a):a;}
function eq(a,b){return a.n===b.n&&a.d===b.d;}
function le(a,b){return a.n*b.d<=b.n*a.d;}
function fromRecord(v){return Q(v.numerator,v.denominator);}
function plain(a){return {numerator:a.n.toString(),denominator:a.d.toString()};}
function fword(s){if(!/^[0-9a-f]{16}$/.test(s))throw Error("F64 word");const bits=BigInt("0x"+s);const e=Number((bits>>52n)&2047n),f=bits&((1n<<52n)-1n);if(e===2047)throw Error("nonfinite F64");let m=e===0?f:f+(1n<<52n);if(bits>>63n)m=-m;const shift=e===0?-1074:e-1075;return shift>=0?Q(m<<BigInt(shift)):Q(m,1n<<BigInt(-shift));}
function hex64(x){const b=new ArrayBuffer(8);const v=new DataView(b);v.setFloat64(0,x,false);let h="";for(let i=0;i<8;i++)h+=v.getUint8(i).toString(16).padStart(2,"0");return h;}
function verifySavedResult(r){
  let checked=0,max=Q(0);const rows=[],laws=new Map();
  const tol=fword(hex64(2e-12));
  function verify(kind,id,name,c,expected){
    const actual=fword(c.actual_f64_be),error=abs(sub(actual,expected));
    if(hex64(c.actual)!==c.actual_f64_be)throw Error("Saved decimal/word differs");
    if(!eq(expected,fromRecord(c.expected))||!eq(error,fromRecord(c.absolute_error_exact)))throw Error("Exact expected/error differs "+kind+" "+name);
    if(!eq(tol,fromRecord(c.tolerance_exact))||!le(error,tol)||c.passed!==true)throw Error("Original tolerance fails");
    if(le(max,error))max=error;checked++;rows.push({kind,id,field:name,error:plain(error),passed:true});
  }
  for(const p of r.exact_reference.primal){
    const [w0,w1,x0,x1,y0,y1]=p.input_words.map(fword),W=add(w0,w1);
    if(w0.n<=0n||w1.n<=0n||W.n<=0n)throw Error("Two positive raw masses required");
    const dx=sub(x1,x0),dy=sub(y1,y0);
    if(dx.n===0n)throw Error("Rank-one reference requires nonzero gap");
    const mu=div(add(mul(w0,x0),mul(w1,x1)),W),nu=div(add(mul(w0,y0),mul(w1,y1)),W);
    const factor=div(mul(w0,w1),mul(W,W));
    const expected={normalized_weight_minus:div(w0,W),normalized_weight_plus:div(w1,W),
      mean_increment:mu,mean_utility:nu,covariance:mul(factor,mul(dx,dx)),
      cross_moment:mul(factor,mul(dx,dy)),z:div(dy,dx)};
    if(Object.keys(p.checks).length!==7)throw Error("Primal fields");
    for(const [name,e] of Object.entries(expected))verify("primal",p.law_digest,name,p.checks[name],e);
    if(laws.has(p.law_digest)&&laws.get(p.law_digest).words!==p.input_words.join(","))throw Error("Digest/data collision");
    laws.set(p.law_digest,{w0,w1,x0,x1,y0,y1,W,dx,dy,nu,words:p.input_words.join(",")});
  }
  for(const p of r.exact_reference.reverse){
    const law=laws.get(p.law_digest);if(!law)throw Error("Reverse has no admitted primal");
    const {w0,w1,y0,y1,W,dx,dy,nu}=law,a=fromRecord(p.mean_seed),b=fromRecord(p.z_seed);
    const bx=div(mul(b,dy),mul(dx,dx)),by=div(b,dx);
    const expected={weight_minus:div(mul(a,sub(y0,nu)),W),weight_plus:div(mul(a,sub(y1,nu)),W),
      increment_minus:bx,increment_plus:neg(bx),
      utility_minus:sub(div(mul(a,w0),W),by),utility_plus:add(div(mul(a,w1),W),by),
      duration_seconds:Q(0)};
    if(Object.keys(p.checks).length!==7)throw Error("Reverse fields");
    for(const [name,e] of Object.entries(expected))verify("reverse",p.law_digest,name,p.checks[name],e);
  }
  if(checked!==280||r.exact_reference.comparisons!==280)throw Error("Fixed 280 exact checks");
  const fd=[];
  for(const [kind,list] of [["whole_graph",r.full_graph_fd],["local_missing",r.local_missing_fd]]){
    if(list.length!==2)throw Error("Two fixed step sizes");
    for(const v of list){
      const central=(v.plus-v.minus)/(2*v.h),err=Math.abs(central-v.analytic);
      const bound=1e-8+2e-5*Math.max(Math.abs(central),Math.abs(v.analytic));
      if(central!==v.central||err!==v.absolute_error||bound!==v.bound||err>bound||v.passed!==true)throw Error("Saved FD arithmetic/gate differs");
      fd.push({kind,h:v.h,central,analytic:v.analytic,error:err,bound,passed:true});
    }
  }
  if(r.base_comparison.physical.length!==221||r.base_comparison.saved_c0.length!==80)throw Error("Fixed base comparisons");
  for(const v of r.base_comparison.physical)if(v.maximum_error<0||v.maximum_error>v.bound||v.passed!==true)throw Error("Saved physical gate");
  let oldMax=0;for(const v of r.base_comparison.saved_c0){
    const err=Math.abs(v.new_native_profile-v.saved_original_closed_profile);
    if(err!==v.absolute_error||v.bound!==2e-12||err>v.bound||v.passed!==true)throw Error("Saved old C0 check differs");
    oldMax=Math.max(oldMax,err);
  }
  if(r.passed!==true||r.complete_counts.passed!==true||r.complete_counts.mismatch.length)throw Error("Actual matrix failed");
  return {schema:"ndu.native-c0.saved-result-independent-readback.v1",scope:"Saved RESULT only; no new scientific evaluations",
    exact_comparisons:checked,exact_max_error:plain(max),approximate_max_error:Number(max.n)/Number(max.d),
    exact_reference_all_equal:true,rows,fd,physical_comparisons:221,
    physical_max_error:Math.max(...r.base_comparison.physical.map(x=>x.maximum_error)),
    old_C0_comparisons:80,old_C0_max_error:oldMax,passed:true};
}
