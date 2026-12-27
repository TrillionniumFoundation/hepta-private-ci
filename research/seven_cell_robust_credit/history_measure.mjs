// Freeze the visible choices before calling this function.
import {originalArms} from "./split_frontier.mjs"
import {names,methods} from "./history_decision.mjs"

const N=4096,U=131072,Z=12
const check=(c,k)=>{if(!c)throw Error(k)}
const sum=x=>x.reduce((u,v)=>u+v,0)
function screen(left,right,w){
  let T=0n,Q=0n
  for(let i=0;i<N;i++){
    const d=BigInt(left[i]-right[i])
    T+=d;Q+=d*d
  }
  const n=BigInt(N),cap=(4n*n+45n)*T*T-49n*n*Q
  return {T:Number(T),Q:String(Q),margin:String(cap),
    mean:10000n*T>BigInt(N*w*U),precision:T>0n&&cap>0n}
}
function evaluate(name,trace,data){
  const {b,c,r}=data
  const score=new Int32Array(N),groups=[0,0,0,0],epochs=[]
  let R=0,loss=0,maximum=0,declines=0,held=0,moves=0
  for(let g=0;g<4;g++){
    const row={C:0,moves:0,declines:0,held:0}
    for(let i=0;i<N;i++){
      const p=g?trace[g-1][i]:Z,x=trace[g][i],o=25*i
      check(x<25&&p<25&& (p===x||b[g][o+x]>b[g][o+p]),"B move")
      const y=c[g][o+x],d=y-c[g][o+Z]
      if(p!==x)row.moves++
      if(d<0){
        row.declines++;groups[i%4]++
        if(p===x)row.held++
        loss-=d;maximum=Math.max(maximum,-d)
      }
      score[i]+=y;row.C+=y
      if(g===3)R+=r[o+x]
    }
    declines+=row.declines;held+=row.held;moves+=row.moves
    epochs.push(row)
  }
  return {name,score,C:sum(score),R,declines,held,moves,loss,maximum,groups,epochs}
}
function compare(arm,control){
  const s=screen(arm.score,control.score,128)
  const R=arm.R-control.R,down=arm.declines-control.declines
  return {key:control.name,...s,R,down,passed:s.mean&&s.precision&&R>=0,
    full:s.mean&&s.precision&&R>=0&&down<=0}
}
export function measure(data,frozen,makeHash){
  const {lock,acts,swaps}=frozen
  const orig=originalArms(data,data.raw,names,makeHash,lock.seed)
  check(data.train===lock.train&&orig.decisions===lock.original,"previous decisions")
  const base=orig.stats.map((w,i)=>({...w,score:orig.score[i]}))
  const arms=methods.map((key,h)=>evaluate(key,acts[h],data))
  const plain=arms.map(({score,...s})=>{
    const comparisons=base.slice(1).map(a=>compare({...s,score},a))
    return {...s,pass:comparisons.every(x=>x.passed),full:comparisons.every(x=>x.full)}
  })
  const original=base.slice(1)
  const primary=original.map(v=>compare(arms[0],v))
  const challenger=[...original,...arms.slice(0,-1)].map(v=>compare(arms.at(-1),v))
  const contrasts=swaps.flatMap((v,g)=>[0,2].map(k=>{
    const values=t=>Int32Array.from(v[t],(j,i)=>data.c[g+2][25*i+j])
    const left=values(k+1),right=values(k)
    const s=screen(left,right,32)
    const changed=v[k+1].reduce((sum,x,i)=>sum+Number(x!==v[k][i]),0)
    return {generation:g+3,parent:k?"new":"old",changed,...s}
  }))
  return {seed:lock.seed,train:data.train,assessment:data.assessment,original:orig.stats,
    arms:plain,primary,challenger,contrasts,transfer:contrasts.every(s=>s.mean&&s.precision)&&
      challenger.every(s=>s.full)&&lock.twice>0}
}
