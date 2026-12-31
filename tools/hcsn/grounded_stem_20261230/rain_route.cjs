'use strict';
const ok=require('node:assert/strict').ok,fs=require('node:fs');
const sha1=s=>require('node:crypto').createHash('sha1').update(s,'ascii').digest('hex');
// Fixed NOAA-derived instructional file. No timestamps or locations enter the predictor.
const BLOB='0e7e853f4c5b67615da261d5d343824a43510f50';
function parse(s){
  ok(s.length===121417&&/^[\x00-\x7f]*$/.test(s));
  ok(sha1('blob '+s.length+'\0'+s)===BLOB,'Git blob mismatch');
  const fields=line=>{
    const a=[];let word='',q=false;
    for(let k=0;k<line.length;k++){
      const c=line[k];
      if(c==='"'){
        if(q&&line[k+1]==='"'){word+='"';k++}else q=!q;
      }else if(c===','&&!q){a.push(word);word=''}else word+=c;
    }
    ok(!q);a.push(word);return a;
  };
  const lines=s.trimEnd().split(/\r?\n/),head=fields(lines.shift());
  const idx=['location','date','precipitation'].map(n=>head.indexOf(n));
  ok(idx.every(i=>i>=0));
  const groups=[[],[]];
  for(const line of lines){
    const f=fields(line);ok(f.length===head.length);
    const [loc,date,p]=idx.map(i=>f[i].trim());
    const g=loc==='Seattle'&&date<'2014-01-01'?0:loc==='New York'&&date>='2014-01-01'?1:-1;
    if(g===-1)continue;
    ok(/^\d{4}-\d\d-\d\d$/.test(date));
    const day=Date.parse(date+'T00:00:00Z')/86400000;
    ok(Number.isInteger(day)&&new Date(day*86400000).toISOString().slice(0,10)===date);
    if(['','NA','NaN','null'].includes(p))continue;
    ok(Number.isFinite(+p)&&+p>=0);
    groups[g].push([day,Number(+p>0)]);
  }
  return groups.map(a=>{
    a.sort((x,y)=>x[0]-y[0]);ok(a.length>=250&&a.length<=2000);
    const seg=[];let last=-Infinity;
    for(const [day,b] of a){ok(day>last);if(day!==last+1)seg.push([]);seg.at(-1).push(b);last=day}
    ok(a.length-seg.length>=200);return seg;
  });
}
// Four channels, slow published cell. Fast and slow NPZ are not re-fit.
const dt=.02+.98/(1+Math.exp(3.4552645683288574));
const C=[-1,0,1].map(x=>{
  const y=.825-x/(4*Math.sqrt((x*x+1)/4+.000001));
  const z=Math.exp(-y),g0=-Math.expm1(-y);
  const c=g0*g0*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))+640/3711*(y*z**4-g0);
  const p=(1+3*y)*Math.exp(-3*y),h=(.625+.5*y)*z*z;
  const lam=.5+h,eq=.5/lam,B=Math.exp(-.75*dt),A=Math.exp(-lam*dt);
  const g=.1875*h*(B-A)/(lam-.75);
  return {B,A,g,r:(1-B)*(3*c+9*p+4*eq*h)/16-g*eq,s:(1-A)*eq};
});
function initial(){
  return {m:Array.from({length:4},()=>[.5,.5,.5,.5]),ema:0,smoothed:0,last:0};
}
function observe(state,x){
  const m=state.m,d=Math.exp(-1),d13=Math.exp(-1.3);
  const input=x?1:-1;
  for(let j=0;j<4;j++){
    const c=C[j===0?1+input:j===1?1-input:1],v=m[j];
    v[1]=c.B*v[1]+c.g*v[0]+c.r;
    v[0]=c.A*v[0]+c.s;
    v[2]=d*v[2]+(1-d)*v[1];
    v[3]=d13*v[3]+(1-d13)*v[1];
  }
  state.ema=C[1].B*state.ema+(1-C[1].B)*input;
  state.smoothed=d*state.smoothed+(1-d)*state.ema;
  const out={theta:m[0][2]-m[1][2],theta13:m[0][3]-m[1][3],
    boundary:m[0][1]-m[1][1],ewma:state.ema,ema2:state.smoothed,lag:state.last};
  state.last=x;
  return out;
}
const empty=()=>Array.from({length:4},()=>[0,0]);
const pooled=(a,i)=>[0,1].map(y=>a[i&2][y]+a[(i&2)+1][y]);
const kt=([z,o])=>(o+.5)/(z+o+1);
const scale=q=>.01+.98*q;
const logit=q=>Math.log(q/(1-q))/8;
const inverse=w=>1/(1+Math.exp(-8*w));
const loss=(p,y)=>y?-Math.log(p):-Math.log1p(-p);
const field=(counts)=>counts.map(row=>Math.fround(logit(kt(row))));
const columns=[8,9,1,6];
// This writes the six tied 11-coordinate rows. All other parent rows are zero.
function materialize(w){
  const v=[0,w[2],1,-1,0,0,w[3],-w[3],w[0],w[1],-w[2]];
  ok(v.every(t=>Number.isFinite(t)&&Math.fround(t)===t));
  const f=new Float32Array(28*11);
  for(const i of [8,12,20])v.forEach((x,j)=>{f[(i+1)*11+j]=x;f[i*11+j]=-x});
  return f;
}
function read(f,i){
  const j=columns[i],v=f[9*11+j];
  for(const k of [8,12,20])ok(f[k*11+j]===-v&&f[(k+1)*11+j]===v);
  return v;
}
function deposit(old,w,audit){
  const f=materialize(w);let z=0;
  for(let j=0;j<f.length;j++)z+=(f[j]-old[j])**2;
  const norm=Math.sqrt(z);
  ok(norm<=12,'stored change exceeds budget');
  audit.maxNorm=Math.max(audit.maxNorm,norm);
  return f;
}
function source(segments,mode){
  const a=empty();
  for(const seg of segments){
    const r=initial();let pending=-1;
    for(const x of seg){
      if(pending>=0)a[pending][x]++;
      const h=observe(r,x);
      pending=x*2+Number(h[mode]>0);
    }
  }
  return a;
}
function evaluator(){
  const rows={};
  function add(k,p,x){
    ok(p>=.01&&p<=.99);
    const a=rows[k]??={n:0,nll:0,brier:0,correct:0};
    a.n++;a.nll+=loss(p,x);a.brier+=(p-x)**2;a.correct+=Number((p>.5+1e-12)===Boolean(x));
  }
  function finish(){
    return Object.fromEntries(Object.entries(rows).map(([k,a])=>[k,{
      n:a.n,nll:a.nll/a.n,brier:a.brier/a.n,correct:a.correct}]));
  }
  return {rows,add,finish};
}
const expertNames=['pooled','cold','frozen','warm'];
function combine(values,logw){
  const m=Math.max(...logw),p=logw.map(v=>Math.exp(v-m)),z=p.reduce((a,b)=>a+b,0);
  return p.reduce((s,b,i)=>s+values[i]*b,0)/z;
}
function run([train,target],src,dst=src,erase=false){
  const hist=source(train,src),local=empty(),logw=[0,0,0,0],e=evaluator();
  const audit={maxNorm:0,maxPrefixRegret:-Infinity,minAbsContext:Infinity,n:0,addresses:[0,0,0,0]};
  const start=materialize([0,0,0,0]);
  const frozen=deposit(start,erase?[0,0,0,0]:field(hist),audit);
  let active=frozen;
  function options(j){
    return [kt(pooled(local,j)),kt(local[j]),inverse(read(frozen,j)),
      kt(local[j].map((v,i)=>v+hist[j][i]))];
  }
  function forecast(i){
    const opts=[0,1,2,3].map(options),raw=opts.map(v=>logit(combine(v,logw)));
    const ideal=raw.map((x,j)=>x-read(active,j));
    const requested=Math.sqrt(6*(ideal[0]**2+ideal[1]**2+2*ideal[2]**2+2*ideal[3]**2));
    ok(requested<=12);
    active=deposit(active,raw.map(Math.fround),audit);
    const cold=combine(opts[i].slice(0,2),logw.slice(0,2));
    return {i,p:scale(inverse(read(active,i))),members:opts[i].map(scale),cold:scale(cold)};
  }
  function settle(q,y){
    e.add('mixture',q.p,y);
    e.add('cold_mix',q.cold,y);
    for(const [i,p] of q.members.entries()){
      e.add(expertNames[i],p,y);
      logw[i]-=loss(p,y);
    }
    local[q.i][y]++;audit.n++;audit.addresses[q.i]++;
    const regret=e.rows.mixture.nll+Math.max(...logw);
    audit.maxPrefixRegret=Math.max(regret,audit.maxPrefixRegret);
    ok(regret<=Math.log(4)+audit.n*1e-6,'prefix bound');
  }
  for(const seg of target){
    const r=initial();let q=null;
    for(let t=0;t<seg.length;t++){
      const x=seg[t];
      if(q)settle(q,x);
      const h=observe(r,x);
      if(t+1<seg.length){
        if(dst!=='lag')audit.minAbsContext=Math.min(audit.minAbsContext,Math.abs(h[dst]));
        q=forecast(2*x+Number(h[dst]>0));
      }
    }
  }
  if(dst==='lag')audit.minAbsContext=null;
  return {audit,scores:e.finish(),frozen:[0,1,2,3].map(i=>read(frozen,i)),final:[0,1,2,3].map(i=>read(active,i))};
}
// Larger, non-neural comparator. No field rounding, five orders times cold/warm.
function markov([src,dst]){
  const bank=c=>Array.from({length:c},()=>[0,0]),srcN=bank(31),dstN=bank(31);
  const add=(a,ids,x)=>{for(const j of ids)a[j][x]++};
  const address=b=>Array.from({length:5},(_,k)=>(1<<k)-1+(b&((1<<k)-1)));
  for(const seg of src){
    let last=0,ids=null;
    for(const x of seg){if(ids)add(srcN,ids,x);last=((last<<1)|x)&15;ids=address(last)}
  }
  const logw=Array(10).fill(0),e=evaluator();
  for(const seg of dst){
    let last=0,q=null;
    for(const x of seg){
      if(q){
        e.add('order_mix',q.p,x);
        q.members.forEach((p,i)=>{logw[i]-=loss(p,x)});
        add(dstN,q.ids,x);
      }
      last=((last<<1)|x)&15;
      const ids=address(last);
      const members=ids.flatMap(j=>[kt(dstN[j]),kt(dstN[j].map((c,i)=>c+srcN[j][i]))]).map(scale);
      q={ids,members,p:combine(members,logw)};
    }
  }
  return e.finish().order_mix;
}
function evaluate(groups){
  const results={};
  for(const k of ['theta','boundary','ewma','ema2','lag','theta13'])results[k]=run(groups,k);
  results.shift=run(groups,'theta','theta13');
  results.erase=run(groups,'theta','theta',true);
  const a=results.theta.scores,b=results.lag.scores.mixture;
  const better=t=>a.mixture.nll<t.nll&&a.mixture.brier<=t.brier;
  return {blob:BLOB,order_mix:markov(groups),segments:groups.map(g=>g.length),days:groups.map(g=>g.flat().length),
    primary:better(a.cold_mix)&&better(b),beats_cold:better(a.cold_mix),beats_lag:better(b),
    beats_filtered_ewma:better(results.ema2.scores.mixture),results};
}
function selfTest(){
  const r=initial();observe(r,1);observe(r,0);
  ok(Math.abs(r.m[0][1]-.48549181847020767)<1e-13&&Math.abs(r.m[1][2]-.48841095181154587)<1e-13);
  const all=Array.from({length:256},(_,i)=>Array.from({length:8},(_,k)=>(i>>k)&1));
  const z=evaluate([all.slice(0,128),all.slice(128)]);
  ok(z.results.theta.audit.n===896);
  const probe=materialize([1.25,-1.5,.25,.5]);
  ok([0,1,2,3].map(i=>read(probe,i)).join()==='1.25,-1.5,0.25,0.5');
  return {synthetic_words:all.length,target_transitions:z.results.theta.audit.n,arms:Object.keys(z.results).length};
}

const arg=process.argv[2];
ok(process.argv.length===3&&arg,'usage: node rain_route.cjs --self-test | WEATHER_CSV');
console.log(JSON.stringify(arg==='--self-test'?selfTest():evaluate(parse(fs.readFileSync(arg,'latin1'))),null,2));
