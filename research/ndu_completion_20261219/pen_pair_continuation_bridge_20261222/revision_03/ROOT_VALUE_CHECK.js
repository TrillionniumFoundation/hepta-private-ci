const verifyNonlinearR3RetainedValues = function(input,result){
 const need=(ok,why)=>{if(!ok)throw Error(why);};
 const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a;};
 const q=(n,d=1n)=>{if(typeof n==="string"){const z=n.split("/");return q(BigInt(z[0]),z[1]?BigInt(z[1]):1n);}need(d!==0n,"nonzero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
 const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),cmp=(a,b)=>{const x=a[0]*b[1]-b[0]*a[1];return x<0n?-1:x>0n?1:0;};
 const str=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+a[1],abs=a=>a[0]<0n?neg(a):a;
 need(result.complete&&result.first_error===null&&result.calls.length===7&&result.checks.length===28&&result.checks.every(x=>x.passed),"fixed actual completion");
 need(JSON.stringify(result.inputs)===JSON.stringify(input),"actual inputs equal frozen inputs");
 const checked=[];
 for(let k=0;k<3;k++){
  const model=input.models[k].model,actual=result.calls[k].result;
  need(actual.complete&&actual.first_error===null,"completed finite model");
  const states=new Map(model.states.map(s=>[s.id,s])),old=new Map(),neo=new Map(),best=new Map(),rows=new Map(actual.records.map(r=>[r.state,r]));
