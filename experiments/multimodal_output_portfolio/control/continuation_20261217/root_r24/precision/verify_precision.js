function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}

function checkNduQuantizationConstants(){
 const {F,add,sub,mul,div,eq,le,pair}=rationalTools();let checks=0;
 const check=(x,m)=>{checks++;if(!x)throw Error(m);};
 const same=(a,b,m)=>check(eq(a,b),m);
 const h=x=>add(mul(F(9,8),x),div(mul(mul(x,x),x),F(64)));
 const hprime=x=>add(F(9,8),mul(F(3,64),mul(x,x)));
 const Lv=F(8,9),Lp=F(10,9),M=1n<<60n;
 same(mul(F(5,4),Lv),Lp,"probability TV coefficient");
 same(add(Lp,mul(Lv,Lp)),F(170,81),"two local probability errors");
 const rows=[];
 for(let k=0;k<=4;k++){
  const bound=F(k*(5-k),5);
  check(le(bound,F(6,5)),"five-category Hamilton TV maximum");
  rows.push({remainder_count:k,integer_mass_TV_upper:pair(bound)});
 }
 const eps=mul(F(11,16),div(F(6,5),F(M)));
 same(eps,F(33,40n*M),"original coverage affine scaling");
 const error=mul(F(170,81),eps);
 same(error,F(187,108n*M),"two-level per checkpoint bound");
 check(le(F(9,8),hprime(F(0)))&&le(hprime(F(1)),F(75,64)),"inverse denominator endpoint coefficients");
 // Exact input rewards are both Q32-representable; the change is two Q32 units.
 const u0=F(1,2),x0=h(u0),dx=F(1,1n<<31n),x1=add(x0,dx);
 same(x0,F(289,512),"constant outcome baseline");
 same(mul(x0,F(1n<<32n)),F(2424307712),"baseline integer Q32 reward");
 same(mul(x1,F(1n<<32n)),F(2424307714),"improved integer Q32 reward");
 const lo=add(u0,F(1,1n<<32n)),hi=add(u0,F(1,1n<<17n));
 check(le(h(lo),x1)&&!eq(h(lo),x1),"real utility improvement strictly exceeds two^-32");
 check(le(x1,h(hi))&&!eq(x1,h(hi)),"improved utility stays below next Q16 midpoint");
 check(le(F(0),x0)&&le(x1,F(1)),"both physical rewards within unit interval");
 same(mul(u0,F(1n<<16n)),F(32768),"common Q16 rounded value");
 const twoCheckpoint=mul(F(2),error);
 return {schema:"hepta-ndu-five-action-quantization-constants-audit-v1",checks,
  utility:"U(p,x)=h^{-1}(sum p_i x_i - Var_p(x)/4), h(u)=9u/8+u^3/64; x in [0,1]",
  constants:{value_supnorm_L:pair(Lv),probability_total_variation_L:pair(Lp),two_levels_per_node_TV_L:pair(F(170,81)),hamilton_rows:rows,hamilton_integer_mass_TV_max:pair(F(6,5)),coverage_scale:pair(F(11,16)),fine64_mass_quantum:pair(F(1,M)),max_local_TV:pair(eps),max_two_level_checkpoint_error:pair(error),max_two_checkpoint_gap_error:pair(twoCheckpoint)},
  counterexample:{kind:"constant-outcome local law; not a claim of reachable parameters in a specific learned model",baseline_reward:pair(x0),improved_reward:pair(x1),baseline_Q32_integer:"2424307712",improved_Q32_integer:"2424307714",baseline_exact_utility:pair(u0),improved_exact_utility_open_interval:[pair(lo),pair(hi)],real_gain_strictly_greater_than:pair(F(1,1n<<32n)),both_Q16_nearest_round:"32768",Q16_erases_real_gain:true},
  limitations:["Hamilton statement assumes exact floors and ordering of the five exact fractional remainders; it does not bound arbitrary floating-point prequantization, normalization or sorting error.","Shared random/group mixing weights are fixed nonnegative convex mixtures. If they change, their own TV error must also be charged.","The 170/81 coefficient is for two risk-recursion levels, with at most epsilon conditional probability TV at each relevant node and unchanged leaf rewards.","Per-checkpoint bound does not certify a difference between two checkpoints without charging both endpoints.","No proof here connects actual PyTorch kernels, exp/tanh evaluation, codec arithmetic, or a specific controller implementation to these exact probabilities."]};
}
