// Diagonal, paired sample statistics. Only current and past A and B are inputs.
const D=25,N=4096,positions=[-72,-5,0,5,72]
const check=v=>{if(!v)throw Error("range history invariant")}
export const seeds=[18406241,32415931]
export const labels=["range","uniform","equal","mean","flat","frozen","late","every","instant","reset"]

function observe(input,g,i,k){
  const a=input.a[g],b=input.b[g],raw=input.raw[g]
  const l=D*i+(k?4:0),h=D*i+(k?20:24)
  let sum=0,low=Infinity,high=-Infinity,square=0
  for(let j=0;j<12;j++){
    const z=raw[12*h+j]-raw[12*l+j]
    low=Math.min(low,z);high=Math.max(high,z)
    square+=z*z
    sum+=z
  }
  const noise=12*square-sum*sum
  check(sum===a[h]-a[l]&&Number.isSafeInteger(noise)&&noise>=0)
  return {noise,mid:6*(low+high),A:sum,B:b[h]-b[l]}
}

function high(items,stop){
  let raw=0
  for(let t=0;t<=stop;t++)raw+=items[t].noise
  check(Number.isSafeInteger(raw))
  return raw>=(stop+1)*132*8900**2
}

function correction(items,g,method,stop){
  const mixed=method==="every"||high(items,method==="frozen"?0:stop)
  const w=method==="flat"||method==="reset"||g<2?10:mixed?7:15
  const d=method==="uniform"?127:method==="equal"?2:3
  const a=method==="uniform"?91:method==="equal"?1:2
  const use=mixed&&method!=="reset"&&method!=="mean"&&(method!=="late"||g>=2)
  let before=0,after=0
  for(let t=0;t<=g;t++){
    const {A,B,mid}=items[t]
    const v=A+B
    before+=(t===g?2:1)*v
    const corrected=use?2*(a*mid+(d-a)*B):d*v
    after+=(t===g?w:5)*corrected
  }
  const m=d*(5*g+w),u=(g+2)*after-m*before
  check(Number.isSafeInteger(u))
  return [m,u]
}

// Select with two integer affine corrections. For the rational 91/127 control
// reduce common factors before evaluating the rank. Fall back to BigInt when
// any of the three term magnitudes could exhaust Number precision.
function choose(x,g,i,obs,p,method,stop){
  const o=D*i
  const [m,u]=correction(obs[0],g,method,stop)
  const [n,v]=correction(obs[1],g,method,stop)
  function gcd(x,y){return y?gcd(y,x%y):x}
  const t=gcd(m,n),M=m/t,N1=n/t,L=M*n
  const c=288*L,d=u*N1,e=v*M
  check([c,d,e].every(Number.isSafeInteger))
  const narrow=c*(g+2)*24*131072+144*(Math.abs(d)+Math.abs(e))<2**52
  function rank(j){
    let score=0
    for(let k=0;k<=g;k++)score+=(k===g?2:1)*(x.a[k][o+j]+x.b[k][o+j])
    const l=positions[Math.floor(j/5)],r=positions[j%5]
    if(narrow)return c*score+d*(l+r)+e*(l-r)
    return BigInt(c)*BigInt(score)+BigInt(d)*BigInt(l+r)+BigInt(e)*BigInt(l-r)
  }
  let best=p,value=rank(p)
  for(let j=0;j<D;j++){
    const y=rank(j)
    if(y>value){best=j;value=y}
  }
  return x.b[g][o+best]>x.b[g][o+p]?best:p
}

export function paths(input,make){
  const paths=labels.map(()=>Array.from({length:4},()=>new Uint8Array(N)))
  const swaps=Array.from({length:12},()=>new Uint8Array(N))
  const highCounts=Array(4).fill(0),changed=Array(4).fill(0)
  let twice=0
  for(let i=0;i<N;i++){
    const obs=[[],[]]
    let prior=0,revised=false
    for(let g=0;g<4;g++){
      for(let k=0;k<2;k++)obs[k].push(observe(input,g,i,k))
      const stop=Math.max(0,g-1)
      const tag=+high(obs[0],stop)+2*high(obs[1],stop)
      highCounts[g]+=(tag&1)+(tag>>1)
      changed[g]+=Number(g>0&&tag!==prior)
      if(g===2)revised=tag!==prior
      if(g===3)twice+=Number(revised&&tag!==prior)
      prior=tag
      for(const [pos,key] of labels.entries()){
        const p=g?paths[pos][g-1][i]:12
        paths[pos][g][i]=choose(input,g,i,obs,p,key,key==="instant"?g:stop)
      }
      if(g>=2)for(let j=0;j<2;j++){
        const p=paths[0][g-2+j][i],b=6*(g-2)+3*j
        swaps[b][i]=choose(input,g,i,obs,p,"range",g-2)
        swaps[b+1][i]=choose(input,g,i,obs,p,"range",g-1)
        swaps[b+2][i]=choose(input,g,i,obs,p,"reset",g-1)
        if(j===1)check(swaps[b+1][i]===paths[0][g][i])
      }
    }
  }
  const h=make()
  for(const v of [...paths.flat(),...swaps])h.update(v)
  return {paths,swaps,commit:{sha256:h.digest("hex"),highCounts,changed,twice}}
}
