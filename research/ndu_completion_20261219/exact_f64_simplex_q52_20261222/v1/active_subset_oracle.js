"use strict";
function activeSubsetOracle(words){
 const W={steps:0,rationals:0,gcd_steps:0,comparisons:0,subsets:0,max_result_bits:0,max_intermediate_bits:0};
 const out={schema:"hepta.exact-f64-simplex-q52.oracle.v1",complete:false,first_error:null,
  prefix:{decoded:[],feasible_masks:[]},work:W,counts:null,active_set:null,projected:null};
 function need(ok,s){if(!ok)throw Error(s);}
 function tick(){need(W.steps<50000,"oracle_work_budget");W.steps++;}
 function size(x){return(x<0n?-x:x).toString(2).length;}
 function raw(x){const b=size(x);W.max_intermediate_bits=Math.max(W.max_intermediate_bits,b);need(b<=2401,"oracle_intermediate_bits");return x;}
 function rational(n,d=1n){
  tick();W.rationals++;raw(n);raw(d);need(d!==0n,"oracle_zero_denominator");
  if(d<0n){n=-n;d=-d;}
  let a=n<0n?-n:n,b=d;
  while(b!==0n){tick();W.gcd_steps++;const r=a%b;a=b;b=r;}
  n/=a;d/=a;const bits=Math.max(size(n),size(d));
  W.max_result_bits=Math.max(W.max_result_bits,bits);need(bits<=1200,"oracle_result_bits");
  return[n,d];
 }
 const add=(x,y)=>rational(raw(x[0]*y[1]+y[0]*x[1]),raw(x[1]*y[1]));
 const sub=(x,y)=>rational(raw(x[0]*y[1]-y[0]*x[1]),raw(x[1]*y[1]));
 const mul=(x,y)=>rational(raw(x[0]*y[0]),raw(x[1]*y[1]));
 const div=(x,y)=>rational(raw(x[0]*y[1]),raw(x[1]*y[0]));
 function cmp(x,y){tick();W.comparisons++;const t=raw(x[0]*y[1]-y[0]*x[1]);return t<0n?-1:t>0n?1:0;}
 const txt=x=>String(x[0])+"/"+String(x[1]),Z=[0n,1n],ONE=[1n,1n],Q=1n<<52n;
 try{
  need(Array.isArray(words)&&words.length===4&&words.every(s=>typeof s==="string"&&/^[0-9a-f]{16}$/.test(s)),"oracle_word_shape");
  const z=[];
  for(const word of words){
   const u=BigInt("0x"+word),e=Number((u>>52n)&2047n),fraction=u&((1n<<52n)-1n);
   need(e!==2047,"oracle_nonfinite");
   const mantissa=e===0?fraction:(1n<<52n)+fraction;
   const power=e===0?-1074:e-1075;
   let x=power<0?rational(mantissa,1n<<BigInt(-power)):rational(mantissa<<BigInt(power));
   if(u>>63n)x=[-x[0],x[1]];
   need(cmp([x[0]<0n?-x[0]:x[0],x[1]],[1n<<64n,1n])<=0,"oracle_score_bound");
   z.push(x);out.prefix.decoded.push(txt(x));
  }
  let chosen=null;
  for(let mask=1;mask<16;mask++){
   W.subsets++;const selected=[];
   for(let i=0;i<4;i++)if(mask&(1<<i))selected.push(i);
   let total=Z;for(const i of selected)total=add(total,z[i]);
   const theta=div(sub(total,ONE),[BigInt(selected.length),1n]);
   let feasible=true;
   for(let i=0;i<4;i++){
    const c=cmp(z[i],theta);
    if(mask&(1<<i)){if(c<=0)feasible=false;}else if(c>0)feasible=false;
   }
   if(feasible){
    need(chosen===null,"oracle_nonunique_positive_active_set");
    const p=z.map((x,i)=>(mask&(1<<i))?sub(x,theta):Z);
    let sum=Z;for(const x of p)sum=add(sum,x);need(cmp(sum,ONE)===0,"oracle_unit_mass");
    chosen={mask,selected,theta,p};out.prefix.feasible_masks.push(mask);
   }
  }
  need(chosen!==null,"oracle_no_KKT_set");
  const floors=[],remainders=[];
  for(const x of chosen.p){
   const scaled=mul(x,[Q,1n]);tick();const q=scaled[0]/scaled[1];
   floors.push(q);remainders.push(sub(scaled,[q,1n]));
  }
  const missing=Q-floors.reduce((a,b)=>a+b,0n);need(missing>=0n&&missing<=3n,"oracle_deficit");
  const counts=floors.slice(),used=[false,false,false,false];
  for(let j=0;j<Number(missing);j++){
   let best=-1;for(let i=0;i<4;i++)if(!used[i]&&(best<0||cmp(remainders[i],remainders[best])>0))best=i;
   need(best>=0,"oracle_remainder_selection");used[best]=true;counts[best]++;
  }
  need(counts.reduce((a,b)=>a+b,0n)===Q,"oracle_Q52_sum");
  for(let i=0;i<4;i++){
   const difference=sub([counts[i],Q],chosen.p[i]),magnitude=[difference[0]<0n?-difference[0]:difference[0],difference[1]];
   need(cmp(magnitude,[1n,Q])<0,"oracle_coordinate_error");
  }
  out.counts=counts.map(String);out.active_set=chosen.selected;out.projected=chosen.p.map(txt);
  out.theta=txt(chosen.theta);out.complete=true;
 }catch(e){out.complete=false;out.first_error={type:e.name||"Error",message:String(e.message||e)};}
 return out;
}
