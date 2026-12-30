'use strict';
// Arithmetic comparison only. No imports from the pinned implementation.
function reference(mode='vectors'){
  const check=(ok,key)=>{if(!ok)throw Error(key)};
  const m=2n**63n;
  const gcd=(a,b)=>{while(b)[a,b]=[b,a%b];return a};
  const sum=a=>a.reduce((s,x)=>s+x,0n);
  const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
  const width=n=>n===0n?0:n.toString(2).length;
  const bits=(a,b)=>Math.max(width(a),width(b));
  function r(n,d=1n){
    check(n>=0n&&d>0n,'rational');
    let g=gcd(n,d);return [n/g,d/g];
  }
  const unit=v=>v.map(n=>r(n,sum(v)));
  const zero=r(0n);
  const norm=(v)=>{let d=v.reduce((d,[,b])=>d*b,1n);return sum(v.map(([a,b])=>a*(d/b)))===d};
  const encode=x=>JSON.stringify(x,(_,v)=>typeof v==='bigint'?v.toString():v);
  function kernel(name,step,n) {
    let z=0,y=2,actions=1,target=0;
    function weight(a,i,j,t) {
      if(name==='joint')return BigInt(1+(17*(step+1)+13*(a+1)+7*(i+1)+5*(j+1)+3*(t+1)+11*(j+1)*(t+1)*(a+1)*(i+1))%23);
      if(name==='max')return 1n;
      if(i!==j)return 0n;
      if(name==='wide65'&&step===0)return t===0?1n:m+BigInt(i)-1n;
      if(name==='rare'&&step===0&&i<2)return t===0?1n:m-1n;
      if(name==='rare'&&step===1&&i===2)return BigInt(t);
      return BigInt(1-t);
    }
    if(name==='joint'){actions=2;y=4;target=[1,2,0,3][step%4];z=(step+1)%2}
    if(name==='max'){actions=8;y=16;z=7;target=15}
    if(name==='absent')target=1;
    if(name==='predict')target=null;
    const k=seq(actions,a=>seq(n,i=>{
      const row=seq(n,j=>seq(y,t=>weight(a,i,j,t)));
      const den=sum(row.flat());
      return row.map(xs=>xs.map(x=>r(x,den)));
    }));
    for(let rows of k)for(let row of rows){
      check(norm(row.flat())&&row.flat().every(([a,b])=>bits(a,b)<=64),'kernel domain');
    }
    return {k:k[z],y,target};
  }
  // Direct unnormalized integer oracle with a shared denominator over all hidden states.
  function integer(prior,{k,y}){
    const n=prior.length;
    let den=1n;
    for(let i=0;i<n;i++)for(let [,d] of k[i].flat()){
      const u=d*prior[i][1];den=den/gcd(den,u)*u;
    }
    let masses=seq(y,t=>seq(n,j=>sum(seq(n,i=>{
      const [p,b]=prior[i],[a,c]=k[i][j][t];
      return p*a*(den/(b*c));
    }))));
    const z=masses.map(sum);
    check(sum(z)===den,'oracle normalization');
    return {q:z.map(x=>r(x,den)),branches:masses.map((v,t)=>z[t]?unit(v):null)};
  }
  // Split by source state. Only the caller arithmetic and the requested call count are measured.
  function split(prior,{k,y},limit=4096){
    let peak=0,widthReduced=0,operations=0,calls=0;
    function calc(kind,[a,b],[c,d]){
      let nums=kind==='add'?[a*d,b*c,a*d+b*c,b*d]:kind==='mul'?[a*c,b*d]:[a*d,b*c];
      peak=Math.max(peak,...nums.map(width));
      check(peak<=limit,'RAW_BITS');
      operations++;check(operations<=4096,'OPS');
      const v=r(...nums.slice(-2));widthReduced=Math.max(widthReduced,bits(...v));return v;
    }
    const validate=v=>check(encode(v.reduce((s,x)=>calc('add',s,x),zero))===encode(r(1n)),'sum');
    const n=prior.length;
    validate(prior);
    let q=seq(y,()=>zero),joint=seq(y,()=>seq(n,()=>zero));
    for(let i=0;i<n;i++)if(prior[i][0]){
      calls++;check(calls<=8,'calls');
      // Direct algebra on a single kernel row, separate from the weighted integer oracle.
      for(let t=0;t<y;t++){
        const col=k[i].map(row=>row[t]);
        const p=col.reduce(([a,b],[c,d])=>r(a*d+b*c,b*d),zero);
        if(!p[0])continue;
        const w=calc('mul',prior[i],p);
        q[t]=calc('add',q[t],w);
        for(let j=0;j<n;j++){
          const [a,b]=col[j],v=r(a*p[1],b*p[0]);
          joint[t][j]=calc('add',joint[t][j],calc('mul',w,v));
        }
      }
    }
    validate(q);
    const branches=joint.map((row,t)=>{
      if(!q[t][0])return null;
      const v=row.map(x=>calc('div',x,q[t]));validate(v);return v;
    });
    return {joint:{q,branches},work:{calls,operations,peak,widthReduced}};
  }
  // Fully enumerate every pair of binary-state rows on the half-grid. Two outcomes per row.
  function stress(){
    const entries=[];
    for(let a=0;a<=2;a++)for(let b=0;b<=2-a;b++)for(let c=0;c<=2-a-b;c++){
      const v=unit([a,b,c,2-a-b-c].map(BigInt));
      entries.push([v.slice(0,2),v.slice(2)]);
    }
    const priors=[[1n,0n],[0n,1n],[1n,1n],[m,m+1n],[1n,2n**126n-1n]].map(unit);
    let comparisons=0,supported=0,impossible=0,localOnly=0,skipped=0,peak=0;
    for(let first of entries)for(let second of entries)for(let prior of priors){
      let k=[first,second],spec={k,y:2},direct=integer(prior,spec),res=split(prior,spec);
      check(encode(direct)===encode(res.joint),'stress');
      let active=prior.map(v=>v[0]!==0n);
      check(res.work.calls===active.filter(Boolean).length,'skipped');
      peak=Math.max(peak,res.work.peak);skipped+=2-res.work.calls;
      for(let y=0;y<2;y++){
        let pos=k.filter((row,i)=>active[i]&&row.some(j=>j[y][0])).length;
        if(pos){
          check(direct.q[y][0]!==0n&&norm(direct.branches[y]),'reachable');
          supported++;if(pos<res.work.calls)localOnly++;
        }else{check(direct.q[y][0]===0n&&direct.branches[y]===null,'no support');impossible++}
      }
      comparisons++;
    }
    return {rows:entries.length,priors:priors.length,comparisons,supported,impossible,localOnly,skipped,peak};
  }
  let out={},counts={};
  for(let [name,steps,initial] of [
    ['wide65',2,[1n,1n]],['rare',2,[1n,3n,m-4n]],['joint',12,[2n,0n,3n]],
    ['absent',1,[1n,1n]],['predict',1,[1n,1n]],['max',1,seq(8,()=>1n)]
  ]){
    let state=unit(initial);out[name]=[];
    for(let t=0;t<steps;t++){
      let spec=kernel(name,t,state.length);
      const {joint,work}=split(state,spec);
      check(encode(integer(state,spec))===encode(joint),'mixture mismatch');
      let y=spec.target,posterior=y===null?null:joint.branches[y];
      const status=y===null?'PREDICTED_ONLY':posterior?'UPDATED':'SUPPORT_MISMATCH';
      if(name==='wide65')check(encode(posterior)===encode(unit([m+1n,m])),'65 bits');
      if(name==='rare'&&t===1)check(encode(posterior)===encode(unit([1n,3n,0n])),'rare');
      if(name==='wide65'&&t===0){
        let stopped=false;
        try{split(state,spec,64)}catch(err){stopped=err.message==='RAW_BITS'}
        check(stopped,'raw bound');
      }
      out[name].push({...joint,status,work});
      const n=state.length,yCount=spec.y,A=name==='joint'?2:name==='max'?8:1;
      const J=work.calls, O=joint.branches.filter(Boolean).length;
      let P=0;
      for(let i=0;i<n;i++)if(state[i][0])for(let t=0;t<yCount;t++)
        if(spec.k[i].some(col=>col[t][0]))P++;
      const hostMul=P*(n+1),hostAdd=n+yCount+O*n+hostMul,hostDiv=O*n;
      check(hostMul+hostAdd+hostDiv===work.operations,'host work');
      const coreAdd=J*(n+A*n*n*yCount+n*n*yCount+n*yCount+yCount)+P*n;
      const coreMul=J*n*n*yCount,coreDiv=P*n,coreChecks=J*(n+A*n*n*yCount);
      const coreNorm=J*(2+A*n)+P,coreZero=coreNorm+J*(n+1)*yCount;
      if(!counts[name])counts[name]=[];
      counts[name].push({J,P,O,hostMul,hostAdd,hostDiv,coreAdd,coreMul,coreDiv,coreChecks,coreNorm,coreZero});
      state=posterior;
    }
  }
  if(mode==='counts'){
    const totals={};
    for(let m of Object.values(counts).flat())for(let [key,v] of Object.entries(m))
      totals[key]=(totals[key]||0)+v;
    return JSON.stringify({provided:'arithmetic model only, not Python receipts',totals,stress:stress(),counts},null,2)+'\n';
  }
  return encode(out)+'\n';
}
if(typeof module!=='undefined'&&require.main===module)process.stdout.write(reference(process.argv[2]));
