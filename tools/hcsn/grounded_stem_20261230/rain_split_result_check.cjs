'use strict';
// Independent check of the two theta-innovation arms from the fixed raw file.
// No import of the first scorer. No saving events or per-position forecasts.
const assert=require('node:assert/strict').ok;
const fs=require('node:fs');
const saved=require('./rain_split_result.json');
const dev=require('./rain_split_dev.json');

function groups(csv,reverse){
  const git=require('node:crypto').createHash('sha1');
  assert(csv.length===121417&&git.update('blob 121417\0'+csv,'latin1').digest('hex')===saved.blob);
  assert(saved.blob===dev.blob&&saved.blob==='0e7e853f4c5b67615da261d5d343824a43510f50');
  // No escaped fields or missing dates in these two segments of the fixed blob.
  assert(!csv.includes('"'));
  const rows=csv.trimEnd().split(/\r?\n/).slice(1).map(row=>row.split(','));
  return [0,1].map(k=>{
    const city=(k^+reverse)?'New York':'Seattle';
    const sub=rows.filter(([name,date])=>name===city&&+(date>='2014-01-01')===k)
                  .sort((a,b)=>a[1]<b[1]?-1:1);
    assert(sub.length===731-k);
    const start=Date.parse(sub[0][1]);
    return sub.map(([,date,p],i)=>{
      assert(Date.parse(date)===start+86400000*i&&p!==''&&Number.isFinite(+p)&&+p>=0);
      return +(+p>0);
    });
  });
}

function kernel(){
  // Integrate a(t), b(t) in the two non-common channels before differencing.
  const dt=.02+.98/(1+Math.exp(3.4552645683288574)),gamma=.75;
  const mem=[{a:.5,b:.5},{a:.5,b:.5}];
  let theta=0;
  return bit=>{
    for(let k=0;k<2;k++){
      const y=.825+(bit===k?1:-1)/Math.sqrt(8.000016);
      const e=Math.exp(-y),h=(5/8+y/2)*e**2,L=.5+h,u=.5/L;
      const c=(1-e)**2*(469*(2+e)/2474+2944*(3+e*(2+e))/11133)
                +640*(y*e**4+e-1)/3711;
      const base=3*c/16+9*(1+3*y)*Math.exp(-3*y)/16+u*h/4;
      const m=mem[k],a=m.a-u;
      const transient=gamma*h*a/4*Math.exp(-gamma*dt)*(-Math.expm1(-(L-gamma)*dt))/(L-gamma);
      m.b=base+Math.exp(-gamma*dt)*(m.b-base)+transient;
      m.a=u+a*Math.exp(-L*dt);
    }
    theta+=(1-Math.exp(-1))*(mem[0].b-mem[1].b-theta);
    return theta;
  };
}
function assemble(series){
  const advance=kernel(),avg=[null,null],d=[0,0],choices=[];
  const flip=Array.from({length:2},()=>[[0,0],[0,0]]);
  let near=Infinity;
  for(let t=0;t<series.length-1;t++){
    const x=series[t],h=advance(x);
    const raw=+(avg[x]!==null&&h>avg[x]);
    if(avg[x]!==null)near=Math.min(near,Math.abs(h-avg[x]));
    avg[x]=avg[x]===null?h:(31*avg[x]+h)/32;
    const z=Math.abs(d[x]+2*raw-1)>15?1-raw:raw;
    d[x]+=2*z-1;
    assert(Math.abs(d[x])<=15);
    const y=series[t+1];
    if(z!==raw)flip[x][raw][y]++;
    choices.push([x,raw,z,y]);
  }
  return {choices,flip,near};
}
const table=n=>Array.from({length:n},()=>[0,0]);
// A successive KT factor for a known outcome is (2*count[outcome]+1)/(2*total+2).
// The doubled denominators cancel in both comparisons.
function add(row,y){
  const pair=[BigInt(2*row[y]+1),BigInt(row[0]+row[1]+1)];
  row[y]++;
  return pair;
}
function checkKT(src,target,k,ref){
  const cold=table(4),pooled=table(2),warm=table(4);
  for(const e of src.choices)warm[2*e[0]+e[k]][e[3]]++;
  let p=1n,q=1n,r=1n,s=1n,split=0,prior=0;
  for(const e of target.choices){
    const x=e[0],j=2*x+e[k],y=e[3];
    const [a,b]=add(cold[j],y),[c,d]=add(pooled[x],y),[u,v]=add(warm[j],y);
    p*=a*d;q*=b*c;r*=u*b;s*=v*a;
    split+=Math.log(Number(a*d)/Number(b*c));
    prior+=Math.log(Number(u*b)/Number(v*a));
  }
  const z=ref.information;
  assert(ref.audit.addresses.every((n,i)=>n===cold[i][0]+cold[i][1]));
  assert((p<q?-1:p>q?1:0)===z.split.sign&&(r<s?-1:r>s?1:0)===z.warm_vs_cold.sign);
  assert(Math.abs(split-z.split.gain)<1e-8&&Math.abs(prior-z.warm_vs_cold.gain)<1e-8);
  return {rows:cold,split,prior};
}
function mixture(ref){
  const m=ref.scores,n=m.mixture.n;
  const losses=['pooled','cold','frozen','warm'].map(key=>m[key].nll*n);
  const top=Math.min(...losses);
  const [a,b,c,d]=losses.map(L=>Math.exp(top-L));
  const sourcePosterior=(c+d)/(a+b+c+d);
  const cold=top-Math.log((a+b)/2),ideal=top-Math.log((a+b+c+d)/4);
  const actual=n*m.mixture.nll,penalty=ideal-cold;
  assert(Math.abs(Math.LN2+Math.log1p(-sourcePosterior)-penalty)<1e-10);
  assert(Math.abs(cold-n*m.cold_mix.nll)<1e-9&&Math.abs(actual-ideal)<1e-6*n);
  assert(ref.audit.maxNorm<=12&&ref.audit.maxPrefixRegret<=Math.log(4)+n*1e-6);
  return {cold,sourcePosterior,transferPenalty:penalty,residual:actual-ideal,actual};
}
function audit(data,raw,rev){
  const refs=data.results,A=refs['theta/innovation'],B=refs['theta/innovation_cap'];
  const n=B.scores.mixture.n;
  const comparisons=['theta/raw','theta/force','lag/raw','ema2/innovation_cap','cold_mix'];
  const decision=comparisons.map(key=>{
    const b=B.scores.mixture,c=key==='cold_mix'?B.scores.cold_mix:refs[key].scores.mixture;
    const pass=b.nll<c.nll&&b.brier<=c.brier;
    assert(pass===data.versus[key]);return pass;
  });
  assert((decision.every(Boolean)&&B.information.split.sign===1)===data.primary);
  const post=Object.fromEntries(Object.entries(refs).map(([key,ref])=>[key,mixture(ref)]));
  const a=post['theta/innovation'],b=post['theta/innovation_cap'];
  const excess={cold:b.cold-a.cold,transfer:b.transferPenalty-a.transferPenalty,
                residual:b.residual-a.residual,actual:b.actual-a.actual};
  assert(Math.abs(excess.actual-excess.cold-excess.transfer-excess.residual)<1e-10);
  const out={primary:data.primary,n,uncapped:a,capped:b,capExcess:excess};
  if(raw){
    const [src,dst]=groups(raw,rev).map(assemble);
    const moves=t=>t.flip.flat(2).reduce((a,x)=>a+x);
    assert(moves(src)===B.source.moves&&moves(dst)===B.target.moves);
    out.replay={minNoninitialGap:Math.min(src.near,dst.near),targetFlips:dst.flip,
                before:checkKT(src,dst,1,A),after:checkKT(src,dst,2,B)};
  }
  return out;
}
assert(process.argv.length===2||process.argv.length===3);
const csv=process.argv.length===3?fs.readFileSync(process.argv[2],'latin1'):null;
console.log(JSON.stringify({development:audit(dev,csv,false),cross:audit(saved,csv,true)},null,2));
