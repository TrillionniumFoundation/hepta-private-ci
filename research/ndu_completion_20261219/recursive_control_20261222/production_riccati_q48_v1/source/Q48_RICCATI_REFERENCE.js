"use strict";
function createProductionRiccatiReference() {
  const Q=1n<<32n,S=1n<<48n,D=1n<<38n,U128=(1n<<128n)-1n,I128=(1n<<127n)-1n;
  const work={guards:0,unsigned_ops:0,signed_checks:0,exp_calls:0,term_steps:0,mean_calls:0,select_calls:0,
    max_unsigned_bits:0,max_signed_magnitude_bits:0,first_error:null};
  const limits={guards:200000,unsigned_ops:20000,exp_calls:8,term_steps:280,mean_calls:48,select_calls:5};
  let pending=null,lastReturned=null;
  function need(v,s){if(++work.guards>limits.guards||!v){if(work.first_error===null)work.first_error=s;throw Error("Q48 reference: "+s);}}
  function charge(k){need(work[k]<limits[k],"cap "+k);work[k]++;}
  function bits(v){return (v<0n?-v:v).toString(2).length;}
  function unsigned(v){need(typeof v==="bigint"&&v>=0n&&v<=U128,"u128 range");work.max_unsigned_bits=Math.max(work.max_unsigned_bits,bits(v));return v;}
  function signed(v){work.signed_checks++;need(typeof v==="bigint"&&v>=-I128-1n&&v<=I128,"i128 range");work.max_signed_magnitude_bits=Math.max(work.max_signed_magnitude_bits,bits(v));return v;}
  function add(a,b){charge("unsigned_ops");return unsigned(unsigned(a)+unsigned(b));}
  function sub(a,b){charge("unsigned_ops");need(a>=b,"unsigned subtraction");return unsigned(unsigned(a)-unsigned(b));}
  function mul(a,b){charge("unsigned_ops");return unsigned(unsigned(a)*unsigned(b));}
  function floor(a,b){charge("unsigned_ops");unsigned(a);unsigned(b);need(b>0n,"positive denominator");return unsigned(a/b);}
  function ceil(a,b){const q=floor(a,b);return a%b===0n?q:add(q,1n);}
  function integer(s){need(typeof s==="string"&&s.length<=42&&/^-?(0|[1-9][0-9]*)$/.test(s)&&s!=="-0","canonical bounded integer");return signed(BigInt(s));}
  const word=v=>v.toString();
  function exponential(p,d) {
    charge("exp_calls");need(Array.isArray(p)&&p.length===2,"two P words");
    const ps=p.map(integer);ps.forEach(x=>need(x>=-Q&&x<=Q,"P domain before arithmetic"));
    need(Number.isSafeInteger(d)&&d>=0&&d<=9,"integer duration");
    const numerator=signed(signed(4n*Q-ps[0])-ps[1]),U=mul(unsigned(numerator),BigInt(d));
    need(U<=54n*Q,"original Q38 argument");
    const row={P:p.slice(),duration:d,U:word(U),terms:[],tail:null,E:null};
    pending={kind:"exponential",row};
    if(U===0n){row.tail="0";row.E=[word(S),word(S)];lastReturned=row;pending=null;return row;}
    let lo=S,hi=S,loSum=S,hiSum=S;
    for(let k=1;k<=40;k++){
      charge("term_steps");const denominator=mul(BigInt(k),D);
      lo=floor(mul(lo,U),denominator);hi=ceil(mul(hi,U),denominator);
      loSum=add(loSum,lo);hiSum=add(hiSum,hi);
      row.terms.push({k,lo:word(lo),hi:word(hi),sum_lo:word(loSum),sum_hi:word(hiSum)});
    }
    const tailNumerator=mul(mul(hi,U),42n);
    const tailDenominator=mul(41n,sub(mul(42n,D),U));
    const tail=ceil(tailNumerator,tailDenominator),upper=add(hiSum,tail);
    need(loSum>=S&&loSum<=upper&&2n*upper<5n*S,"proved E box");
    need(upper-loSum<=54n,"proved Q48 width");
    row.tail=word(tail);row.tail_numerator=word(tailNumerator);row.tail_denominator=word(tailDenominator);
    row.E=[word(loSum),word(upper)];lastReturned=row;pending=null;return row;
  }
  function negativeOutward(n,d) {
    unsigned(n);unsigned(d);need(n<=I128&&d<=I128,"signed-equivalent operands");
    const lo=signed(-ceil(n,d)),hi=signed(-floor(n,d));
    return {lo:word(lo),hi:word(hi)};
  }
  function meanFlow(expRow,children) {
    charge("mean_calls");need(Array.isArray(children)&&children.length>=1&&children.length<=64,"positive finite support");
    const E=expRow.E.map(integer);need(E[0]>=S&&E[0]<=E[1]&&2n*E[1]<5n*S,"admitted E interval");
    let M=0n,Zlower=0n,Zupper=0n,widthNumerator=0n;
    const row={P:expRow.P,duration:expRow.duration,U:expRow.U,E:expRow.E,children,M:null,Z:null,
      numerator:null,denominator:null,value:null,mean_width_numerator:null};
    pending={kind:"conditional_mean_flow",row};
    for(const child of children){
      need(Array.isArray(child)&&child.length===3,"count/lo/hi row");
      const count=integer(child[0]),lo=integer(child[1]),hi=integer(child[2]);
      need(count>=1n&&count<=64n,"positive multiplicity");
      need(lo>=-4n*Q&&lo<=hi&&hi<=0n,"child box before negation");
      M=add(M,count);need(M<=64n,"same-law total mass");
      Zlower=add(Zlower,mul(count,unsigned(-lo)));Zupper=add(Zupper,mul(count,unsigned(-hi)));
      widthNumerator=add(widthNumerator,mul(count,unsigned(hi-lo)));
    }
    need(M>=1n&&Zupper<=Zlower&&Zlower<=4n*Q*M,"mean numerator bounds");
    function image(e,Z) {
      const n=mul(mul(mul(4n,e),Z),Q);
      const den=add(mul(mul(mul(4n,S),M),Q),mul(sub(e,S),Z));
      need(den>0n&&n<(1n<<124n)&&den<(1n<<90n),"proved Mobius integer bounds");
      return {n,den};
    }
    const lower=image(E[1],Zlower),upper=image(E[0],Zupper);
    const lo=signed(-ceil(lower.n,lower.den)),hi=signed(-floor(upper.n,upper.den));
    need(lo>=-4n*Q&&lo<=hi&&hi<=0n,"outward value box");
    Object.assign(row,{M:word(M),Z:[word(Zlower),word(Zupper)],
      numerator:[word(lower.n),word(upper.n)],denominator:[word(lower.den),word(upper.den)],
      value:[word(lo),word(hi)],mean_width_numerator:word(widthNumerator)});
    lastReturned=row;pending=null;return row;
  }
  function chooseStrict(menu) {
    charge("select_calls");need(Array.isArray(menu)&&menu.length>=1&&menu.length<=4,"legal menu");
    const values=menu.map(v=>{need(Array.isArray(v)&&v.length===2,"action interval");const x=v.map(integer);
      need(x[0]>=-4n*Q&&x[0]<=x[1]&&x[1]<=0n,"action box");return x;});
    const selected=[];
    for(let a=0;a<values.length;a++)if(values.every((v,b)=>a===b||values[a][0]>v[1]))selected.push(a);
    need(selected.length<=1,"unique strict interval winner");
    return selected.length===1?{status:"selected",index:selected[0]}:{status:"ambiguity",index:null};
  }
  return {exponential,meanFlow,negativeOutward,chooseStrict,snapshot:()=>({...work}),
    failurePrefix:()=>({pending,last_returned:lastReturned})};
}
return {createProductionRiccatiReference};
