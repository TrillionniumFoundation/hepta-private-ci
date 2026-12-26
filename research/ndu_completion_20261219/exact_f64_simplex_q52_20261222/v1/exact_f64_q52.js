"use strict";
function projectExactQ52(input){
 const W={steps:0,decode_attempts:0,decode_returns:0,comparisons:0,active_tests:0,
  small_divisions:0,hamilton_increments:0,max_bits:0};
 const out={schema:"hepta.exact-f64-simplex-q52.result.v1",complete:false,first_error:null,
  phase:"admission",work:W,prefix:{words:null,decoded:[],order:null,active:[],rho:null,
   numerators:[],floors:[],remainders:[],remainder_order:null},counts:null};
 const D=1n<<1074n,Q=1n<<52n,K=1n<<1138n,LIM=1n<<1151n;
 let cap=4096;
 function need(ok,name){if(!ok)throw Error(name);}
 function tick(){need(W.steps<cap,"work_budget");W.steps++;}
 function check(x){const a=x<0n?-x:x;W.max_bits=Math.max(W.max_bits,a.toString(2).length);need(a<LIM,"signed_1152_overflow");return x;}
 function add(a,b){tick();return check(a+b);}
 function sub(a,b){tick();return check(a-b);}
 function scale(a,j){tick();need(Number.isInteger(j)&&j>=0&&j<=4,"small_multiplier");return check(a*BigInt(j));}
 function cmp(a,b){tick();W.comparisons++;return a<b?-1:a>b?1:0;}
 function stable_desc(values){
  const answer=[];
  for(let i=0;i<4;i++){let j=answer.length;while(j&&cmp(values[i],values[answer[j-1]])>0)j--;answer.splice(j,0,i);}
  return answer;
 }
 try{
  need(input&&input.schema==="hepta.exact-f64-simplex-q52.input.v1","input_schema");
  need(Number.isSafeInteger(input.step_limit)&&input.step_limit>=0&&input.step_limit<=4096,"budget_profile");cap=input.step_limit;
  need(Array.isArray(input.words)&&input.words.length===4&&input.words.every(s=>typeof s==="string"&&/^[0-9a-f]{16}$/.test(s)),"four_canonical_u64_words");
  out.prefix.words=input.words.slice();
  const bits=input.words.map(s=>BigInt("0x"+s));
  for(const u of bits){
   const E=Number((u>>52n)&2047n),f=u&((1n<<52n)-1n);
   need(E!==2047,"nonfinite_score");need(E<1087||(E===1087&&f===0n),"score_bound");
  }
  out.phase="decode";
  const k=bits.map(u=>{
   W.decode_attempts++;tick();
   const E=Number((u>>52n)&2047n),f=u&((1n<<52n)-1n);
   let x=E===0?f:((1n<<52n)|f)<<BigInt(E-1);
   if((u>>63n)!==0n)x=-x;check(x);need((x<0n?-x:x)<=K,"decoded_bound");
   out.prefix.decoded.push(String(x));W.decode_returns++;return x;
  });
  out.phase="sort";const order=stable_desc(k);out.prefix.order=order.slice();
  out.phase="active";let S=0n,Srho=null,rho=0;
  for(let j=1;j<=4;j++){
   S=add(S,k[order[j-1]]);const left=scale(k[order[j-1]],j),right=sub(S,D);
   const active=cmp(left,right)>0;W.active_tests++;
   out.prefix.active.push({rank:j,cell:order[j-1],active,prefix_sum:String(S)});
   if(active){rho=j;Srho=S;}
  }
  need(rho>=1&&rho<=4&&Srho!==null,"nonempty_active_set");out.prefix.rho=rho;
  out.phase="numerators";const A=[];
  for(let i=0;i<4;i++){
   const raw=add(sub(scale(k[i],rho),Srho),D);
   need((raw<0n?-raw:raw)<(1n<<1142n),"premax_bound");
   const a=raw>0n?raw:0n;A.push(a);out.prefix.numerators.push(String(a));
  }
  const denominator=scale(D,rho);let sumA=0n;for(const a of A)sumA=add(sumA,a);
  need(sumA===denominator,"exact_simplex_numerator_sum");need(A.every(a=>a>=0n&&a<=denominator),"projected_coordinate_bound");
  out.phase="quantize";const floors=[],remainders=[],B=[];
  let total=0n;
  for(let i=0;i<4;i++){
   tick();const b=check(A[i]<<52n);need(b<=(1n<<1128n),"scaled_numerator_bound");B.push(b);
   tick();const top=b>>1074n;need(top>=0n&&top<=BigInt(rho)*Q,"small_dividend_bound");
   tick();W.small_divisions++;const q=top/BigInt(rho);need(q<=Q,"floor_bound");
   tick();const multiple=check((q*BigInt(rho))<<1074n);
   const r=sub(b,multiple);need(r>=0n&&r<denominator,"remainder_range");
   floors.push(q);remainders.push(r);total=add(total,q);
   out.prefix.floors.push(String(q));out.prefix.remainders.push(String(r));
  }
  need(total<=Q,"mass_floor_sum");const left=Number(Q-total);need(left>=0&&left<=3,"hamilton_deficit");
  out.phase="hamilton";const remOrder=stable_desc(remainders);out.prefix.remainder_order=remOrder.slice();
  const counts=floors.slice();
  for(let j=0;j<left;j++){counts[remOrder[j]]=add(counts[remOrder[j]],1n);W.hamilton_increments++;}
  let mass=0n;for(const q of counts){need(q>=0n&&q<=Q,"count_bound");mass=add(mass,q);}need(mass===Q,"exact_Q52_mass");
  out.phase="verify";
  for(let i=0;i<4;i++){
   tick();const whole=check((counts[i]*BigInt(rho))<<1074n),diff=sub(whole,B[i]);
   need((diff<0n?-diff:diff)<denominator,"strict_coordinate_error");
  }
  out.counts=counts.map(String);out.phase="complete";out.complete=true;
 }catch(e){out.complete=false;out.first_error={type:e.name||"Error",message:String(e.message||e),phase:out.phase};}
 return out;
}
