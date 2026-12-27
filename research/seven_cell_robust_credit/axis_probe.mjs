// Paired, post-evaluation diagnostic on the two archival streams.
// Only completed A and B observations determine the two discrete precisions.
const N=4096,D=25,X=[-72,-5,0,5,72]
const check=v=>{if(!v)throw Error("axis diagnostic")}
export const weights=[[5,15],[5,25],[5,40],[5,10],[10,20],[7,25],[8,30]]
export const cutoffs=[22000,36000,45000,67000]

function axis(a,b,g,o,k) {
  const u=o+(k?20:24),v=o+(k?4:0)
  const sum=t=>a[t][u]-a[t][v]+b[t][u]-b[t][v]
  let noise=0,past=0
  for(let t=0;t<g;t++){
    noise+=(a[t][u]-a[t][v]-b[t][u]+b[t][v])**2
    past+=sum(t)
  }
  check(Number.isSafeInteger(noise))
  return {noise,change:g*sum(g)-past}
}

function propose(x,g,i,p,param){
  const {a,b}=x,o=D*i
  const [w0,w1,threshold]=param
  function project(k){
    const {noise,change}=axis(a,b,g,o,k)
    const w=g<2?10:noise>g*threshold*threshold?w0:w1
    return [5*g+w,(w-10)*change]
  }
  const [m,u]=project(0),[n,v]=project(1)
  function score(j){
    let sum=2*(a[g][o+j]+b[g][o+j])
    for(let t=0;t<g;t++)sum+=a[t][o+j]+b[t][o+j]
    const l=X[Math.floor(j/5)],r=X[j%5]
    const z=288*m*n*sum+(l+r)*u*n+(l-r)*v*m
    check(Number.isSafeInteger(z))
    return z
  }
  let high=score(p),best=p
  for(let j=0;j<D;j++){
    const z=score(j)
    if(z>high){best=j;high=z}
  }
  return b[g][o+best]>b[g][o+p]?best:p
}

export function choices(x,param){
  const arms=[]
  for(let g=0;g<4;g++){
    const prior=g?arms[g-1]:new Uint8Array(N).fill(12)
    arms.push(Uint8Array.from(prior,(p,i)=>propose(x,g,i,p,param)))
  }
  return arms
}

function screen(A,B,width){
  let sum=0n,square=0n,count=0
  for(let i=0;i<N;i++){
    const a=BigInt(A[i]-B[i])
    count+=Number(a!==0n);sum+=a;square+=a*a
  }
  const n=BigInt(N)
  const mean=10000n*sum>BigInt(N*width*131072)
  const precision=sum>0n&&(4n*n+45n)*sum*sum>49n*n*square
  return {sum:Number(sum),square:String(square),count,mean,precision}
}

function score(panel,arms){
  const C=new Int32Array(N)
  let R=0,down=0
  for(let g=0;g<4;g++)for(let i=0;i<N;i++){
    const j=arms[g][i],p=g?arms[g-1][i]:12,o=D*i
    check(j===p||panel.b[g][o+j]>panel.b[g][o+p])
    const y=panel.c[g][o+j]
    C[i]+=y
    down+=Number(y<panel.c[g][o+12])
    if(g===3)R+=panel.r[o+j]
  }
  return {C,R,down}
}

function swaps(data,trace,param){
  const out=[]
  for(let g=2;g<4;g++)for(const row of [trace[g-2],trace[g-1]]){
    const s=p=>Int32Array.from(row,(j,i)=>data.c[g][D*i+propose(data,g,i,j,p)])
    out.push(screen(s(param),s([10,10,0]),32))
  }
  return out
}

export function report(panel,old){
  const compare=[10,10,0],base=score(panel,choices(panel,compare))
  const ref=old.arms[0]
  check(base.C.reduce((x,y)=>x+y,0)===ref.C&&base.R===ref.R&&base.down===ref.declines)
  const results=[]
  for(const [h,l] of weights)for(const t of cutoffs){
    const param=[h,l,t]
    const actions=choices(panel,param)
    const z=score(panel,actions)
    const all=screen(z.C,base.C,128)
    const terms=swaps(panel,actions,param)
    results.push({param,all,R:z.R-base.R,declines:z.down-base.down,terms,
      pass:all.mean&&all.precision&&z.R>=base.R&&z.down<=base.down&&
        terms.every(q=>q.mean&&q.precision)})
  }
  return results
}
