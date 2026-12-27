import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {deepStrictEqual as equal} from "node:assert/strict"
import {training,originalArms,future} from "./split_frontier.mjs"
import {decide,methods,names} from "./history_decision.mjs"
import {seeds,labels,paths} from "./range_history.mjs"

const N=4096
const make=()=>createHash("sha256")
const read=name=>readFileSync(new URL(name,import.meta.url))
const source=Object.fromEntries(["split_frontier","history_decision","range_history","range_eval"].map(
  n=>[n,make().update(read(n+".mjs")).digest("hex")]))
const sum=v=>v.reduce((x,y)=>x+y,0)
function test(a,b,width){
  let s=0n,q=0n,count=0,losses=0
  for(let i=0;i<N;i++){
    const d=BigInt(a[i]-b[i])
    s+=d;q+=d*d
    count+=Number(d!==0n)
    losses+=Number(d<0n)
  }
  const n=BigInt(N)
  const mean=10000n*s>n*BigInt(width)*131072n
  const precision=s>0n&&(4n*n+45n)*s*s>49n*n*q
  return {s:Number(s),q:String(q),count,losses,mean,precision,pass:mean&&precision}
}

function evaluate(seed,input,history,computed){
  const y=future(make,seed)
  const arms=originalArms({...input,...y},input.raw,names,make,seed)
  equal(arms.decisions,history.lock.original)
  const value=(row,g)=>Int32Array.from(row,(j,i)=>y.c[g][25*i+j])
  function score(path){
    const C=new Int32Array(N),R=Int32Array.from(path[3],(j,i)=>y.r[25*i+j])
    let declines=0,worst=0,debt=0
    for(let g=0;g<4;g++){
      const c=value(path[g],g)
      for(let i=0;i<N;i++){
        const p=g?path[g-1][i]:12,j=path[g][i],o=25*i
        if(p!==j)equal(input.b[g][o+j]>input.b[g][o+p],true)
        const d=c[i]-y.c[g][o+12]
        worst=Math.min(d,worst)
        declines+=Number(d<0)
        debt-=Math.min(0,d)
        C[i]+=c[i]
      }
    }
    return {C,R,summary:{C:sum(C),R:sum(R),declines,worst,debt}}
  }
  const top=score(computed.paths[0])
  function contrast(name,x){
    const C=test(top.C,x.C,128),keep=sum(top.R)-sum(x.R)
    return {name,...x.summary,change:C,keep,pass:C.pass&&keep>=0}
  }
  const old=arms.stats.map((v,i)=>contrast(v.name,{C:arms.score[i],R:arms.R[i],summary:v}))
  const memo=history.acts.map((v,i)=>contrast(methods[i],score(v)))
  const variants=computed.paths.slice(1).map((v,i)=>contrast(labels[i+1],score(v)))
  const swaps=[]
  for(let g=2;g<4;g++)for(let u=0;u<2;u++){
    const p=6*(g-2)+u*3
    const [prior,now,reset]=computed.swaps.slice(p,p+3).map(v=>value(v,g))
    swaps.push({g,u,former:test(now,prior,32),restart:test(now,reset,32)})
  }
  const beatsTwo=memo[0].pass
  const suite=[...old,...memo,...variants].every(x=>x.pass)
  const changes=swaps.every(x=>x.former.pass&&x.restart.pass)&&computed.commit.twice>0
  const strict=suite&&changes&&top.summary.declines===0
  return {seed,assessment:y.assessment,top:top.summary,old,memo,variants,swaps,beatsTwo,suite,changes,strict}
}

const frozen=process.argv[2]==="--lock"
equal(process.argv.length,frozen?3:2)
const panels=seeds.map(seed=>{
  const input=training(make,seed),history=decide(input,seed,make),computed=paths(input,make)
  equal(computed.paths.at(-1),history.acts[0])
  return {seed,input,history,computed}
})
const lock={source,labels,rows:panels.map(({seed,input,history,computed})=>({
  seed,train:input.train,original:history.lock.original,history:history.lock.decisions,...computed.commit
}))}
if(frozen)console.log(JSON.stringify(lock))
else{
  equal(lock,JSON.parse(read("range_lock.json")))
  console.log(JSON.stringify(panels.map(({seed,input,history,computed})=>evaluate(seed,input,history,computed))))
}
