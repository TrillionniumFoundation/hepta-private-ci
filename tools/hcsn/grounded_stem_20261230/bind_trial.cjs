"use strict";
// New timing panel. No input contains a label. Each file contains one contract length.
const fs=require("node:fs"),c=require("node:crypto"),a=require("node:assert/strict");
const stream=require("./bind_stream.cjs"),sha=v=>c.createHash("sha256").update(v).digest("hex");
const ks=[2048,4096,8192];
const sizes=ks.map(k=>2*k);
function generate(seed,L){
  a.match(seed,/^[a-f0-9]{40}$/);a.ok(sizes.includes(L));
  let t=0;
  const draw=n=>c.createHash("sha256").update("theta-pair-time-v2/"+seed+"/"+L+"/"+t++).digest().readUInt32LE(0)%n;
  const sign=()=>draw(2)?1:-1,amp=()=>.5+draw(32769)/65536;
  const pulse=(j,x)=>j?[0,x]:[x,0],wait=n=>Array(n).fill([0,0]);
  const out=[];
  for(let i=0;i<24;i++){
    const u=i%2,v=1-u;
    const m=[512,0,511,draw(513)][i%4];
    const lag=[L,L-1,L/2,1,255,64,1+draw(L),L-draw(8)][i%8];
    const h=wait(draw(12));
    for(let j=0,n=2+draw(24);j<n;j++)h.push(pulse(u,sign()*amp()),...wait(draw(6)));
    const x=amp(),y=amp();
    function submit(group,events){out.push({group,events})}
    for(const r of [-x,x])for(const s of [-y,y])submit('pair',[...h,pulse(u,r),...wait(m),pulse(v,s),...wait(lag-1)]);
    if(i%2===0)submit('missing',[...h,...wait(draw(L))]);
    else if(i%4===1)submit('timeout',[...h,pulse(u,x),pulse(v,y),...wait(L)]);
    else submit('gap',[...h,pulse(u,x),...wait(513),pulse(v,y)]);
  }
  return out;
}
const times=require("./bind_slow.json");
const spec=ks.map((k,i)=>{
  const text=fs.readFileSync(__dirname+"/bind_"+k+".json");
  a.equal(sha(text),times.entries[i].payload);
  const s=JSON.parse(text);
  a.equal(s.rates[0],1/k);a.equal(s.memory_weights[0],1);
  return s;
});
const dot=(w,x)=>w.reduce((s,y,j)=>s+y*x[j],0);
function coefficients(u,v){
  const W=spec[0].core;
  const a=[u,v,+(u!==0||v!==0),...Array(29).fill(0)];
  const affine=(k,x)=>W[k+".weight"].map((w,i)=>dot(w,x)+W[k+".bias"][i]);
  const h=affine("input_projection",a),norm=Math.sqrt(dot(h,h)/4+1e-6);
  const x=h.map(t=>t/norm),d=affine("blocks.0.drive",x),t=affine("blocks.0.time",x);
  return d.map((drive,i)=>{
    const dt=.02+.98/(1+Math.exp(-t[i]));
    const r=.825-drive,y=Math.max(0,r),z=Math.exp(-y),gap=-Math.expm1(-y);
    const call=Math.min(1,Math.max(0,gap**2*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))+640/3711*(y*Math.exp(-4*y)-gap)));
    const put=(1+3*y)*Math.exp(-3*y);
    const hit=r<0?1-.375*Math.exp(2*r):(.625+.5*y)*z*z;
    const l=.5+hit,e=.5/l,j=Math.abs(l-.75)*dt;
    const A=Math.exp(-l*dt),B=Math.exp(-.75*dt);
    const g=3/16*hit*dt*Math.exp(-Math.min(l,.75)*dt)*(j?-Math.expm1(-j)/j:1);
    const D=-Math.expm1(-l*dt)*e;
    const C=-Math.expm1(-.75*dt)*(3*call+9*put+4*e*hit)/16-g*e;
    return {A,B,C,D,g};
  });
}
const zero=coefficients(0,0);
function cell(){
  const a=new Float64Array(4).fill(.5),b=a.slice();
  const states=spec.map(s=>({x:a.slice(),c:Math.exp(-s.rates[0]),p:-Math.expm1(-s.rates[0])}));
  function push(u,v){
    const factors=u||v?coefficients(u,v):zero;
    for(let j=0;j<4;j++){
      const {A,B,C,D,g}=factors[j];
      b[j]=B*b[j]+g*a[j]+C;a[j]=A*a[j]+D;
      for(let h=0;h<states.length;h++){
        const {x,c,p}=states[h];x[j]=c*x[j]+p*b[j];
      }
    }
  }
  function finish(){
    push(0,0);
    const w=spec[0].core["blocks.0.out.weight"][3];
    const z=dot(w,b.map(x=>3*(x-.375)));
    function score(value,t){return [value,Math.abs(value)<=t?0:Math.sign(value)]}
    const out={PRED:score(z,2**-24)};
    for(let j=0;j<3;j++){
      const f=[0,0,0,z,...states[j].x.map(y=>2*(y-.5)),0,0,1];
      const r=spec[j].readout;
      out["m"+ks[j]]=score(dot(r[5],f),dot(r[6],f));
    }
    return out;
  }
  return {push,finish};
}
function compare(rows,L){
  const group={};
  let frames=0;
  for(const {events} of rows){
    const h=cell(),guard=stream.guard(L);
    const attention=["relative","wide","masked"].map(x=>[x,stream.stream(x)]);
    for(const [u,v] of events){
      h.push(u,v);guard.push(u,v);
      for(const [,j] of attention)j.push(u,v);
    }
    frames+=events.length+1;
    const s=h.finish();
    for(const [name,j] of attention){const r=j.finish();s[name]=[r.score,r.output]}
    // Independent offline labeling never enters a state update.
    const pulses=events.map(([u,v],i)=>[u?1:2,Math.sign(u||v),i]).filter(p=>p[1]);
    const [p,q]=pulses.slice(-2);
    const two=q[0]!==p[0];
    const invalid=two&&(events.length-q[2]>L||q[2]-p[2]>513);
    a.equal(!guard.accepted(),invalid);
    const label=two&&!invalid?p[1]*q[1]:0;
    const kind=invalid?"invalid":two?"pair":"missing";
    const now=group[kind]??={n:0,models:{}};
    now.n++;
    for(const [key,[z,y]] of Object.entries(s)){
      const m=now.models[key]??={correct:0,refused:0,wrong:0,guarded:0,min:null};
      m.correct+=+(label===y);m.refused+=+(y===0);m.wrong+=+(y!==label&&y!==0);
      m.guarded+=+(label===(invalid?0:y));
      if(label)m.min=Math.min(m.min??Infinity,z*label);
    }
  }
  return {rows:rows.length,frames,group};
}
function panel(seed,L){return generate(seed,L).map(row=>JSON.stringify(row)+"\n").join("")}
module.exports={generate,compare,panel,cell};
if(require.main===module){
  const [cmd,id,k]=process.argv.slice(2);
  if(cmd==="emit")process.stdout.write(panel(id,Number(k)));
  else if(cmd==="test"){
    const rows=JSON.parse(fs.readFileSync(__dirname+"/bind_interval_numpy.json")).map(row=>row.gap);
    const items=[];
    for(const m of rows){
      const x=cell();
      for(const [u,v] of [[-1,0],[0,0],[-1,0],[.5,0],...Array(m).fill([0,0]),[0,-.5]])x.push(u,v);
      for(let j=1;j<=16384;j++){
        const result=x.finish();
        if([1,64,255,4096,8192,16384].includes(j))items.push([m,j,result.PRED[1]]);
        for(const k of ks)if(j<=2*k)a.equal(result["m"+k][1],-1);
      }
    }
    console.log(JSON.stringify(items));
  }else if(cmd==="evaluate"){
    const results=sizes.map(L=>{
      const raw=panel(id,L);
      return {L,input:sha(raw),...compare(raw.trim().split("\n").map(x=>JSON.parse(x)),L)};
    });
    console.log(JSON.stringify({seed:id,results}));
  }else throw Error("emit seed L | test | evaluate seed");
}
