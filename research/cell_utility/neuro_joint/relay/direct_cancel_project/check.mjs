// Independent floating check. Enumerate grid competitors against the
// smooth active-constraint solution. The production code uses rationals.
const simplex = n => {
  const out = [];
  for(let i=0;i<=n;i++)for(let j=0;j<=n-i;j++)out.push([i/n,j/n,(n-i-j)/n]);
  return out;
};
const d2=(p,q)=>p.reduce((s,x,i)=>s+(x-q[i])**2,0);
const vertices=simplex(1);
const deficit=(p,r)=>Math.max(...vertices.map(e=>d2(r,e)-d2(p,e)));
const eps=1e-11;
function project(p,q,b){
  if(!b)return [p,0];
  if(deficit(p,q)<=b+eps)return [q,1];
  for(const e of vertices){
    const a=Math.sqrt((d2(p,e)+b)/d2(q,e));
    if(a>=1)continue;
    const r=e.map((x,i)=>x+a*(q[i]-x));
    if(deficit(p,r)<=b+eps)return [r,2];
  }
  const candidates=[];
  for(const h of [0,1,2]){
    const s=(Math.sqrt(p[h]**2+2*b/3)-p[h])/2;
    const r=p.map((x,i)=>x+(i===h?2:-1)*s);
    if(Math.min(...r)>=-eps)candidates.push(r);
  }
  if(!candidates.length)throw Error("no pair point");
  return [candidates.sort((x,y)=>d2(x,q)-d2(y,q))[0],3];
}
function verify(){
  const inputs=simplex(6),grid=simplex(17),counts=[0,0,0,0];
  let comparisons=0;
  for(const p of inputs)for(const b of [0,1e-9,1e-4,.01,.12,.5,1,2]){
    const feasible=grid.filter(v=>deficit(p,v)<=b+eps);
    for(const q of inputs){
      const [r,active]=project(p,q,b);
      counts[active]++;
      if(deficit(p,r)>b+eps||Math.min(...r)<-eps)throw Error("feasibility");
      for(const x of feasible){
        comparisons++;
        const dot=r.reduce((s,y,j)=>s+(q[j]-y)*(x[j]-y),0);
        if(d2(r,q)>d2(x,q)+eps||dot>eps)throw Error("variational inequality");
      }
    }
  }
  return {counts,comparisons};
}
console.log(JSON.stringify(verify()));