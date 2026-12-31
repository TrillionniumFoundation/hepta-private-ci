'use strict'
// Entirely artificial scenarios. No ReDial material or prior forecast files.
const assert=require('node:assert/strict')
const {create,selftest}=require('./redial_guard.cjs')
const Q=2**32
const table=(x,y)=>Array.from({length:64},()=>[Math.floor(Q*x),Math.floor(Q*y)])
const programs=['linked','separate','raw','frozen']
function play(A,dialogs){
  const summaries={}
  for(const name of programs){
    const s=create(A,name)
    const events=[]
    for(const dialogue of dialogs){
      s.begin()
      for(const [t,i] of dialogue.steps){
        const p=s.observe(t,i)
        events.push([p,A[i],t,dialogue.final])
      }
      s.end(dialogue.final)
    }
    const summary=s.summary()
    // External check of all realized prefixes using only returned Q32 pairs.
    for(const h of [0,1]){
      let L=0,B=0,M=0
      const x=Array(10).fill(0),y=Array(10).fill(0)
      for(const [P,A,t,R] of events){
        const a=A[h]/Q,p=P[h]/Q,z=Number(R-t>=(h?3:1))
        L+=Math.log(z?a/p:(1-a)/(1-p))
        B+=(p-z)**2-(a-z)**2
        M+=Number((p>=.5)!==Boolean(z))-Number((a>=.5)!==Boolean(z))
        x[Math.floor(10*p)]+=p-z;y[Math.floor(10*a)]+=a-z
        const e=x.reduce((s,v,b)=>s+Math.abs(v)-Math.abs(y[b]),0)
        const actual=[L,B,e,M]
        assert(actual.every((v,j)=>v<=summary.peak[h][j]+1e-8))
        if(name!=='raw')assert(actual.every((v,j)=>v<=[1,1,2,2][j]+1e-8))
      }
    }
    if(name!=='raw')assert(summary.within)
    summaries[name]=summary
  }
  return summaries
}
function run(){
  const burst=[{steps:[[1,0],[2,62],[3,63]],final:4},{steps:[[1,1]],final:1},
    {steps:Array.from({length:80},(_,i)=>[1,i%2]),final:1}]
  const opposing=play(table(.55,.45),burst)
  assert.equal(opposing.linked.moved,80);assert.equal(opposing.separate.moved,17)
  assert(opposing.linked.delta[1][0]>opposing.separate.delta[1][0])
  const repeated=play(table(.75,.5),Array.from({length:20},()=>({
    steps:Array.from({length:6},(_,i)=>[i+1,i+1]),final:6
  })))
  assert(!repeated.raw.within)
  // Two nonstationary halves, with alternating respondent bursts.
  let seed=12030
  const draw=n=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return (seed>>>8)%n}
  const tasks=[]
  for(let j=0;j<160;j++){
    const final=2+draw(j<80?9:4)
    const steps=[]
    for(let i=1;i<=final;i++){
      const count=1+draw(3)
      for(let l=0;l<count;l++)steps.push([i,2*Math.min(i,8)+draw(2)])
    }
    tasks.push({steps,final})
  }
  const shift=play(table(.875,.625),tasks)
  return {checks:selftest(),opposing,repeated,shift}
}
module.exports={run}
if(require.main===module)console.log(JSON.stringify(run()))
