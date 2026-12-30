'use strict';
// Synthetic exact finite verification; no import or execution of upstream drafts.
function verify(){
  const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
  const sum=v=>v.reduce((a,b)=>a+b,0);
  const dot=(x,y)=>sum(x.map((a,i)=>a*y[i]));
  const diff=(x,y)=>sum(x.map((a,i)=>Math.max(0,a-y[i])));
  const plus=(x,y)=>x.map((a,i)=>a+y[i]);
  const mul=(x,s)=>x.map(a=>a*s);
  const seq=n=>Array.from({length:n},(_,i)=>i);
  function simplex(n,k) {
    return k===1?[[n]]:seq(n+1).flatMap(t=>simplex(n-t,k-1).map(a=>[t,...a]));
  }
  function completions(n,k) {return simplex(n-sum(k),k.length).map(r=>plus(k,r))}
  // Prediction is q/d; distances measured in units 1/(n*d).
  function project(n,k,q,d) {
    const L=mul(k,d),Q=mul(q,n),m=n-sum(k);
    const deficits=diff(L,Q),slots=Q.map((u,i)=>Math.max(0,u-L[i]));
    const floors=slots.map(u=>Math.floor(u/d));
    const order=seq(k.length).sort((a,b)=>slots[b]%d-slots[a]%d);
    const t=Math.max(0,m-sum(floors)),r=k.slice();
    let left=m;
    for(const i of order){const bulk=Math.min(left,floors[i]);left-=bulk;r[i]+=bulk}
    const near=deficits+t*d-sum(order.slice(0,t).map(i=>slots[i]%d));
    for(const i of order.slice(0,t))r[i]++;
    assert(left===t&&sum(r)===n&&diff(mul(r,d),Q)===near,'nearest witness');
    return [deficits,near];
  }
  const distance={rows:0,predictions:0,brute_pairs:0,positive_gaps:0,sharp_examples:0};
  for(let K=1;K<=4;K++)for(let n=1;n<=6;n++){
    for(const row of simplex(n,K+1)){
      const k=row.slice(0,K),m=row[K],D=completions(n,k);
      const r=Math.min(m,Math.floor(K/2));
      distance.rows++;
      for(let d=1;d<=6;d++)for(const q of simplex(d,K)){
        const [dc,dd]=project(n,k,q,d);
        const brute=Math.min(...D.map(s=>diff(mul(s,d),mul(q,n))));
        assert(brute===dd&&dd>=dc&&(dd-dc)*K<=r*(K-r)*d,'distance');
        distance.predictions++;distance.brute_pairs+=D.length;
        if(dd>dc)distance.positive_gaps++;
      }
    }
  }
  for(let K=1;K<=16;K++)for(let n=1;n<=20;n++)for(let m=0;m<=n;m++){
    const k=Array(K).fill(0);k[0]=n-m;const r=Math.min(m,Math.floor(K/2));
    const d=K*n,q=Array(K).fill(r);q[0]+=K*(n-r);
    const [dc,dd]=project(n,k,q,d);
    assert(dc===0&&K*dd===r*(K-r)*d,'sharp');
    distance.sharp_examples++;
  }
  // A simplex vector in units 1/H. Move residual m to first, then at most e from last to first.
  function extreme(l,m,e,order){
    const p=l.slice(),first=order[0];p[first]+=m;
    for(const i of order.slice(1).reverse()){
      const take=Math.min(p[i],e);p[i]-=take;p[first]+=take;e-=take;
    }
    return p;
  }
  // For M=2, beta=1/2, the scaled value 2H*Phi is H + a - sqrt(b).
  function value(p,v,H){
    const u=dot(p,v);
    return [2*u,H*H+H*dot(p,v.map(x=>x*x))-u*u];
  }
  function compare([a,b],[c,d]){
    if(a<c)return -compare([c,d],[a,b]);
    const z=a-c,w=b-d-z*z;
    if(w<0)return 1;
    const left=4*z*z*d,right=w*w;
    assert(Number.isSafeInteger(left)&&Number.isSafeInteger(right),'exact squared comparison');
    return Math.sign(left-right);
  }
  function values(K){return K===0?[[]]:[-2,-1,0].flatMap(a=>values(K-1).map(v=>[a,...v]))}
  const bound={rows_with_epsilon:0,grid_membership:0,continuous_only:0,value_vectors:0,point_checks:0};
  for(let K=1;K<=4;K++)for(let n=1;n<=4;n++){
    const H=2*n,grid=simplex(H,K),V=values(K);
    for(const row of simplex(n,K+1)){
      const k=row.slice(0,K),D=completions(n,k).map(p=>mul(p,2)),l=mul(k,2),m=2*row[K];
      const distances=grid.map(p=>[p,diff(l,p),Math.min(...D.map(s=>diff(s,p)))]);
      for(let e=0;e<=H;e++){
        const C=[],A=new Set();
        for(const [p,dc,dd] of distances){
          bound.grid_membership++;
          if(dc<=e)C.push(p);
          if(dd<=e)A.add(p.join());else if(dc<=e)bound.continuous_only++;
          assert(dd>=dc,'nested sets');
        }
        bound.rows_with_epsilon++;
        for(const v of V){
          const order=seq(K).sort((i,j)=>v[j]-v[i]);
          const hi=extreme(l,m,e,order),lo=extreme(l,m,e,order.reverse());
          assert(A.has(hi.join())&&A.has(lo.join()),'discrete neighborhood attainable');
          const a=value(lo,v,H),b=value(hi,v,H),low=dot(lo,v),high=dot(hi,v);
          for(const p of C){
            const actual=dot(p,v),f=value(p,v,H);
            assert(low<=actual&&actual<=high&&compare(a,f)<=0&&compare(f,b)<=0,'robust extrema');
            bound.point_checks++;
          }
          bound.value_vectors++;
        }
      }
    }
  }
  // Outside beta*M<=1: beta=3, M=1, rho=1, lambda=c=e=0.
  // v=(-1,0), probability of failure 9/10; 10*Phi=21-3 sqrt(109) < -10.
  assert(9*109>31*31&&9*109<41*41,'strict interior counterexample with inactive clipping');
  const outside={beta:3,M:1,discrete_min_Phi:'-1',continuous_witness_Phi:'(21-3 sqrt(109))/10'};
  // Independently construct the outward dyadic radius by integer bisection.
  let a=0n,b=1n;
  for(let j=0n;j<=8n;j++){
    const z=2n*j+1n,t=z*3n**z*(j===8n?4n:1n);
    a=a*t+(j===8n?9n:2n)*b;b*=t;
  }
  const scale=1n<<32n;
  function radius(A,B,n){
    if(n===0n)return [null,scale];
    const x=A*n*(n+1n);let power=0n;
    while((B<<power)<x)power++;
    const u=power*a*scale*scale,d=2n*n*b;
    if(u>=d*scale*scale)return [Number(power),scale];
    let l=0n,r=scale;
    while(r>l+1n){const mid=(l+r)>>1n;if(mid*mid*d>=u)r=mid;else l=mid}
    assert(r*r*d>=u&&(r-1n)**2n*d<u,'minimal dyadic');
    return [Number(power),r];
  }
  function envelope(A,B,n){
    let best=scale,where=0n;
    for(let j=0n;;j++){
      const limit=B<<j;
      let l=0n,r=n+1n;
      while(r>l+1n){const x=(l+r)>>1n;if(A*x*(x+1n)<=limit)l=x;else r=x}
      const [,u]=radius(A,B,l);
      if(u<best){best=u;where=l}
      if(l===n)return [Number(best),String(where),Number(j)+1];
    }
  }
  const radii={K:2,N:1,delta:'1/2',through:4096,rises:0,strict_reductions:0,first_rise:null,envelope_comparisons:0};
  let prev=scale,prefix=scale;
  for(let n=0n;n<=4096n;n++){
    const [power,u]=radius(8n,1n,n);
    if(prev<u){
      radii.rises++;
      if(!radii.first_rise)radii.first_rise={n:Number(n),power,prev_units:Number(prev),current_units:Number(u)};
    }
    if(prefix>u)prefix=u;
    if(prefix<u)radii.strict_reductions++;
    if(n<128n||n%31n===0n||prev<u||n===4096n){
      const [best]=envelope(8n,1n,n);assert(best===Number(prefix),'prefix');
      radii.envelope_comparisons++;
    }
    prev=u;
  }
  const maxN=(1n<<63n)-1n;
  radii.max_parameters=envelope((1n<<16n)*((1n<<31n)-1n)*((1n<<128n)-1n),1n,maxN);
  assert(radii.rises>0&&radii.max_parameters[2]<=302,'radius boundary');
  return {distance,bound,outside,radii};
}
if(typeof module!=='undefined'&&require.main===module){
  const r=verify();require('node:assert/strict').deepEqual(r,require('./main_hcsn_delta_results.json'));
  console.log(JSON.stringify(r));
}
