'use strict';
const ok=require('node:assert/strict').ok;
const crypto=require('node:crypto');
const freeze='acd4d624ffcc0adef5cbff9cfee5faab7af5d228';
const reference=require('./pf_saturation_check.json');
const run=require('./pf_saturation_result.json');
const reps=['hcsn','ewma'],nr=8192;
const scenarios=[
  [64,.65,0,[]],[64,.8,.125,[]],[64,.8,0,[48]],[128,.6,0,[]],
  [64,.8,.25,[]],[96,.8,0,[32,80]]];
function verify(r){
  ok(r.namespace===freeze&&r.report.N===nr&&r.report.namespace===freeze);
  ok(r.report.results.length===6&&r.report.primary===r.report.pass.hcsn_saturation);
  for(let i=0;i<6;i++){
    const s=r.report.results[i],threshold=i===0||i===3?5:-2;
    ok(s.N===nr&&s.name===reference.scenes[i][0]);
    const keys=Object.keys(s.scores);
    ok(keys.length===24);
    for(const name of keys){
      const v=s.scores[name],z=s.scores[name.startsWith('ewma_')?'ewma_fast':'hcsn_fast'];
      ok(v.repair+v.loss===v.flips&&v.repair-v.loss===v.correct-z.correct);
      ok(v.hist.length===5&&v.hist.every(Number.isInteger)&&v.hist.every(x=>x>=0));
      ok(v.hist.reduce((a,b)=>a+b)===nr);
      ok(v.hist.reduce((a,n,j)=>a+n*(j-2),0)===v.correct-z.correct);
      ok(v.accuracy===v.correct/(2*nr)&&v.diff===(v.correct-z.correct)/(2*nr));
      if(100*(v.correct-z.correct)<threshold*2*nr)ok(!r.report.pass[name]);
    }
  }
  for(const name of Object.keys(r.report.pass)){
    const actual=r.report.results.every(({scores},i)=>{
      const k=i===0||i===3?5:-2;
      return 100*(scores[name].repair-scores[name].loss)>=2*nr*k;
    });
    ok(r.report.pass[name]===actual);
  }
  for(const rep of reps)for(const arm of ['saturation','linear','sum','cubic']){
    const w=r.bank[rep][arm].w;
    ok(JSON.stringify(w)===JSON.stringify(reference.bank[rep][arm].w));
    ok(w.length===2&&w.every(row=>row.length===24&&row.every(x=>Math.fround(x)===x)));
    ok(w[0].every((x,j)=>x===-w[1][j]));
  }
}
// All e-values share denominator 8 * 25600^N for the eight fractions 1/2 .. 1/256.
function exactTest(hist,t){
  let top=0n;
  for(let k=1;k<=8;k++){
    let prod=1n;
    for(let j=0;j<5;j++){
      const v=BigInt(25600+(50*(j-2)-t)*2**(8-k));
      prod*=v**BigInt(hist[j]);
    }
    top+=prod;
  }
  const base=8n*25600n**BigInt(nr);
  return {floorMillionths:String(top*1000000n/base),atLeast120:top>=120n*base};
}
function signs(i,j){
  const tag=['pf-saturation-v1',freeze,i,j].join('/');
  const data=crypto.createHash('sha256').update(tag,'utf8').digest();
  const state=[0,4,8,12].map(k=>data[k]+data[k+1]*256+data[k+2]*65536+data[k+3]*16777216);
  const [n,p,h,flip]=scenarios[i],raw=[];
  const rot=(x,n)=>((x>>>0)*2**n+(x>>>(32-n)))>>>0;
  for(let t=0;t<2*n;t++){
    const [a,b,c,d]=state;
    raw.push(((rot(b*5,7)*9)>>>0)/2**32);
    state[0]=a^b^d;
    state[1]=a^b^c;
    state[2]=a^c^(b<<9);
    state[3]=rot(b^d,11);
  }
  let y=1;const x=[];
  for(let k=0;k<n;k++){
    if(flip.includes(k)||k>0&&raw[k]<h)y*=-1;
    x.push(y*(raw[n+k]<p?1:-1));
  }
  return {x,y};
}
function clock(time){
  const t=.02+.98/(1+Math.exp(-time)),D=Math.exp(-.75*t);
  const map=s=>{
    const q=.825-s/Math.sqrt(8.000016),e=Math.exp(-q),h=(.625+q/2)*e**2;
    const C=(1-e)**2*(469*(2+e)/2474+2944*(3+2*e+e*e)/11133)+640*(q*e**4+e-1)/3711;
    const a=.5+h,u=.5/a,v=(3*C+9*(1+3*q)*Math.exp(-3*q)+4*u*h)/16;
    const g=.1875*h*D*(-Math.expm1(-t*(a-.75)))/(a-.75);
    return {u,v,g,A:Math.exp(-a*t)};
  };
  const lo=map(-1),hi=map(1),query=map(0);
  return xs=>{
    const channel=polarity=>{
      let a=.5,b=.5;
      for(const x of xs){
        const c=x===polarity?hi:lo;
        b=c.v+D*(b-c.v)+c.g*(a-c.u);a=c.u+c.A*(a-c.u);
      }
      return D*b+query.g*a;
    };
    const delta=channel(1)-channel(-1);
    let e=0;
    for(let k=xs.length-1;k>=0;k--)e+=(1-D)*xs[k]*D**(xs.length-k);
    return [delta,e];
  };
}
function crossCheck(){
  verify(run);
  const fast=clock(-.040821995586156845),slow=clock(-3.4552645683288574);
  const reports=[];
  let checked=0;
  for(let i=0;i<6;i++){
    const record=run.report.results[i],main=record.scores.hcsn_saturation;
    const evidence=exactTest(main.hist,i===0||i===3?5:-2);
    ok(evidence.atLeast120===main.rejectAt120);
    const a=reps.map(()=>({correct:0,repair:0,loss:0,minimum:Infinity,maxError:0,drift:0,small:0}));
    let plus=0,minus=0;
    for(let j=0;j<nr;j++){
      const {x,y}=signs(i,j),f=fast(x),s=slow(x);
      const success=reps.map((rep,k)=>{
        const r=a[k],raw=reference.bank[rep],w=raw.saturation.w[1];
        const q=2*(w[0]*f[k]+s[k]*s[k]*(w[11]*f[k]+w[20]*s[k]));
        const [F,S]=raw.scale,A=f[k]/F,B=s[k]/S;
        const ideal=(A+32*B*B*(A+B))/512;
        const old=y*f[k]>0,now=y*q>0;
        // Reflection is exact for the two reduced recurrences. Exclude ties.
        ok(q!==0&&f[k]!==0&&Math.sign(ideal)===Math.sign(q));
        r.minimum=Math.min(r.minimum,Math.abs(q));r.drift=Math.max(r.drift,Math.abs(q-ideal));
        r.small+=2*Number(Math.abs(q)<=1e-6);
        r.correct+=2*Number(now);r.repair+=2*Number(!old&&now);r.loss+=2*Number(old&&!now);
        checked++;return now;
      });
      plus+=Number(success[0]&&!success[1]);minus+=Number(!success[0]&&success[1]);
    }
    ok(plus===record.comparison.plus&&minus===record.comparison.minus);
    ok(plus+minus+record.comparison.equal===nr);
    for(const [k,rep] of reps.entries()){
      const v=record.scores[rep+'_saturation'],r=a[k],m=record.margin[k];
      ok(r.correct===v.correct&&r.repair===v.repair&&r.loss===v.loss);
      ok(r.small===m.small&&m.changed===0);
      r.maxError=Math.max(Math.abs(r.minimum-m.min),Math.abs(r.drift-m.drift));
      ok(r.maxError<1e-12);
    }
    reports.push({scene:record.name,evidence,plus,minus,replayed:a});
  }
  let refused=0;
  for(const mutate of [r=>r.namespace='wrong',r=>r.bank.hcsn.saturation.w[1][0]=0,
       r=>r.report.results[2].scores.hcsn_saturation.repair++,r=>r.report.pass.hcsn_saturation=false]){
    const copy=JSON.parse(JSON.stringify(run));
    mutate(copy);
    try{verify(copy)}catch{refused++}
  }
  ok(refused===4);
  return {checked,refused,reports};
}
console.log(JSON.stringify(crossCheck(),null,2));
