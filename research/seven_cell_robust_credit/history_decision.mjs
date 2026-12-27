// Weight changes take effect one generation after the last input pair.
// No future table, latent parameter or sample index is a policy feature.
import {originalArms} from "./split_frontier.mjs"

const N=4096,U=131072,Z=12
export const names=["local_change","fixed_00","fixed_01","fixed_04","fixed_10","fixed_11","fixed_14","fixed_40","fixed_41","fixed_44","full_search","random","tied","pooled","maximin","only_b","hold"]
export const methods=["two","one","three","robustTwo","filterTwo","filterNow","learn"]
const check=(c,k)=>{if(!c)throw Error(k)}
const empty=()=>new Uint8Array(N)
const each=make=>Array.from({length:4},make)
const unit=()=>new Int32Array(N*25)

export function updateWeight(d,s,factor){
  check(d>=0n&&s>=0n&&d<=1n<<53n&&s<=1n<<53n&&(factor===3||factor===4),"moments")
  if(!s)return 2
  if(d<=s)return 1
  const raw=1n+(2n*BigInt(factor)*(d-s)+s)/(2n*s)
  return Number(raw>8n?8n:raw)
}

function moments(a,b,g,i){
  const z=i*25
  let d=0n,s=0n
  for(let t=1;t<=g;t++)for(let k=0;k<25;k++){
    const j=z+k
    const A=a[t][j]-a[t][z+Z],B=b[t][j]-b[t][z+Z]
    const X=a[t-1][j]-a[t-1][z+Z],Y=b[t-1][j]-b[t-1][z+Z]
    d+=BigInt((A+B-X-Y)**2)
    s+=BigInt((A-B)**2)+BigInt((X-Y)**2)
  }
  return [d,s]
}

function propose(a,b,H,o,p,w,arm){
  const filter=arm==="filterNow"||arm==="filterTwo"
  let high=0,chosen=p
  for(let j=0;j<25;j++){
    const A=a[o+j]-a[o+p],B=b[o+j]-b[o+p]
    if(filter&&B<=0)continue
    const v=arm==="robustTwo"?2*Math.min(A,B):A+B
    const rank=w*v+(arm==="filterNow"?0:H[o+j]-H[o+p])
    check(Number.isSafeInteger(rank)&&Math.abs(rank)<2**27,"rank")
    if(rank>high){high=rank;chosen=j}
  }
  return b[o+chosen]>b[o+p]?chosen:p
}

export function decide(input,seed,makeHash,observe=()=>{}){
  const {a,b,raw}=input
  const blank={a,b,c:each(unit),r:unit()}
  const original=originalArms(blank,raw,names,makeHash,seed).decisions
  const acts=methods.map(()=>each(empty)),w=each(empty),H=unit()
  w[0].fill(2);w[1].fill(2)
  const swaps=[each(empty),each(empty)],hash=makeHash()
  let changes=[0,0],twice=0
  const hist=each(()=>Array(9).fill(0))
  for(let g=0;g<4;g++){
    for(let i=0;i<N;i++){
      const o=i*25
      for(const [h,key] of methods.entries()){
        const p=g?acts[h][g-1][i]:Z
        const f=key==="learn"?w[g][i]:key==="one"||key==="filterNow"?1:key==="three"?3:2
        acts[h][g][i]=propose(a[g],b[g],H,o,p,f,key)
      }
      hist[g][w[g][i]]++
      if(g>=2){
        const paths=acts.at(-1),s=swaps[g-2]
        for(let k=0;k<4;k++){
          const p=paths[g-(k<2?2:1)][i],f=w[g-1+k%2][i]
          s[k][i]=propose(a[g],b[g],H,o,p,f,"learn")
        }
        check(s[3][i]===paths[g][i],"current swap")
        if(w[g][i]!==w[g-1][i]){
          changes[g-2]++
          if(g===3&&w[2][i]!==w[1][i])twice++
        }
      }
      if(g===1||g===2){
        const [d,s]=moments(a,b,g,i),u=updateWeight(d,s,g+2)
        observe(d,s,g+2,u)
        w[g+1][i]=u
      }
      for(let j=o;j<o+25;j++)H[j]+=a[g][j]+b[g][j]
    }
    hash.update(w[g])
    for(const rows of acts)hash.update(rows[g])
    if(g>=2)for(const line of swaps[g-2])hash.update(line)
  }
  const lock={seed,train:input.train,original,decisions:hash.digest("hex"),hist,changes,twice}
  return {lock,acts,swaps,w}
}
