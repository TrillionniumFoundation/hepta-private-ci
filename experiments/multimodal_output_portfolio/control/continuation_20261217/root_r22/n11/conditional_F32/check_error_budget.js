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

function conditionalF32BridgeBudget(compact){
 const {F,add,sub,mul,div,square,eq,le,sum,pair,value,words}=rationalTools(),one=F(1),zero=F(0),neg=x=>F(-x[0],x[1]),abs=x=>x[0]<0n?neg(x):x,lt=(a,b)=>le(a,b)&&!eq(a,b);
 let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error(m)};
 need(eq(F(...compact.original_radius_squared),F(1,64)),"original global radius");
 const epsH=F(1,4096),H=add(one,epsH),S=add(mul(F(16),square(H)),F(6)),drop=F(311,250),dropSquared=mul(S,F(9,128)),w=words(compact.origin_policy_f32_hex).exact;
 need(w.length===115&&lt(dropSquared,square(drop)),"expanded state range retains original logodds bound");
 const rows=[],nsLo=F(-6472,1000000),nsHi=F(-5328,1000000),stopLo=F(1021313,1000000),perturb=F(587,1000),dotMagnitude=F(13,8);
 need(lt(div(S,F(64)),square(perturb)),"per-row full-ball dot increase below.587");
 for(let a=0;a<5;a++){const row=w.slice(22*a,22*a+22),sumH=mul(H,sum(row.slice(0,16).map(abs))),base=add(w[110+a],sum(row.slice(18,22))),lo=sub(add(base,le(row[16],row[17])?row[16]:row[17]),sumH),hi=add(add(base,le(row[16],row[17])?row[17]:row[16]),sumH),aa=sum([abs(w[110+a]),sum(row.slice(18,22).map(abs)),le(abs(row[16]),abs(row[17]))?abs(row[17]):abs(row[16]),sumH]);
 need(a<4?le(nsLo,lo)&&le(hi,nsHi):le(stopLo,lo),"same origin boxes under expanded h");
 need(lt(add(aa,perturb),dotMagnitude),"absolute dot sum below13/8");
 rows.push({a,origin_lower:pair(lo),origin_upper:pair(hi),absolute_dot_sum_upper:pair(add(aa,perturb))});
 }


 const u=F(1,1n<<24n),gamma46=div(mul(F(46),u),sub(one,mul(F(46),u))),dotErrorUpper=add(mul(gamma46,dotMagnitude),F(46,1n<<126n)),epsDot=F(1,65536),epsTanh=F(1,4096),epsScale=F(1,4194304),epsSoftmax=F(1,65536);
 need(lt(dotErrorUpper,epsDot),"conditional IEEE dot error fits budget");
 const scaleRoundUpper=add(mul(u,mul(F(3,2),add(one,epsTanh))),F(1,1n<<126n));
 need(lt(scaleRoundUpper,epsScale),"conditional1.5 scale roundoff fits budget");
 const logitError=add(mul(F(3,2),add(epsDot,epsTanh)),epsScale),normalizationError=div(mul(F(6),epsSoftmax),sub(one,mul(F(5),epsSoftmax))),total=add(div(logitError,F(2)),normalizationError),realUpper=F(347,966),threshold=sub(sub(F(4,11),realUpper),F(16,1n<<64n)),slack=sub(threshold,total),actualUpper=add(realUpper,total),fineUpper=add(div(add(one,mul(F(11),actualUpper)),F(16)),F(11,1n<<64n));
 need(eq(sub(F(4,11),realUpper),F(47,10626)),"exact original margin");
 need(lt(zero,slack)&&lt(fineUpper,F(5,16)),"three law bounds preserved under obligations");
 return{schema:"conditional-native-F32-bridge-budget.v1",checks,status:"SUFFICIENT_CONDITIONS_ONLY_NO_KERNEL_CERTIFICATE",expanded_h_absolute_bound:pair(H),feature_norm_squared_upper:pair(S),logodds_drop_squared_upper:pair(dropSquared),origin_and_dot_bounds:rows,conditional_dot_error:pair(dotErrorUpper),eps_dot:pair(epsDot),eps_policy_tanh:pair(epsTanh),eps_scale:pair(epsScale),eps_raw_softmax:pair(epsSoftmax),logit_error_upper:pair(logitError),exact_normalization_error_upper:pair(normalizationError),normalized_softmax_total_error_upper:pair(total),total_error_approx:value(total),strict_all_three_law_error_threshold:pair(threshold),threshold_approx:value(threshold),strict_slack:pair(slack),slack_approx:value(slack),conditional_normalized_policy_upper:pair(actualUpper),conditional_fine_physical_probability_upper:pair(fineUpper),


 obligations:["Every accepted native initial/advance h coordinate has absolute value<=1+1/4096; original time coordinates are exactly(1,0) or(1/2,1/2), all four masks1.","Policy dot products obey binary32 round-to-nearest error with at most46 effective rounding steps, no reduced-precision accumulation/overflow, and total underflow error<=46*2^-126.","For |z|<=13/8+1/65536 the actual policy tanh differs from mathematical tanh by<=1/4096.","The1.5 scaling follows the stated binary32 error bound.","For every actual rounded logit vector |ell|<=3/2*(1+1/4096)+1/2^22, each finite positive raw softmax word differs from exact softmax on that same vector by<=1/65536.","Original law implementation exactly normalizes all five finite positive F32 output words. All original floors/fees/domain and output-update semantics stay fixed."],
 exclusions:["No actual Torch/BLAS/tanh/softmax backend/compiler is certified.","No new native/kernel/model/encoder/optimizer execution.","Finite saved72-node agreement proves no uniform kernel property; direct finite native actor bounds support only the corresponding candidate."]};
}
return conditionalF32BridgeBudget;
