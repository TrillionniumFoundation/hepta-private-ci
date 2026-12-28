"use strict";
function reviewQ48(h,source,actual){
 const R={schema:"hepta.root.riccati-Q48-review.v1",complete:false,first_error:null,checks:0,exp_profiles:0,rounded_term_steps:0,exact_Taylor_terms:0,conditional_flows:0,signed_cases:0,selection_cases:0,new_Rust_calls:0,new_H:0,new_model:0,new_Reader:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const Q=1n<<32n,S=1n<<48n,D=1n<<38n,one={n:1n,d:1n};
 function rat(n,d=1n){ck(d!==0n,"nonzero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return {n:n/a,d:d/a};}
 const add=(x,y)=>rat(x.n*y.d+y.n*x.d,x.d*y.d),neg=x=>rat(-x.n,x.d),sub=(x,y)=>add(x,neg(y)),mul=(x,y)=>rat(x.n*y.n,x.d*y.d),div=(x,y)=>rat(x.n*y.d,x.d*y.n),cmp=(x,y)=>x.n*y.d-y.n*x.d,rd=x=>rat(BigInt(x[0]),BigInt(x[1]));
 const floor=x=>x.n>=0n?x.n/x.d:-((-x.n+x.d-1n)/x.d),ceil=x=>-floor(neg(x)),up=(n,d)=>n/d+(n%d===0n?0n:1n);
 const sameRat=(saved,v,label)=>ck(cmp(rd(saved),v)===0n,label);
 function members(b){const m={};for(const x of b.payloads){ck(h.utf8(x.content).length===x.bytes&&h.sha256(x.content)===x.sha256,"member pin");ck(m[x.name]===undefined,"unique member");m[x.name]=x.content;}return m;}
 try{
  const sm=members(source),am=members(actual);for(const k of Object.keys(sm))ck(sm[k]===am[k],"frozen member unchanged");
  const x=JSON.parse(am["actual_v1/RESULT.json"]),p=JSON.parse(am["PLAN.json"]),execution=JSON.parse(am["actual_v1/EXECUTION.json"]);
  ck(x.complete&&x.first_error===null&&execution.complete&&execution.entry_calls===1&&same(x.plan,p),"complete original fixed entry");
  for(const k of ["H","model","Reader","training","production_Rust_calls","owner_mutations"])ck(x[k]===0,"scope "+k);
  ck(execution.result_bytes===h.utf8(am["actual_v1/RESULT.json"]).length&&execution.result_sha256===h.sha256(am["actual_v1/RESULT.json"]),"actual result pin");
  const exact=[];
  for(let i=0;i<8;i++){
   const f=p.profiles[i],r=x.exponentials[i],pl=BigInt(f.P[0]),pr=BigInt(f.P[1]),U=(4n*Q-pl-pr)*BigInt(f.duration);
   ck(same(r.P,f.P)&&r.duration===f.duration&&BigInt(r.U)===U&&U>=0n&&U<=54n*Q,"exact P and clock");
   let lo=S,hi=S,lSum=S,hSum=S;
   if(U!==0n){ck(r.terms.length===40,"forty positive terms");
    for(let k=1;k<=40;k++){lo=lo*U/(BigInt(k)*D);hi=up(hi*U,BigInt(k)*D);lSum+=lo;hSum+=hi;const t=r.terms[k-1];
     ck(t.k===k&&BigInt(t.lo)===lo&&BigInt(t.hi)===hi&&BigInt(t.sum_lo)===lSum&&BigInt(t.sum_hi)===hSum,"integer recurrence and sums");
     ck(k===1?hi===lo:k===2?hi-lo<=1n:hi-lo<=2n,"per-term rounding bound");if(k>=16)ck(lo===0n,"lower terms vanish");if(k>=17)ck(hi===1n,"upper tail one");R.rounded_term_steps++;
    }
    const tn=hi*U*42n,td=41n*(42n*D-U);ck(BigInt(r.tail_numerator)===tn&&BigInt(r.tail_denominator)===td&&BigInt(r.tail)===up(tn,td)&&up(tn,td)===1n,"outward geometric tail");hSum+=up(tn,td);
   }else ck(r.terms.length===0&&r.tail==="0","exact zero clock");
   ck(BigInt(r.E[0])===lSum&&BigInt(r.E[1])===hSum&&hSum-lSum<=54n&&2n*hSum<5n*S,"E enclosure integers");
   let sum=rat(0n),power=1n,dpower=1n,factorial=1n,term=one;
   for(let k=0;k<=48;k++){if(k){power*=U;dpower*=D;factorial*=BigInt(k);R.exact_Taylor_terms++;}term=rat(power,dpower*factorial);sum=add(sum,term);}
   const u=rat(U,D),tail=div(div(mul(term,u),rat(49n)),sub(one,div(u,rat(50n)))),upper=add(sum,tail);exact.push([sum,upper]);
   sameRat(r.independent.reference_E[0],sum,"independent exact E lower");sameRat(r.independent.reference_E[1],upper,"independent exact E upper");
   ck(cmp(rat(lSum,S),sum)<=0n&&cmp(upper,rat(hSum,S))<=0n,"Q48 contains original exponential");R.exp_profiles++;
  }
  const mobius=(e,y)=>div(mul(mul(rat(4n),e),y),add(rat(4n),mul(sub(one,e),y)));
  for(let i=0;i<48;i++){
   const r=x.flows[i],fi=Math.floor(i/6),mi=i%6,law=p.means[mi],er=x.exponentials[fi];ck(r.profile===p.profiles[fi].name&&r.mean_case===law.name&&same(r.children,law.children)&&same(r.E,er.E),"fixed same-law flow");
   let mass=0n,zlo=0n,zhi=0n;for(const [cs,ls,hs]of law.children){const c=BigInt(cs),l=BigInt(ls),u=BigInt(hs);ck(c>=1n&&l>=-4n*Q&&l<=u&&u<=0n,"child domain");mass+=c;zlo-=c*l;zhi-=c*u;}
   ck(mass>=1n&&mass<=64n&&BigInt(r.M)===mass&&BigInt(r.Z[0])===zlo&&BigInt(r.Z[1])===zhi,"unrounded conditional numerator");
   const lows=[BigInt(er.E[1]),BigInt(er.E[0])],zs=[zlo,zhi],v=[];
   for(let j=0;j<2;j++){const e=lows[j],z=zs[j],n=4n*e*z*Q,den=4n*S*mass*Q+(e-S)*z;
    ck(BigInt(r.numerator[j])===n&&BigInt(r.denominator[j])===den&&n<1n<<124n&&den>0n&&den<1n<<90n,"exact Mobius checked-width integers");v[j]=j===0?-up(n,den):-(n/den);ck(BigInt(r.value[j])===v[j],"negative outward rounding");}
   ck(v[0]>=-4n*Q&&v[0]<=v[1]&&v[1]<=0n,"preserved value box");
   const means=[rat(-zlo,mass*Q),rat(-zhi,mass*Q)];for(let j=0;j<2;j++)sameRat(r.independent.reference_mean[j],means[j],"exact conditional mean");
   const a=mobius(exact[fi][1],means[0]),b=mobius(exact[fi][0],means[1]),N96=1n<<96n;
   const ref=[rat(floor(mul(a,rat(N96))),N96),rat(ceil(mul(b,rat(N96))),N96)];
   for(let j=0;j<2;j++)sameRat(r.independent.reference_Q96[j],ref[j],"independent original outward flow endpoint");
   ck(cmp(rat(v[0],Q),ref[0])<=0n&&cmp(ref[1],rat(v[1],Q))<=0n,"production interval contains exact reference");
   const width=sub(rat(zlo,mass),rat(zhi,mass)),diameter=add(mul(rat(lows[0],S),width),rat(Q*(lows[0]-lows[1]),S));
   ck(v[1]-v[0]<=ceil(diameter)+1n,"recursive input-width propagation");if(law.point)ck(v[1]-v[0]<=2n,"point-input two-tick bound");R.conditional_flows++;
  }
  for(const r of x.signed){const n=BigInt(r.fixture.n),d=BigInt(r.fixture.d);ck(r.returned.lo===(-up(n,d)).toString()&&r.returned.hi===(-(n/d)).toString()&&same([r.returned.lo,r.returned.hi],r.fixture.expected),"signed rational vector");R.signed_cases++;}
  for(const r of x.selectors){const menu=r.fixture.menu.map(v=>v.map(BigInt)),w=[];for(let a=0;a<menu.length;a++)if(menu.every((v,b)=>b===a||menu[a][0]>v[1]))w.push(a);const expected=w.length?{status:"selected",index:w[0]}:{status:"ambiguity",index:null};ck(w.length<=1&&same(r.returned,expected)&&same(expected,r.fixture.expected),"strict selection including touching interval ambiguity");R.selection_cases++;}
  let f16=1n;for(let k=1n;k<=16n;k++)f16*=k;ck(27n**16n<(1n<<32n)*f16&&54n*1472n<237n*S,"global integer inequalities");
  ck(x.work.Q48_reference.first_error===null&&x.work.Q48_reference.term_steps===280&&x.work.original_exact.flow_calls===48,"original work counts");
  R.universal_bounds_reviewed={E_width_Q48:54,point_child_output_width_Q32:2,numerator_bits_strictly_below:124,denominator_bits_strictly_below:90};
  R.selection_fixture_scope="up to four actions in this frozen mathematical reference; production MP1 must retain all five owner actions";
  R.recursive_total_width_is_not_two_ticks=true;R.complete=true;
 }catch(e){R.first_error=String(e?.message??e);}
 return R;
}
return {reviewQ48};
