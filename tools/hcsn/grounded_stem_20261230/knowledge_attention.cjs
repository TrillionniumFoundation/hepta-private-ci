'use strict';
// Exact 32-sign queries. No answer, entity ID or desired relation is supplied to read().
const N=1017,W=77,D=32;
const modes={
  table:{kind:'table'},nearest:{kind:'nearest'},hcsn:{kind:'hcsn'},
  scaled:{kind:'softmax',beta:Math.sqrt(D)},
  edge:{kind:'softmax',beta:8.5},roundOnly:{kind:'softmax',beta:10},mid:{kind:'softmax',beta:12},sharp:{kind:'softmax',beta:24},
  u8mid:{kind:'softmax',beta:12,quant:true},u8sharp:{kind:'softmax',beta:24,quant:true},
  f32:{kind:'softmax',beta:24,float32:true}
};
const check=(ok,why)=>{if(!ok)throw Error(why)};
const round=v=>Number(v.toPrecision(10));
function code(i){
  check(i>=0&&i<2048&&Number.isInteger(i),'code domain');
  const a=new Int8Array(D);
  for(let u=0;u<D;u++){
    const f=1|(u<<1)|((u&1)?(u>>1)<<6:0)|(((u&6)===6?1:0)<<10);
    let t=i&f,v=1;while(t){v=-v;t&=t-1}a[u]=v;
  }
  return a;
}
function inverse(x,keys){
  // Invert the degree-two evaluation on the retained monomials; check all 32 symbols.
  let h=Number(x[0]<0),i=h;
  for(let b=0;b<5;b++)i|=(Number(x[1<<b]<0)^h)<<(b+1);
  for(let b=1;b<5;b++)i|=(Number(x[1|(1<<b)]<0)^Number(x[1]<0)^Number(x[1<<b]<0)^h)<<(b+5);
  i|=(Number(x[6]<0)^Number(x[2]<0)^Number(x[4]<0)^h)<<10;
  if(i>=N||x.length!==D)return -1;
  for(let j=0;j<D;j++)if(keys[i*D+j]!==x[j])return -1;
  return i;
}
function response(s){
  const d1=5/9,d2=(1+4*d1)/9,r=(3*d2-2*d1/3)/(3-2/3),j=2*(d2-r),k=1+2*(1-d2);
  const w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,a=k/4-b-u;
  const x=.825-.55*s,y=Math.max(0,x),z=Math.exp(-y),gap=-Math.expm1(-y);
  const call=Math.max(0,Math.min(1,gap*gap*((a/b)*(2+z)+(u/b)*(3+2*z+z*z))+(w/b)*(y*z**4-gap)));
  const put=(1+3*y)*Math.exp(-3*y),hit=(.625+.5*y)*z*z,lam=.5+hit,eq=.5/lam;
  const dt=.525,db=Math.exp(-.75*dt),delta=(lam-.75)*dt;
  const g=.1875*hit*dt*db*(delta===0?1:-Math.expm1(-delta)/delta);
  const next=.5*db+(1-db)*(3*call+9*put+4*eq*hit)/16+g*(.5-eq);
  return (next-.375)/(1+Math.exp(36-48*s));
}

// K and V use signed bytes. The shared codebook can also be regenerated from its address.
function build(name,keys){
  const profile=modes[name];
  check(profile&&keys.length===N*D,'model shape');
  const score=profile.kind==='table'?null:new Float64Array(N),out=new Float64Array(W),lut=profile.kind==='hcsn'?new Float64Array(D+1):null;
  if(lut)for(let k=0;k<=D;k++)lut[k]=response((2*k-D)/D)/response(1);
  const f=Math.fround;
  function prepare(x){
    if(profile.kind==='table')return inverse(x,keys);
    let top=-Infinity;
    for(let i=0;i<N;i++){
      let v=0;for(let b=0;b<D;b++)v+=x[b]*keys[i*D+b];
      score[i]=v;if(v>top)top=v;
    }
    if(profile.kind==='nearest')return top>=D-6?score.indexOf(top):-1;
    if(profile.kind==='hcsn'){
      for(let i=0;i<N;i++)score[i]=lut[(score[i]+D)>>1];
      return -2;
    }
    let den=0;
    if(profile.float32){
      for(let i=0;i<N;i++){
        const a=f(Math.exp(f(f(score[i]-top)*f(profile.beta/D))));score[i]=a;den=f(den+a);
      }
      for(let i=0;i<N;i++)score[i]=f(score[i]/den);
    }else{
      for(let i=0;i<N;i++){const a=Math.exp((score[i]-top)*profile.beta/D);score[i]=a;den+=a}
      for(let i=0;i<N;i++)score[i]/=den;
    }
    if(profile.quant){
      let sum=0;
      for(let i=0;i<N;i++){score[i]=Math.round(255*score[i]);sum+=score[i]}
      if(!sum)return -1;
      for(let i=0;i<N;i++)score[i]/=sum;
    }
    return -2;
  }
  function product(T,row){
    if(row===-1){out.fill(0);return out}
    if(row>=0){
      for(let j=0;j<W;j++)out[j]=T[row*W+j];return out;
    }
    out.fill(0);
    if(profile.float32){
      // Inputs are exactly -1, 0, 1. Only accumulation needs another rounding.
      for(let i=0;i<N;i++){
        const p=score[i],start=i*W;
        for(let j=0;j<W;j++)out[j]=f(out[j]+p*T[start+j]);
      }
    }else{
      for(let i=0;i<N;i++){
        const p=score[i],start=i*W;
        for(let j=0;j<W;j++)out[j]+=p*T[start+j];
      }
    }
    return out;
  }
  return {prepare,product,score,read(x,T){return product(T,prepare(x))}};
}
function context(K,P,F,extra){
  const records=P.extend(K,F,extra);
  const keys=new Int8Array(N*D);
  for(let i=0;i<N;i++)keys.set(code(i),i*D);
  for(let i=0;i<2048;i++)check(inverse(code(i),keys)===(i<N?i:-1),'inverse');
  return {...records,K,keys,F,extra};
}
function scenario(env,name){
  const {K,keys,table,out,lex,reader,extra}=env;
  const m=build(name,keys),prior=new Int8Array(N*W),child=new Int8Array(N*W),cert=new Int8Array(N*W);
  const a={parentMax:0,childMax:0,childRoundingErrors:0,childAmbiguousCells:0,childGate:true,
    minDiagonal:1,maxOff:0,maxL1:0,minSupport:N,maxSupport:0,
    maxProtectedDrift:0,driftAbove1eMinus12:0,protectedChanges:0,
    targetWords:0,targetCorrect:0,targetRejected:0,oldSingle:0,oldRight:0,oldRefused:0,
    editChangesOld:0,ambiguousOrEmpty:0,falseActivation:0};
  let maxAllDrift=0;
  for(let i=0;i<N;i++){
    const x=keys.subarray(i*D,(i+1)*D),row=m.prepare(x);
    check(row===i||row===-2,'admitted');
    let sum=0,support=0;
    for(let j=0;j<N;j++){
      const z=row===-2?m.score[j]:Number(i===j);
      if(z!==0)support++;
      sum+=Math.abs(z-Number(i===j));
      if(i===j)a.minDiagonal=Math.min(a.minDiagonal,z);else a.maxOff=Math.max(a.maxOff,Math.abs(z));
    }
    a.maxL1=Math.max(a.maxL1,sum);a.minSupport=Math.min(a.minSupport,support);a.maxSupport=Math.max(a.maxSupport,support);
    // K is fixed across the pair. Compute both full dense products including zeros.
    const before=m.product(table,row).slice(),after=m.product(out,row);
    for(let j=0;j<W;j++){
      const k=i*W+j,p=before[j],q=after[j];prior[k]=Math.round(p);child[k]=Math.round(q);
      const err=Math.abs(q-out[k]);cert[k]=Math.abs(q-child[k])<.25?child[k]:2;
      a.parentMax=Math.max(a.parentMax,Math.abs(p-table[k]));
      a.childMax=Math.max(a.childMax,err);
      if(out[k]!==child[k])a.childRoundingErrors++;
      if(Math.abs(q-child[k])>=.25)a.childAmbiguousCells++;
      if(err>=.25)a.childGate=false;
      const drift=Math.abs(q-p);maxAllDrift=Math.max(maxAllDrift,drift);
      if(out[k]===table[k]){
        a.maxProtectedDrift=Math.max(a.maxProtectedDrift,drift);
        if(drift>1e-12)a.driftAbove1eMinus12++;
        if(child[k]!==prior[k])a.protectedChanges++;
      }
    }
  }
  for(let i=1;i<=N;i++)for(let r=0;r<7;r++){
    const w=K.decode(table,i,r),v=K.decode(out,i,r),p=K.decode(child,i,r);
    if(w!==v){
      a.targetWords++;if(p===v)a.targetCorrect++;
      if(p<=0||p===K.AMB)a.targetRejected++;
    }
    if(lex[i]?.type!==K.DOMAIN[r])continue;
    const expected=K.traverse(lex,table,i,[r]),old=K.traverse(lex,prior,i,[r]),now=K.traverse(lex,child,i,[r]);
    if(old!==now)a.editChangesOld++;
    if(expected){
      a.oldSingle++;if(now===expected)a.oldRight++;if(!now)a.oldRefused++;
    }else{a.ambiguousOrEmpty++;if(now)a.falseActivation++}
  }
  function probes(read){
    const tally=[0,0,0,0];
    for(const [n,line] of extra.trim().split(/\r?\n/).entries()){
      const [cc,area,names]=line.split('|'),s=names.split('/')[0];
      const kind=cc==='US'?'state':n<60?'province':'territory';
      const tests=[
        ['Name the capital of the '+kind+' of '+area+'?',s],
        [s+' is the capital of which '+kind+'?',area],
        ['Which country contains the '+kind+' of '+area+'?',cc==='US'?'United States':'Canada'],
        ['Name the national capital of the country whose regional capital is '+s+'?',cc==='US'?'Washington DC':'Ottawa']
      ];
      for(let t=0;t<tests.length;t++)if(read.ask(tests[t][0]).includes(tests[t][1]))tally[t]++;
    }
    return tally;
  }
  a.maxAllDrift=maxAllDrift;
  a.task=probes(reader(child));a.taskPerWordVeto=probes(reader(cert));
  for(const k of ['parentMax','childMax','minDiagonal','maxOff','maxL1','maxProtectedDrift','maxAllDrift'])a[k]=round(a[k]);
  check(a.oldSingle===1158&&a.targetWords===315&&a.ambiguousOrEmpty===34,'denominators');
  return a;
}
function outOfDomain(env){
  // A rejected input and a one-sign-disturbed valid query can have the same observed bytes.
  const modesUsed=['table','nearest','hcsn','scaled','sharp','u8sharp'];
  const {K,out,keys}=env,rows=[...new Set(env.delta.map(d=>d[0]-1))].slice(0,4);
  const unknown=Array.from({length:32},(_,i)=>code(N+31*i));
  const result={};
  for(const name of modesUsed){
    const m=build(name,keys);
    const a={flips:0,flipsRecovered:0,flipWordsEmitted:0,alien:0,alienWordsEmitted:0,alienRowsNonzero:0,maxAlienRaw:0};
    const emit=(x,expected)=>{
      check(inverse(x,keys)===-1,'invalid preflight');
      const y=m.read(x,out),v=new Int8Array(W);
      for(let j=0;j<W;j++){
        const z=Math.round(y[j]);v[j]=Math.abs(y[j]-z)<.25?z:2;
      }
      let n=0;
      for(let r=0;r<7;r++){
        const t=K.decode(v,1,r);if(t>0&&t!==K.AMB)n++;
      }
      if(expected<0){
        a.alien++;a.alienWordsEmitted+=n;if(n)a.alienRowsNonzero++;
        for(const v of y)a.maxAlienRaw=Math.max(a.maxAlienRaw,Math.abs(v));
      }else{
        a.flips++;a.flipWordsEmitted+=n;
        if(v.every((val,j)=>val===out[expected*W+j]))a.flipsRecovered++;
      }
    };
    for(const i of rows)for(let j=0;j<D;j++){const x=code(i);x[j]*=-1;emit(x,i)}
    for(const x of unknown)emit(x,-1);
    a.maxAlienRaw=round(a.maxAlienRaw);
    result[name]=a;
  }
  return {rows,result};
}

if(typeof module!=='undefined')module.exports={N,W,D,modes,build,code,inverse,context,scenario,outOfDomain};
