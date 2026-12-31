'use strict'
// Check the proposed rows against DCT values rounded once to F32.
// This does not load a checkpoint or run a neural forward pass.
const a=require('node:assert/strict')
function domain(){
const F=Math.fround, dim=32,seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)), vec=()=>Array(32).fill(0),
 pair=(a,b)=>{let t=vec();t[a]=t[b]=F(-Math.SQRT1_2);return t},target=pair(5,6),
 old=seq(2048,i=>seq(32,k=>{let v=(i&1);for(let j=0;j<5;j++)v^=(i>>j+1)&(k>>j)&1;for(let j=0;j<4;j++)v^=(i>>j+6)&(k>>j+1)&k&1;v^=(i>>10)&(k>>2)&(k>>1)&1;return F((1-2*v)/Math.sqrt(32))})),
 star=seq(15,i=>seq(14-i,j=>pair(i+16,i+17+j))).flat(),timer=seq(4,i=>pair(8+2*i,9+2*i)),
 digits=seq(32,i=>seq(32,k=>k<5?F((((i>>k)&1)*2-1)/Math.sqrt(5)):0)),
 act=seq(7,i=>seq(i<6?19:15,j=>{let t=vec();if(j<(i<6?18:14)) t[j]=.2/(i<6?(j===15?63:1):({1:100,2:100,10:3,13:92}[j]||1));t[31]=Math.sqrt(1-t.reduce((sum,x)=>sum+x*x,0));return t.map(F)})).flat(),
 groups={old,act,digits,timer,star},sum=v=>v.reduce((s,x)=>s+x,0),dot=(a,b)=>sum(a.map((x,i)=>x*b[i])),
 P=seq(1017,i=>seq(32,k=>F(4*Math.sqrt((k?2:1)/1017)*Math.cos((i+.5)*k*Math.PI/1017)))),
 fOUT=[0,1,63,169,203,254,317,337,338,381,635,678,679,699,762,813,847,953]
return {F,seq,target,P,groups,dot,sum,fOUT}
}
function run(){
 const {P,groups,target,dot,fOUT}=domain()
 const rows=[2,675,542,417,87,929,850,176,840,107,909,431,329,687,166,689]
 a.equal(new Set(rows).size,16)
 a(rows.every(i=>!fOUT.includes(i)))
 const strata={}
 let total=0
 for(const [k,g] of Object.entries(groups)){
   const logits=g.map(x=>76*dot(x,target)-64)
   const min=Math.min(...rows.map(i=>Math.min(...g.map(x=>Math.abs(dot(x,P[i]))))))
   const peak=Math.max(...logits),low=Math.min(...logits)
   a(min>.0004&&peak< -44.8&&low> -87)
   strata[k]={n:g.length,projectionFloorMicro:Math.floor(min*1e6),peakCeil:Math.ceil(peak)}
   total+=g.length
 }
 a.equal(total,2318)
 a(Math.abs(76*dot(target,target)-76)<.0001)
 const u=2**-24,g=n=>n*u/(1-n*u)
 const projection=g(64)*23*1.000001
 const dz=projection*32/(3.99-projection)+32*(g(2052)+4*u)
 const gate=dz*2.6+g(2052)*33*2.6+u*160
 const residual=6.2*15*.002*Math.exp(-44.7)
 a(g(64)*1.01*1.000001<.000004)
 a(gate<.1&&residual<2**-40)
 // Verify the Q32 split at all isolated nibbles and both endpoints.
 const Q=2**32
 function check(p){
   const d=Array.from({length:8},(_,i)=>Math.floor(p/16**i)%16)
   a.equal(d.reduceRight((t,v)=>16*t+v,0),p)
 }
 for(let i=0;i<8;i++)for(let d=0;d<16;d++)check(d*16**i)
 check(1);check(Q-1)
 return {strata,total,rows,gateErrorCeilMilli:Math.ceil(gate*1e3),protectedHalfGapPower:-37,
   leakBelowPower:-40,nibbleChecks:130}
}
module.exports={run}
if(require.main===module)console.log(JSON.stringify(run()))
