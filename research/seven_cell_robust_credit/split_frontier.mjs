// Deterministic NumPy PCG64 compatibility for these small nonnegative seeds
// and bounded integer draws. Used only to replay the finite numerical panel.
export function draws(seed){
  if(!Number.isInteger(seed)||seed<0||seed>0xffffffff)throw Error("seed")
  const m=Math.imul,shift=v=>(v^(v>>>16))>>>0
  let c=0x43b0d7e5
  const fold=v=>{const x=v^c;c=m(c,0x931e8875);return shift(m(x,c))}
  const pool=[seed,0,0,0].map(fold)
  for(let i=0;i<4;i++)for(let j=0;j<4;j++)if(i!==j)
    pool[j]=shift(m(0xca01f9dd,pool[j])-m(0x4973f715,fold(pool[i])))
  c=0x8b51f9dd
  const u=Array.from({length:8},(_,i)=>{
    const x=pool[i%4]^c
    c=m(c,0x58f38ded)
    return BigInt(shift(m(x,c)))
  })
  const seed128=j=>(u[j+1]<<96n)|(u[j]<<64n)|(u[j+3]<<32n)|u[j+2]
  const step=47026247687942121848144207491837523525n
  const add=BigInt.asUintN(128,(seed128(4)<<1n)|1n)
  let state=BigInt.asUintN(128,(add+seed128(0))*step+add)
  let other=null
  function word(){
    if(other!==null){const v=other;other=null;return v}
    state=BigInt.asUintN(128,state*step+add)
    const x=BigInt.asUintN(64,state^(state>>64n)),r=state>>122n
    const v=BigInt.asUintN(64,(x>>r)|(x<<(64n-r)))
    other=Number(v>>32n)
    return Number(v&0xffffffffn)
  }
  return n=>{
    if(!Number.isInteger(n)||n<2||n>4096)throw Error("draw width")
    const floor=4294967296%n
    for(;;){
      const v=word()*n
      if((v>>>0)>=floor)return Math.floor(v/4294967296)
    }
  }
}
const Z=12,N=4096,seed=1628107,U=131072
const coords=[-3865470566/4294967296,-1/16,0,1/16,3865470566/4294967296]
const requireThat=(ok,name)=>{if(!ok)throw Error(name)}
const sample=(rng,size,h)=>Int16Array.from({length:size},()=>rng(2*h+1)-h)
export function latent(gen,seed=1628107){
  const base=draws(seed),delta=draws(seed+100+gen)
  const m=sample(base,N,22),v=sample(base,N,22)
  const a=sample(base,N*2,40),b=sample(base,N*2,144),d=sample(base,N*2,136)
  const e=sample(delta,N,4),z=sample(delta,N,4)
  for(let i=0;i<N;i++){m[i]+=e[i];v[i]+=z[i]}
  return {m,v,a,b,d}
}
function panel(gen,phase,hash,seed=1628107){
  const {m,v,a,b,d}=latent(gen,seed)
  const rng=draws(seed+500+10*gen+phase),w=phase<2?12:32,n=N*w
  const ch=sample(rng,n,56),cl=sample(rng,n,10),dh=sample(rng,n,56),dl=sample(rng,n,10)
  const pe=sample(rng,2*n,3),re=sample(rng,2*n,16),qe=sample(rng,2*n,60),de=sample(rng,2*n,36)
  const term=sample(rng,2*n,112),prior=sample(rng,n,320)
  const sums=new Int32Array(N*25),chunk=new Uint8Array(128*25*w*8),buf=new DataView(chunk.buffer)
  let cursor=0
  for(let i=0;i<N;i++){
    const gc=i%4<2?ch:cl,gd=i%2===0?dh:dl,gamma=i%8<4?-0.125:0.125,k=i*2
    for(let j=0;j<25;j++){
      const x=coords[Math.floor(j/5)],y=coords[j%5]
      let sum=0
      for(let t=i*w;t<(i+1)*w;t++){
        const h=2*t,M=m[i]+gc[t],V=v[i]+gd[t]
        const rx=(a[k]+re[h]+(M+V+pe[h])*x)/1024
        const ry=(a[k+1]+re[h+1]+(M-V+pe[h+1])*y)/1024
        const px=(512+b[k]+qe[h]+(d[k]+de[h])*x)/1024
        const py=(512+b[k+1]+qe[h+1]+(d[k+1]+de[h+1])*y)/1024
        let u=term[h]/1024,l=term[h+1]/1024
        for(let step=0;step<10;step++){
          const left=l+px*(u-l),right=l+py*(u-l)
          u=rx+left*(0.625+gamma*left)
          l=ry+right*(0.625+gamma*right)
        }
        const raw=(l+(512+prior[t])/1024*(u-l))*U,low=Math.floor(raw)
        const val=raw-low===0.5?low+(low&1):Math.round(raw)
        requireThat(Math.abs(val)<=U,"range")
        buf.setInt32(cursor,val,true)
        buf.setInt32(cursor+4,val<0?-1:0,true)
        cursor+=8;sum+=val
      }
      sums[i*25+j]=sum
    }
    if(cursor===chunk.byteLength){hash.update(chunk);cursor=0}
  }
  requireThat(cursor===0,"buffer")
  return sums
}
export function training(makeHash,source){
  const ht=makeHash(),a=[],b=[],raw=[]
  for(let g=0;g<4;g++){
    let cursor=0
    const individual=new Int32Array(N*25*12)
    a.push(panel(g,0,{update:x=>{
      ht.update(x)
      const bytes=new DataView(x.buffer,x.byteOffset,x.byteLength)
      for(let i=0;i<x.length;i+=8)individual[cursor++]=bytes.getInt32(i,true)
    }},source))
    requireThat(cursor===individual.length,"A count")
    raw.push(individual)
    b.push(panel(g,1,ht,source))
  }
  const train=ht.digest("hex")
  return {a,b,raw,train}
}

export function future(makeHash,source){
  const hs=makeHash(),c=[]
  const r=panel(0,3,hs,source)
  for(let g=0;g<4;g++)c.push(panel(g,2,hs,source))
  const assessment=hs.digest("hex")
  return {r,c,assessment}
}

export function replay(makeHash,reference){
  const {a,b,raw,train}=training(makeHash,seed)
  requireThat(train===reference.commitment.train,"training replay "+train)
  const {r,c,assessment}=future(makeHash,seed)
  requireThat(assessment===reference.assessment,"C and R replay "+assessment)
  return {a,b,c,r,raw,train,assessment}
}

// Nine endpoint/central choices and component signs from splitrisk_support.py.
// A positive loss on even one legal future sample excludes this action from a
// guarantee over all possible repetitions of that sample at the fixed latent.
function counterexamples(makeHash,reference){
  const h=makeHash(),out=[]
  const trim=(x,r)=>x-Math.min(r,Math.max(-r,x))
  const support=(x,r)=>[x-r,trim(x,r),x+r]
  const buffer=new Uint8Array(N*25*8),v32=new DataView(buffer.buffer)
  for(let g=0;g<4;g++){
    const {m,v,a,b,d}=latent(g),loss=new Int32Array(N*25)
    const counts=[0,0,0,0]
    for(let i=0;i<N;i++){
      const k=2*i,gamma=i%8<4?-0.125:0.125
      const cm=support(m[i],i%4<2?56:10),ct=support(v[i],i%2===0?56:10)
      const rx=trim(a[k],16),ry=trim(a[k+1],16)
      const qx=512+trim(b[k],60),qy=512+trim(b[k+1],60)
      const dx=trim(d[k],36),dy=trim(d[k+1],36)
      function value(j,M,V){
        const x=coords[Math.floor(j/5)],y=coords[j%5]
        const X=(rx+(M+V-3*Math.sign(x))*x)/1024,Y=(ry+(M-V-3*Math.sign(y))*y)/1024
        const P=(qx+dx*x)/1024,Q=(qy+dy*y)/1024
        let u=0,l=0
        for(let t=0;t<10;t++){
          const s=l+P*(u-l),b=l+Q*(u-l)
          u=X+s*(0.625+gamma*s)
          l=Y+b*(0.625+gamma*b)
        }
        const raw=(l+0.5*(u-l))*U,lo=Math.floor(raw)
        return raw-lo===0.5?lo+(lo&1):Math.round(raw)
      }
      const base=value(Z,0,0)
      for(let j=0;j<25;j++){
        let worst=-Infinity
        for(const M of cm)for(const V of ct)worst=Math.max(worst,base-value(j,M,V))
        const index=i*25+j
        loss[index]=worst
        v32.setInt32(index*8,worst,true)
        v32.setInt32(index*8+4,worst<0?-1:0,true)
        if(worst>0)counts[i%4]++
        if(j===Z)requireThat(worst===0,"zero")
      }
    }
    requireThat(String(counts)===String(reference.rows[g].constructed_grid),"witness counts")
    h.update(buffer)
    out.push(loss)
  }
  const witness=h.digest("hex")
  requireThat(witness===reference.witness,"witness "+witness)
  return {loss:out,witness}
}

// Upper bounds grant the oracle each future score and ignore the original
// B gate, inheritance, rule choice, and the other objective. No lower bound on
// the real frequency of regression follows from these witness counts.
export function envelope(data,loss,reference){
  const {c,r}=data
  const cz=reference.C_sums.reduce((x,y)=>x+y,0),rz=reference.retention_sum
  const threshold=reference.controls.map(m=>({method:m.key,C:cz-m.overall.sum,R:rz-m.retention.sum}))
  const bestC=threshold.slice().sort((x,y)=>y.C-x.C)[0]
  const bestR=threshold.slice().sort((x,y)=>y.R-x.R)[0]
  const requiredC=bestC.C+1+Math.floor(N*4*32*U/10000)
  const requiredR=bestR.R
  function audit(values,eligibility,target){
    const byGroup=Array.from({length:4},()=>({hold:0,relaxed:0,omniscient:0,slots:0,optional:0}))
    const gains=[]
    for(let g=0;g<values.length;g++)for(let i=0;i<N;i++){
      const start=25*i,base=values[g][start+Z],group=byGroup[i%4]
      let best=base,upper=base
      for(let j=start;j<start+25;j++){
        const y=values[g][j]
        if(eligibility[g][j]<=0)best=Math.max(best,y)
        upper=Math.max(upper,y)
      }
      group.hold+=base;group.relaxed+=best;group.omniscient+=upper;group.slots++
      if(upper>best){group.optional++;gains.push(upper-best)}
    }
    const sum=k=>byGroup.reduce((s,x)=>s+x[k],0)
    const hold=sum("hold"),safeUpper=sum("relaxed"),unrestricted=sum("omniscient")
    gains.sort((x,y)=>y-x)
    let value=safeUpper,index=0
    while(value<target&&index<gains.length)value+=gains[index++]
    const crossing=value<target?null:{needed:index,previous:index?value-gains[index-1]:null,value}
    return {byGroup,hold,safeUpper,unrestricted,target,gap:target-safeUpper,crossing}
  }
  const C=audit(c,loss,requiredC),R=audit([r],[loss[3]],requiredR)
  const hold=threshold.find(x=>x.method==="hold")
  requireThat(C.hold===hold.C&&R.hold===hold.R,"hold")
  return {bestC,bestR,C,R}
}

// Integers only. Give an omniscient scheduler all 25 parameters after each
// generation while retaining strict B and zero observed C declines. Price
// every deployed slot with a constructive future counterexample by p units.
function riskDP(data,loss,p,scale,retWeight,forbid=false,subset=N){
  const {b,c,r}=data
  const impossible=-1e15
  let value=0,score=0,kept=0,exposed=0
  for(let i=0;i<subset;i++){
    const off=25*i
    let prev=new Float64Array(25).fill(impossible),ps=new Float64Array(25),px=new Float64Array(25)
    prev[Z]=0
    for(let g=0;g<4;g++){
      const next=new Float64Array(25).fill(impossible),ns=new Float64Array(25),nx=new Float64Array(25)
      for(let j=0;j<25;j++){
        const risk=Number(loss[g][off+j]>0),reward=c[g][off+j]
        if((forbid&&risk)||reward<c[g][off+Z])continue
        let winner=-1
        for(let k=0;k<25;k++){
          if(prev[k]===impossible||j!==k&&b[g][off+j]<=b[g][off+k])continue
          if(winner<0||prev[k]>prev[winner]||
            (prev[k]===prev[winner]&&px[k]<px[winner]))winner=k
        }
        if(winner<0)continue
        next[j]=prev[winner]+scale*reward-risk*p+(g===3?retWeight*r[off+j]:0)
        ns[j]=ps[winner]+reward
        nx[j]=px[winner]+risk
      }
      prev=next;ps=ns;px=nx
    }
    let z=0
    for(let j=1;j<25;j++)if(prev[j]>prev[z]||prev[j]===prev[z]&&px[j]<px[z])z=j
    requireThat(prev[z]>impossible,"feasible")
    value+=prev[z];score+=ps[z];exposed+=px[z];kept+=r[off+z]
  }
  requireThat(Number.isSafeInteger(value)&&value===score*scale+kept*retWeight-exposed*p,"dual")
  return {value,score,kept,exposed,p,scale,retWeight,forbid}
}

// Four stages per lineage. The continuation state for this upper bound is
// the last grid point and the number of exposed decisions. All rewards visible.
export function histories(data,loss,subset=N){
  const {b,c,r}=data,records=[]
  const invalid=-1e15
  for(let i=0;i<subset;i++){
    const index=25*i
    let prev=new Float64Array(125).fill(invalid),paths=new Int32Array(125)
    prev[Z]=0
    for(let g=0;g<4;g++){
      const next=new Float64Array(125).fill(invalid),route=new Int32Array(125)
      for(let j=0;j<25;j++){
        const y=c[g][index+j],risk=Number(loss[g][index+j]>0)
        if(y<c[g][index+Z])continue
        for(let k=0;k<25;k++){
          if(j!==k&&b[g][index+j]<=b[g][index+k])continue
          for(let q=0;q<=g;q++){
            const from=25*q+k,to=25*(q+risk)+j
            if(prev[from]===invalid)continue
            const sum=prev[from]+y
            if(sum>next[to]){
              next[to]=sum
              route[to]=paths[from]*25+j
            }
          }
        }
      }
      prev=next;paths=route
    }
    const last=[]
    for(let pos=0;pos<125;pos++)if(prev[pos]!==invalid)
      last.push([Math.floor(pos/25),prev[pos],r[index+pos%25],paths[pos]])
    requireThat(last.some(x=>x[0]===0),"zero available")
    records.push(last)
  }
  return records
}

// A separating price p certifies that histories with <=k exposed decisions
// cannot meet both necessary score floors. Costs are integral. The hull
// locates a useful p, then a second recurrence can verify the dual value.
export function separate(records,needC,needR,u,v){
  const segments=[]
  const target=u*needC+v*needR
  let base=0
  for(let i=0;i<records.length;i++){
    const top=new Float64Array(5).fill(-1e15)
    for(const [q,c,r] of records[i])top[q]=Math.max(top[q],u*c+v*r)
    let q=0
    base+=top[0]
    for(;;){
      let next=q
      for(let j=q+1;j<=4;j++)if(top[j]>top[q]&&(next===q||
        (top[j]-top[q])*(next-q)>(top[next]-top[q])*(j-q)))next=j
      if(next===q)break
      segments.push({n:top[next]-top[q],d:next-q})
      q=next
    }
  }
  if(base>=target)return {u,v,base,target,lower:0}
  segments.sort((a,b)=>b.n*a.d-a.n*b.d)
  let total=base,count=0
  for(const {n,d} of segments){
    if(total+n>=target){
      const lower=count+Math.ceil((target-total)*d/n)
      const cap=total*d-count*n
      const direct=records.reduce((s,vs)=>s+Math.max(...vs.map(([q,c,r])=>(u*c+v*r)*d-n*q)),0)
      requireThat(Number.isSafeInteger(cap)&&cap===direct,"support")
      requireThat(cap+n*(lower-1)<target*d&&cap+n*lower>=target*d,"crossing")
      return {u,v,base,target,lower,n,d,cap}
    }
    total+=n;count+=d
  }
  return {u,v,base,target,maximum:total,lower:null}
}

function tableFor(visible,base,b,g,cache,parent){
  const rules=[1,2,5]
  if(cache.has(parent))return cache.get(parent)
  const best=new Int32Array(9),pick=new Int32Array(9).fill(parent)
  for(let j=0;j<25;j++){
    let up=0,down=0
    for(let k=0;k<12;k++){
      const x=visible[(base+j)*12+k]-visible[(base+parent)*12+k]
      if(x>0)up+=x
      else down-=x
    }
    const common=(Math.floor(j/5)-Math.floor(parent/5))*(j%5-parent%5)>0
    for(let a=0;a<9;a++){
      const v=up-rules[common?Math.floor(a/3):a%3]*down
      if(v>best[a]){best[a]=v;pick[a]=j}
    }
  }
  for(let k=0;k<9;k++)if(b[g][base+pick[k]]<=b[g][base+parent])pick[k]=parent
  cache.set(parent,pick)
  return pick
}

// Replay all 17 arms, including the inherited-rule swaps in the committed order.
export function originalArms(data,raw,names,makeHash,seed){
  const {a,b,c,r}=data
  const arms=names.map(()=>new Int32Array(N).fill(Z))
  const score=names.map(()=>new Int32Array(N)),R=names.map(()=>new Int32Array(N))
  let prior=new Int32Array(N).fill(Z),prev=new Int32Array(N).fill(4),active=new Int32Array(N).fill(4)
  const hash=makeHash()
  const pack=rows=>{
    const buf=new Uint8Array(rows.length*N*8),v=new DataView(buf.buffer)
    let at=0
    for(const row of rows)for(const id of row){v.setInt32(at,id,true);at+=8}
    hash.update(buf)
  }
  const declines=Array(17).fill(0)
  for(let g=0;g<4;g++){
    const rand=draws(seed+1000+g)
    const swap=Array.from({length:4},()=>new Int32Array(N))
    const original=arms[0].slice(),nextRule=active.slice()
    for(let i=0;i<N;i++){
      const base=i*25,visible=raw[g],cache=new Map()
      const table=p=>tableFor(visible,base,b,g,cache,p)
      function choose(p,start,local){
        const x=table(p)
        let k=start,best=b[g][base+x[start]]
        for(let j=0;j<9;j++){
          if(local&&Math.floor(j/3)!==Math.floor(start/3)&&j%3!==start%3)continue
          const v=b[g][base+x[j]]
          if(v>best){best=v;k=j}
        }
        return [x[k],k]
      }
      if(g){
        const then=table(prior[i]),now=table(original[i])
        swap[0][i]=then[prev[i]];swap[1][i]=then[active[i]]
        swap[2][i]=now[prev[i]];swap[3][i]=now[active[i]]
      }
      for(let h=0;h<17;h++){
        const p=arms[h][i],name=names[h]
        let j=p
        if(h===0){
          const pair=choose(p,active[i],true)
          j=pair[0];nextRule[i]=pair[1]
        }else if(h<=9)j=table(p)[h-1]
        else if(name==="full_search")j=choose(p,4,false)[0]
        else if(name==="random")j=table(p)[rand(9)]
        else if(name!=="hold"){
          let high=0
          for(let t=0;t<25;t++){
            const A=a[g][base+t]-a[g][base+p],B=b[g][base+t]-b[g][base+p]
            const val=name==="tied"?(t%6===0?A:-Infinity):
              name==="pooled"?A+B:name==="maximin"?Math.min(A,B):B
            if(val>high){high=val;j=t}
          }
          if(b[g][base+j]<=b[g][base+p])j=p
        }
        arms[h][i]=j
        score[h][i]+=c[g][base+j]
        if(c[g][base+j]<c[g][base+Z])declines[h]++
        if(g===3)R[h][i]=r[base+j]
      }
    }
    if(g)pack(swap)
    pack([nextRule]);pack(arms)
    prev=active;prior=original;active=nextRule
  }
  const decisions=hash.digest("hex")
  const sum=x=>x.reduce((t,v)=>t+v,0)
  const stats=names.map((name,j)=>({name,C:sum(score[j]),R:sum(R[j]),declines:declines[j]}))
  return {score,R,stats,decisions}
}

export function controls(data,raw,ref,makeHash){
  const result=originalArms(data,raw,ref.method_order,makeHash,seed)
  const {stats,decisions}=result
  requireThat(decisions===ref.commitment.decisions,"decisions "+decisions)
  const sum=x=>x.reduce((t,v)=>t+v,0)
  requireThat(stats[0].C===sum(ref.C_sums)&&stats[0].R===ref.retention_sum&&
    stats[0].declines===ref.declines,"local")
  for(const [i,row] of ref.controls.entries()){
    const v=stats[i+1]
    requireThat(row.key===v.name&&stats[0].C-v.C===row.overall.sum&&
      stats[0].R-v.R===row.retention.sum&&v.declines===row.declines,"control "+row.key)
  }
  return result
}

export function varianceBound(records,m,maxR,unit,v,price,limit){
  // Maximize W - alpha*sqrt(Q) over a superset. Each choice contributes
  // (d^2, unit*d + v*r - price*k). Sum the upper concave hulls.
  const edges=[]
  const ge=(a,b)=>BigInt(a.h)*BigInt(b.q)>=BigInt(b.h)*BigInt(a.q)
  const step=(a,b)=>({q:b.q-a.q,h:b.h-a.h})
  let totalQ=0n,totalH=BigInt(price)*BigInt(limit)-BigInt(v)*BigInt(maxR)
  for(let i=0;i<records.length;i++){
    const rows=records[i].map(([k,c,r])=>{
      const delta=c-m[i]
      const q=delta**2,h=unit*delta+v*r-price*k
      requireThat(Number.isSafeInteger(q)&&Number.isSafeInteger(h),"scale")
      return {q,h}
    }).sort((a,b)=>a.q-b.q||b.h-a.h)
    const hull=[]
    for(const x of rows){
      if(hull.length&&x.h<=hull.at(-1).h)continue
      while(hull.length>1&&ge(step(hull.at(-1),x),step(hull.at(-2),hull.at(-1))))hull.pop()
      hull.push(x)
    }
    totalQ+=BigInt(hull[0].q);totalH+=BigInt(hull[0].h)
    for(let j=1;j<hull.length;j++)edges.push(step(hull[j-1],hull[j]))
  }
  edges.sort((a,b)=>ge(a,b)?ge(b,a)?0:-1:1)
  const n=BigInt(records.length)
  let best=null,violations=0
  function inspect(j){
    const slack=49n*n*BigInt(unit)**2n*totalQ-(4n*n+45n)*totalH**2n
    if(totalH>0n&&slack<0n)violations++
    const approximate=Number(totalH)/unit-7*Math.sqrt(Number(n*totalQ)/Number(4n*n+45n))
    if(!best||approximate>best.approximate)
      best={j,approximate,H:String(totalH),Q:String(totalQ),slack:String(slack)}
  }
  inspect(0)
  for(let j=0;j<edges.length;j++){
    totalQ+=BigInt(edges[j].q)
    totalH+=BigInt(edges[j].h)
    inspect(j+1)
  }
  return {unit,v,price,limit,vertices:edges.length+1,violations,best}
}

// For the maximin screen alone T is at least minSum. Replacing one path
// by the maximal C at fixed ending and exposure preserves T^2-alpha^2 Q
// whenever its final d <= minSum/alpha^2. Expand every exceptional lineage.
export function restore(data,loss,records,m,minSum){
  const n=records.length,exceptional=[],expanded=records.slice()
  const {b,c,r}=data
  let maximum=-Infinity
  for(let i=0;i<n;i++){
    const d=Math.max(...records[i].map(x=>x[1]-m[i]))
    maximum=Math.max(maximum,d)
    if(d*49*n<=minSum*(4*n+45))continue
    const rows=[],o=25*i
    function explore(g,prior,q,sum,code){
      if(g===4){rows.push([q,sum,r[o+prior],code]);return}
      for(let j=0;j<25;j++){
        if((j===prior||b[g][o+j]>b[g][o+prior])&&c[g][o+j]>=c[g][o+Z])
          explore(g+1,j,q+Number(loss[g][o+j]>0),sum+c[g][o+j],code*25+j)
      }
    }
    explore(0,Z,0,0,0)
    requireThat(rows.length>0,"restored")
    exceptional.push({i,d,kept:records[i].length,all:rows.length})
    expanded[i]=rows
  }
  return {expanded,maximum,exceptional}
}

export function verifySmall(){
  // Compare dynamic states to exhaustive paths on a small subgrid. Other
  // actions have worse C and cannot occur. Ties on B only allow holding.
  const ids=[1,7,12,13,22]
  const sample=draws(981632),make=()=>new Int32Array(25).fill(-1000)
  const trials=256
  let paths=0,reachable=0
  for(let t=0;t<trials;t++){
    const b=[],c=[],loss=[],r=make(),best=new Map()
    for(const j of ids)r[j]=sample(25)-12
    for(let g=0;g<4;g++){
      b.push(make());c.push(make());loss.push(make())
      for(const j of ids){
        b[g][j]=sample(6)
        c[g][j]=sample(13)-6
        loss[g][j]=j===Z?0:sample(3)-1
      }
    }
    function visit(g,prior,q,sum){
      if(g===4){
        paths++
        const k=25*q+prior
        best.set(k,Math.max(best.get(k)??-1e15,sum))
        return
      }
      for(const j of ids)if((j===prior||b[g][j]>b[g][prior])&&c[g][j]>=c[g][Z])
        visit(g+1,j,q+Number(loss[g][j]>0),sum+c[g][j])
    }
    visit(0,Z,0,0)
    const a=histories({b,c,r},loss,1)[0]
    requireThat(best.size===a.length,"enumerated size")
    for(const [q,s,w,path] of a){
      const j=path%25
      requireThat(best.get(25*q+j)===s&&r[j]===w,"enumerated value")
    }
    const dp=riskDP({b,c,r},loss,2,3,5,false,1)
    requireThat(dp.value===Math.max(...a.map(([q,s,w])=>3*s+5*w-2*q)),"penalty")
    reachable+=best.size
  }
  return {trials,paths,reachable}
}

// A certificate is an array of four-digit base-25 paths. Recompute everything
// from raw B, C, R and witness values; no dynamic table is needed to accept it.
export function checkTrace(paths,data,loss,arms){
  requireThat(paths.length===N,"lineages")
  const C=new Int32Array(N),R=new Int32Array(N)
  const byStep=[0,0,0,0],byGroup=[0,0,0,0],moves=[0,0,0,0]
  let exposed=0,retention=0,score=0,nonzero=0
  for(let i=0;i<N;i++){
    const key=paths[i],off=25*i
    requireThat(Number.isInteger(key)&&key>=0&&key<25**4,"path")
    let parent=Z
    for(let g=0;g<4;g++){
      const j=Math.floor(key/(25**(3-g)))%25
      const x=off+j,now=data.c[g][x]
      requireThat(now>=data.c[g][off+Z],"observed decline")
      if(parent!==j){
        requireThat(data.b[g][x]>data.b[g][off+parent],"B")
        moves[g]++
      }
      if(loss[g][x]>0){exposed++;byStep[g]++;byGroup[i%4]++}
      if(j!==Z)nonzero++
      C[i]+=now;parent=j
    }
    R[i]=data.r[off+parent]
    retention+=R[i];score+=C[i]
  }
  const gates=arms.stats.slice(1).map((a,h)=>{
    let t=0n,q=0n
    for(let i=0;i<N;i++){
      const d=BigInt(C[i]-arms.score[h+1][i])
      t+=d;q+=d*d
    }
    const n=BigInt(N)
    const screen=(4n*n+45n)*t*t-49n*n*q
    const delta=retention-a.R
    const mean=t*10000n>BigInt(N*4*32*U)
    return {key:a.name,T:String(t),Q:String(q),margin:String(screen),delta,mean,
      pass:mean&&screen>0n&&delta>=0&&a.declines>=0}
  })
  return {exposed,byStep,byGroup,moves,nonzero,score,retention,observedDeclines:0,
    pass:gates.every(x=>x.pass),gates}
}

// Construction only. The integer checks above and the lower bound do not
// depend on finding optimal weights or on floating-point tie handling.
export function traceExamples(records,m){
  const simple=[],screened=[]
  for(let i=0;i<N;i++){
    let a=-Infinity,b=-Infinity,u=-1,v=-1
    for(const [k,c,r,path] of records[i]){
      const d=c-m[i],h=25*c+7*r-2337215*k
      const j=d-2.8e-7*d*d-93822.34191894531*k+0.24972915649414062*r
      if(h>a){a=h;u=path}
      if(j>b){b=j;v=path}
    }
    simple.push(u);screened.push(v)
  }
  // Single-lineage exchanges selected after looking at all future scores.
  simple[2660]=49479
  screened[143]=2
  return {simple,screened}
}

// Give a future-aware selector every original rule at every step, including
// those outside the allowed single-coordinate edits. Optionally add a veto.
export function menuOracle(data,raw){
  const {b,c,r}=data
  const variants=[false,true].map(veto=>({veto,firstEmpty:[0,0,0,0],zero:0,C:0,R:0,forced:0,freeC:0}))
  for(let i=0;i<N;i++){
    const base=25*i
    const initial=()=>new Map([[Z,[0,0,0]]])
    let current=variants.map(initial)
    for(let g=0;g<4;g++){
      const visible=raw[g],cache=new Map()
      const table=p=>tableFor(visible,base,b,g,cache,p)
      current=current.map((prev,h)=>{
        const next=new Map(),v=variants[h]
        for(const [p,[safe,declines,any]] of prev){
          const choices=table(p)
          for(const j of (v.veto?[...choices,p]:choices)){
            const score=c[g][base+j],worse=Number(score<c[g][base+Z])
            const [before,low,free]=next.get(j)??[-Infinity,Infinity,-Infinity]
            next.set(j,[Math.max(before,worse?-Infinity:safe+score),
              Math.min(low,declines+worse),Math.max(free,any+score)])
          }
        }
        if([...prev.values()].some(x=>Number.isFinite(x[0]))&&
           ![...next.values()].some(x=>Number.isFinite(x[0])))v.firstEmpty[g]++
        return next
      })
    }
    for(const [h,options] of current.entries()){
      const v=variants[h],rows=[...options.entries()],available=rows.filter(([,a])=>Number.isFinite(a[0]))
      v.freeC+=Math.max(...rows.map(([,a])=>a[2]))
      v.forced+=Math.min(...rows.map(([,a])=>a[1]))
      if(!available.length)continue
      v.zero++
      v.C+=Math.max(...available.map(([,a])=>a[0]))
      v.R+=Math.max(...available.map(([j])=>r[base+j]))
    }
  }
  for(const v of variants)if(v.zero!==N){v.C=null;v.R=null}
  return variants
}

// Distinct action paths in the full nine-rule menu. A veto is charged only
// if none of the nine B-gated results equals the parent. No C decline allowed.
export function vetoPaths(data,raw,loss){
  const {b,c,r}=data,rows=[],unreachable=Array(16).fill(0)
  const hist=Array(5).fill(0),first=Array(16).fill(null)
  for(let i=0;i<N;i++){
    const base=25*i
    let paths=[[0,0,0,Z,0]]
    for(let g=0;g<4;g++){
      const visible=raw[g],cache=new Map(),out=[]
      const table=p=>tableFor(visible,base,b,g,cache,p)
      for(const [k,sum,code,p,mask] of paths){
        const menu=new Set(table(p)),veto=!menu.has(p)
        menu.add(p)
        for(const j of menu){
          if(c[g][base+j]<c[g][base+Z])continue
          out.push([k+Number(loss[g][base+j]>0),sum+c[g][base+j],
            code*25+j,j,(veto&&j===p)?mask|(1<<g):mask])
        }
      }
      paths=out
    }
    const hits=new Set(paths.map(x=>x[4]))
    const pop=m=>[1,2,4,8].filter(b=>m&b).length
    hist[Math.min(...Array.from(hits,pop))]++
    for(let m=0;m<16;m++)if(![...hits].some(h=>(h&m)===h)){
      unreachable[m]++
      if(first[m]===null)first[m]=i
    }
    rows.push(paths.map(([k,sum,code,p,mask])=>[k,sum,r[base+p],code,mask]))
  }
  return {rows,analysis:{unreachable,first,hist,minimum:hist.reduce((s,v,i)=>s+v*i,0),
    count:rows.reduce((s,x)=>s+x.length,0)}}
}

export function audit(data,loss,ref,arms,witness){
  const upper=envelope(data,loss,ref),needC=upper.C.target,needR=upper.R.target
  const minSum=needC-upper.bestC.C,m=arms.score[ref.method_order.indexOf("maximin")]
  requireThat(upper.bestC.method==="maximin","mean")
  const records=histories(data,loss),size=records.reduce((s,v)=>s+v.length,0)
  const bound=separate(records,needC,needR,25,7),dual=riskDP(data,loss,2337215,25,7)
  requireThat(dual.value*bound.d===bound.cap&&dual.p*bound.d===bound.n,"second recurrence")
  const {maximum,exceptional,expanded}=restore(data,loss,records,m,minSum)
  const guard=varianceBound(expanded,m,needR,1000,250,93822000,8550)
  const nearby=varianceBound(expanded,m,needR,1000,250,93822000,8551)
  requireThat(!guard.violations&&nearby.violations>0,"variance bound")
  const examples=traceExamples(records,m)
  const basic=checkTrace(examples.simple,data,loss,arms)
  const screened=checkTrace(examples.screened,data,loss,arms)
  requireThat(basic.exposed===bound.lower&&basic.gates.every(v=>v.mean&&v.delta>=0),"mean match")
  requireThat(screened.pass&&screened.exposed===guard.limit+1,"screened match")
  const rules=menuOracle(data,data.raw)
  const {rows,analysis}=vetoPaths(data,data.raw,loss)
  const count=x=>[1,2,4,8].filter(b=>x[4]&b).length
  const picks=rows.map(v=>v.reduce((a,b)=>count(a)<count(b)||count(a)===count(b)&&a[1]>=b[1]?a:b))
  const distribution=[1,2,4,8].map(j=>picks.filter(u=>j&u[4]).length)
  const veto=checkTrace(picks.map(v=>v[3]),data,loss,arms)
  requireThat(veto.pass&&analysis.minimum===picks.reduce((s,v)=>s+count(v),0),"minimum veto")
  requireThat(N-rules[0].zero===analysis.unreachable[0]&&rules[1].zero===N,"rule reachability")
  requireThat(rules[1].C===rows.reduce((s,row)=>s+Math.max(...row.map(x=>x[1])),0)&&
    rules[1].R===rows.reduce((s,row)=>s+Math.max(...row.map(x=>x[2])),0),"rule extrema")
  const streams={train:data.train,assessment:data.assessment,decisions:arms.decisions,witness}
  const summary={streams,arms:arms.stats,small:verifySmall(),rules,analysis,distribution,veto,upper,size,
    minSum,bound,dual,maximum,exceptional,guard,nearby,basic,screened}
  return {summary,examples}
}

export function fullReplay(makeHash,ref,supp){
  const data=replay(makeHash,ref)
  const {loss,witness}=counterexamples(makeHash,supp)
  const arms=controls(data,data.raw,ref,makeHash)
  return audit(data,loss,ref,arms,witness)
}
