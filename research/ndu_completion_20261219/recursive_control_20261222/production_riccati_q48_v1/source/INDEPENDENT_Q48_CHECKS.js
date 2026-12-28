"use strict";
function createProductionRiccatiChecks(A) {
  const Q=1n<<32n,S=1n<<48n,D=1n<<38n;
  const work={assertions:0,exponentials:0,mean_flows:0,signed_cases:0,selectors:0,first_error:null};
  let pending=null;
  function check(v,s){work.assertions++;A.need(work.assertions<=20000,"Q48 checker assertion cap");
    if(!v){work.first_error=s;throw Error("Q48 independent: "+s);}}
  function read(s){check(typeof s==="string"&&s.length<=42&&/^-?(0|[1-9][0-9]*)$/.test(s)&&s!=="-0","canonical integer");return BigInt(s);}
  const str=x=>x.toString(),zero=A.zero;
  function positiveCeil(x){A.need(x.n>=0n&&x.d>0n,"positive ceiling");return x.n/x.d+(x.n%x.d===0n?0n:1n);}
  function exponential(row,fixture) {
    work.exponentials++;
    check(JSON.stringify(row.P)===JSON.stringify(fixture.P)&&row.duration===fixture.duration,"fixed P/clock identity");
    const p=fixture.P.map(read),U=(4n*Q-p[0]-p[1])*BigInt(fixture.duration);
    check(read(row.U)===U&&U>=0n&&U<=54n*Q,"exact original coefficient argument");
    const E=row.E.map(read),ref=A.exponential(A.rat(U,D));pending={kind:"exp_reference",reference:A.packInterval(ref),row};
    check(E[0]>=S&&E[0]<=E[1]&&2n*E[1]<5n*S,"E invariant box");
    check(E[1]-E[0]<=54n,"uniform Q48 interval width");
    check(A.cmp(A.rat(E[0],S),ref[0])<=0&&A.cmp(ref[1],A.rat(E[1],S))<=0,"independent 48-term exact enclosure contained");
    if(U===0n){
      check(row.terms.length===0&&E[0]===S&&E[1]===S&&read(row.tail)===0n,"zero-clock exact branch");
    }else{
      check(row.terms.length===40,"all forty returned terms");
      let lo=S,hi=S,sumLo=S,sumHi=S;
      for(let k=1;k<=40;k++){
        const t=row.terms[k-1],den=BigInt(k)*D,nlo=lo*U,nhi=hi*U;
        lo=nlo/den;hi=nhi/den+(nhi%den===0n?0n:1n);sumLo+=lo;sumHi+=hi;
        check(t.k===k&&read(t.lo)===lo&&read(t.hi)===hi,"independent integer recurrence");
        check(read(t.sum_lo)===sumLo&&read(t.sum_hi)===sumHi,"cumulative rounded sums");
        check(hi>=lo&&(k===1?hi===lo:k===2?hi-lo<=1n:hi-lo<=2n),"term interval width proof");
        if(k>=16)check(lo===0n,"lower tail terms vanish from sixteen");
        if(k>=17)check(hi===1n,"upper tail terms equal one from seventeen");
      }
      const n=hi*U*42n,den=41n*(42n*D-U),tail=n/den+(n%den===0n?0n:1n);
      check(den>0n&&read(row.tail_numerator)===n&&read(row.tail_denominator)===den,"tail rational fields");
      check(tail===1n&&read(row.tail)===1n,"positive-clock tail ceil one tick");
      check(E[0]===sumLo&&E[1]===sumHi+tail,"complete E interval");
      check(read(row.terms[0].lo)===1024n*U,"first term exact Q38 divisibility");
    }
    pending=null;return {reference_E:A.packInterval(ref),width_Q48_ticks:str(E[1]-E[0])};
  }
  function meanFlow(row,fixture,expRow) {
    work.mean_flows++;
    check(JSON.stringify(row.children)===JSON.stringify(fixture.children),"fixed mean fixture");
    check(row.U===expRow.U&&JSON.stringify(row.E)===JSON.stringify(expRow.E),"same returned exponential");
    let M=0n,Zlo=0n,Zhi=0n,width=0n;
    const children=fixture.children.map(raw=>{
      const count=read(raw[0]),lo=read(raw[1]),hi=read(raw[2]);
      M+=count;Zlo-=count*lo;Zhi-=count*hi;width+=count*(hi-lo);
      return [Number(count),[A.rat(lo,Q),A.rat(hi,Q)]];
    });
    check(read(row.M)===M&&M>=1n&&M<=64n&&read(row.Z[0])===Zlo&&read(row.Z[1])===Zhi,"unrounded conditional law mass");
    check(read(row.mean_width_numerator)===width,"mean width numerator");
    const E=row.E.map(read),values=row.value.map(read);
    for(const [j,e,Z] of [[0,E[1],Zlo],[1,E[0],Zhi]]){
      const numerator=4n*e*Z*Q,denominator=4n*S*M*Q+(e-S)*Z;
      check(read(row.numerator[j])===numerator&&read(row.denominator[j])===denominator,"independent rational Mobius integers");
      check(numerator<(1n<<124n)&&denominator>=4n*S*M*Q&&denominator<10n*S*M*Q,"proved i128/u128 magnitude and positive denominator");
      const floor=numerator/denominator,ceil=floor+(numerator%denominator===0n?0n:1n);
      check(values[j]===(j===0?-ceil:-floor),"negative floor/ceil outward direction");
    }
    check(values[0]>=-4n*Q&&values[0]<=values[1]&&values[1]<=0n,"value box preserved");
    const mean=A.mean(children),original=A.flow(expRow.P.map(Number),expRow.duration,mean);
    pending={kind:"original_mean_before_flow",reference_mean:A.packInterval(mean),reference_value:A.packInterval(original),row};
    check(A.cmp(A.rat(values[0],Q),original[0])<=0&&A.cmp(original[1],A.rat(values[1],Q))<=0,"Q32 interval contains original Q96 late backup");
    const diameter=A.add(A.mul(A.rat(E[1],S),A.rat(width,M)),A.rat(Q*(E[1]-E[0]),S));
    check(values[1]-values[0]<=positiveCeil(diameter)+1n,"Lipschitz plus outward-rounding width");
    if(fixture.point)check(values[1]-values[0]<=2n,"point conditional mean at most two Q32 ticks");
    if(fixture.name==="minus_four_endpoint")check(values[0]===-4n*Q&&values[1]===-4n*Q,"minus four fixed point exact");
    if(fixture.name==="zero_endpoint")check(values[0]===0n&&values[1]===0n,"zero fixed point exact");
    pending=null;return {reference_mean:A.packInterval(mean),reference_Q96:A.packInterval(original),Q32_width:str(values[1]-values[0]),
      proved_real_diameter_ticks:A.pack(diameter),point_mean:fixture.point};
  }
  function signed(row,fixture){
    work.signed_cases++;check(row.lo===fixture.expected[0]&&row.hi===fixture.expected[1],"known negative rational rounding vector");
  }
  function selector(row,fixture){
    work.selectors++;check(JSON.stringify(row)===JSON.stringify(fixture.expected),"strict separation or ambiguity");
  }
  function final(core,exact,plan){
    let factorial=1n;for(let k=2n;k<=16n;k++)factorial*=k;
    check(27n**16n<(1n<<32n)*factorial,"uniform true Taylor term sixteen below one tick");
    check(54n*1472n<237n*S,"E upper less than five halves");
    check(core.exp_calls===8&&core.term_steps===280&&core.mean_calls===48&&core.select_calls===5,"fixed production-reference counts");
    check(exact.exp_cache_entries===8&&exact.exp_terms===384&&exact.exp_cache_hits===48,"original Taylor reference work");
    check(exact.flow_calls===48&&exact.flow_returns===48&&exact.conditional_atoms===72,"original unrounded mean/flow reference counts");
    check(work.exponentials===8&&work.mean_flows===48&&work.signed_cases===6&&work.selectors===5,"fixed independent checker cases");
    check(core.first_error===null&&exact.first_error===null,"no hidden first failure");
    return {term16_numerator:str(27n**16n),term16_denominator:str((1n<<32n)*factorial),
      width_Q48_limit:54,point_width_Q32_limit:2,production_Rust_calls:0,H:0,model:0,Reader:0};
  }
  return {exponential,meanFlow,signed,selector,final,snapshot:()=>({...work}),failurePrefix:()=>({pending})};
}
return {createProductionRiccatiChecks};
