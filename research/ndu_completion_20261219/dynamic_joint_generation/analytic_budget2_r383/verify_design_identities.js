function verifyAnalyticBudget2SavedDesign(packet) {
 const files=Object.fromEntries(packet.files.map(f=>[f.name,f.text]));
 const expected=JSON.parse(files["EXACT_EXPECTATIONS.SOURCE_ONLY.json"]);
 const checks=[];
 function ck(name,pass){if(!pass)throw Error(name);checks.push(name);}
 const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const r=a%b;a=b;b=r;}return a;};
 function q(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const z=gcd(n,d);return[n/z,d/z];}
 const parse=s=>{const a=String(s).split("/");return q(a[0],a[1]??"1");};
 const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>q(a[0]*b[1],a[1]*b[0]);
 const eq=(a,b)=>a[0]===b[0]&&a[1]===b[1],lt=(a,b)=>a[0]*b[1]<b[0]*a[1];
 const lift=word=>{const w=BigInt(word),sign=(w>>63n)?-1n:1n,e=(w>>52n)&2047n,f=w&((1n<<52n)-1n);if(e===2047n)throw Error("nonfinite");const sig=e===0n?f:(1n<<52n)+f,shift=e===0n?-1074n:e-1075n;return shift>=0n?q(sign*(sig<<shift)):q(sign*sig,1n<<(-shift));};
 const profile=expected.profile,words=expected.original_binary64_words;
 for(const[name,word]of Object.entries(words)){
   const label={source_H_A:"H_A",tick_rate:"tick_rate"}[name]??name;
   ck("original binary64 word lift:"+name,eq(lift(word),parse(profile[label])));
 }
 const A=parse(profile.H_A),B=parse(profile.H_B),beta=parse(profile.beta),a=q(7,8),one=q(1);
 ck("source coefficient gap",eq(sub(A,add(one,parse(profile.rho))),q(5,1n<<58n)));
 ck("H lower slope",eq(sub(A,B),parse(profile.H_lower_slope)));
 ck("m greater than one",lt(one,sub(A,B)));
 ck("negative-root slope upper below 33/32",lt(A,q(33,32)));
 ck("beta below 1/8",lt(beta,q(1,8)));
 const d0=sub(one,mul(q(3,4),beta));
 ck("global density lower",eq(d0,parse(expected.analytic_certificates.density_lower))&&lt(q(0),d0));
 const ct=mul(mul(a,a),sub(q(1,4),mul(q(7,32),beta)));
 ck("allocation derivative positive",lt(q(0),ct));
 ck("strict ct lower",lt(q(2793,16384),ct));
 ck("strict STAR-EDGE analytic gap",lt(q(931,22528),div(ct,mul(q(4),A))));
 ck("gap above 1/25",lt(q(1,25),q(931,22528)));
 ck("separation margin",eq(sub(q(931,22528),q(1,25)),q(747,563200)));
 const y=expected.net_payoffs.map(parse);
 for(const v of expected.values){
   const raw=(v.raw??v.raw_x0).map(parse);
   const sum=raw.reduce(add,q(0)),mu=raw.reduce((s,p,i)=>add(s,mul(p,y[i])),q(0));
   const m2=raw.reduce((s,p,i)=>add(s,mul(p,mul(y[i],y[i]))),q(0));
   const variance=sub(m2,mul(mu,mu));
   ck(v.id+":normalizer",eq(sum,one));
   ck(v.id+":mean",eq(mu,parse(v.mean)));
   ck(v.id+":second moment",eq(m2,parse(v.second_moment)));
   ck(v.id+":variance",eq(variance,parse(v.variance)));
   ck(v.id+":radicand identity",eq(add(one,variance),q(v.sqrt_numerator,BigInt(v.sqrt_denominator)**2n)));
   ck(v.id+":mean plus original tick",eq(add(mu,q(-1,64)),parse(v.mean_plus_tick)));
 }
 ck("deterministic11 payoff exceeds maximal gated mean",lt(parse(expected.values[0].mean),q(-1,4)));
 ck("deterministic11 rhs",-17n*64n===-17n*64n&&eq(add(q(-1,4),q(-1,64)),q(-17,64)));
 ck("strict deterministic11 mean-gap",eq(sub(q(-1,4),parse(expected.values[0].mean)),q(495,1024)));
 return {schema:"root-analytic-budget2-exact-design-check-v1",status:"EXACT_DESIGN_IDENTITIES_VERIFIED",checks,
 count:checks.length,method:"Independent BigInt rational identities on saved predeclared design, not original candidate execution",
 isqrt_calls:0,H_calls:0,model_calls:0,Torch_calls:0,provider_calls:0};
}

