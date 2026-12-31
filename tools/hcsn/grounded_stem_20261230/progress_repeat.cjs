"use strict"
// Sensitivity on frozen counts only. No observed text enters this module.
function robust(data,old,L,ops){
  const Q=1n<<32n,S=1n<<96n
  const abs=x=>x<0n?-x:x
  const ensure=(x,m)=>{if(!x)throw Error(m)}
  const eq=(x,y,m)=>ensure(JSON.stringify(x)===JSON.stringify(y),m)
  function rat(a,b){
    ensure(b!==0n,"denominator")
    if(b<0n){a=-a;b=-b}
    let x=abs(a),y=b
    while(y)[x,y]=[y,x%y]
    return [a/x,b/x]
  }
  const cmp=([a,b],[c,d])=>a*d<c*b?-1:a*d===c*b?0:1
  function bounds(r,s=r){
    const D=1000000000000n
    return [Number(D*r[0]/r[1])/1e12,Number((D*s[0]+s[1]-1n)/s[1])/1e12]
  }
  function affine(a,b){
    if(a===0n&&b===0n)return {tie:true}
    if(a*b>0n)return {roots:[]}
    return {roots:[bounds(rat(a,a-b))]}
  }
  // ln((1+u)/(1-u)), u=a/b<=1/3. Each truncated term loses less
  // than one scaled unit. The full remaining tail is below one more.
  function series(a,b){
    ensure(a>=0n&&3n*a<=b,"series domain")
    if(!a)return [0n,0n]
    let p=a,q=b,sum=0n
    for(let i=1n;i<=63n;i+=2n){sum+=2n*S*p/(i*q);p*=a*a;q*=b*b}
    return [sum,sum+33n]
  }
  ensure(18n*S<8n*65n*(3n**65n),"tail")
  const log2=series(1n,3n),cache=new Map()
  function lg(x){
    if(cache.has(x))return cache.get(x)
    ensure(x>0n&&x<=Q,"probability")
    let z=x,e=0n
    while(z<Q){z*=2n;e++}
    const [a,b]=series(z-Q,z+Q),out=[a-e*log2[1],b-e*log2[0]]
    cache.set(x,out);return out
  }
  function evaluate(w,q,p,h){
    let loss=[0n,0n],br=0n,cal=[Array(10).fill(0n),Array(10).fill(0n)]
    for(let i=0;i<32;i++){
      const t=BigInt(w[i][0]),x=BigInt(w[i][1+h])
      const a=BigInt(q[i][h]),b=BigInt(p[i][h])
      cal[0][Number(10n*a/Q)]+=a*t-Q*x
      cal[1][Number(10n*b/Q)]+=b*t-Q*x
      if(!t||a===b)continue
      br+=(a-b)*((a+b)*t-2n*Q*x)
      for(const [u,v,n] of [[a,b,x],[Q-a,Q-b,t-x]]){
        if(!n)continue
        const l=lg(v),r=lg(u)
        loss[0]+=n*(l[0]-r[1]);loss[1]+=n*(l[1]-r[0])
      }
    }
    return {loss,br,cal:cal.flat()}
  }
  function nll(a,b){
    for(const [x,y] of [a,b])ensure(x>0n||y<0n||(x===0n&&y===0n),"unresolved log sign")
    if(!a[0]||!b[0])return affine(a[0],b[0])
    if(a[0]*b[0]>0n)return {roots:[]}
    const r=a.flatMap(x=>b.map(y=>rat(x,x-y))).sort(cmp)
    return {roots:[bounds(r[0],r.at(-1))]}
  }
  function ece(a,b){
    const knots=[[0n,1n],[1n,1n]]
    for(let i=0;i<20;i++)if(a[i]*b[i]<0n)knots.push(rat(a[i],a[i]-b[i]))
    knots.sort(cmp)
    const value=([x,y])=>a.reduce((s,u,i)=>s+(i<10?1n:-1n)*abs((y-x)*u+x*b[i]),0n)
    const zeros=[],flat=[]
    for(let j=0;j<knots.length-1;j++){
      const lo=knots[j],hi=knots[j+1]
      if(!cmp(lo,hi))continue
      const x=value(lo),y=value(hi)
      if(!x&&!y){flat.push([bounds(lo)[0],bounds(hi)[1]]);continue}
      if(!x)zeros.push(lo)
      if(!y)zeros.push(hi)
      if(x*y<0n)zeros.push(rat(hi[0]*x-lo[0]*y,hi[1]*x-lo[1]*y))
    }
    if(knots.every(k=>value(k)===0n))return {tie:true}
    const roots=zeros.filter((z,i)=>i===0||cmp(z,zeros[i-1])).map(z=>bounds(z))
    return flat.length?{roots,flat}:{roots}
  }
  function compare(v,w,q,p){
    return [0,1].map(h=>{
      const a=evaluate(v,q,p,h),b=evaluate(w,q,p,h)
      return {nll:nll(a.loss,b.loss),brier:affine(a.br,b.br),ece:ece(a.cal,b.cal)}
    })
  }

  // Synthetic regression: identical copies of one negative event.
  // ECE has two interior sign changes even when both endpoint signs agree.
  {
    const v=L.blank(),w=L.blank()
    v[0]=[3,2,0];w[0]=[15,2,0];v[1]=w[1]=[2,0,0]
    const q=v.map(()=>[2**29,2**29]),p=q.slice()
    p[0]=[2**30,2**29]
    const trial=compare(v,w,q,p)[0]
    eq(trial.brier.roots,[bounds([23n,36n])],"single-copy Brier")
    eq(trial.ece.roots,[bounds([1n,12n]),bounds([19n,36n])],"two ECE roots")
    const n=(2*Math.log(2)/Math.log(7/6)-1)/12,[l,u]=trial.nll.roots[0]
    ensure(n>l&&n<u,"single-copy log loss")
    const observed=[]
    for(let k=0;k<=12;k++){
      v[0]=[3+k,2,0]
      observed.push(Math.sign(L.measure(q,v)[0].ece-L.measure(p,v)[0].ece))
    }
    eq(observed,[-1,0,1,1,1,1,1,-1,-1,-1,-1,-1,-1],"ECE signs")
  }

  // Independent weights on individual duplicate events in [0,1] are
  // a relaxation of arbitrary reweighting of whole duplicate dialogues.
  function box(v,w,q,p,h){
    const a=evaluate(v,q,p,h)
    const low=a.cal.slice(),high=a.cal.slice(),terms=[]
    const same=Array.from({length:10},(_,j)=>a.cal[j]===a.cal[j+10])
    const gain=[[0n,0n],[0n,0n]],loss=[[0n,0n],[0n,0n]]
    for(let i=0;i<32;i++){
      const x=BigInt(q[i][h]),y=BigInt(p[i][h])
      const n=BigInt(w[i][0]-v[i][0]),k=BigInt(w[i][h+1]-v[i][h+1])
      for(const [t,u] of [[k,Q],[n-k,0n]]){
        if(!t)continue
        const j=Number(10n*x/Q),l=Number(10n*y/Q)+10
        const c=x-u,d=y-u
        terms.push({j,l,c,d,t})
        if(x!==y)same[j]=same[l-10]=false
        for(const [ix,r] of [[j,c],[l,d]])(r<0n?low:high)[ix]+=r*t
        if(x===y)continue
        const f=lg(abs(d)),g=lg(abs(c)),b=c*c-d*d
        const z=[f[0]-g[1],f[1]-g[0]]
        ensure(z[0]*z[1]>0n,"event log sign")
        for(let r=0;r<=1;r++){
          ;(z[0]>0n?gain:loss)[0][r]+=z[r]*t
          ;(b>0n?gain:loss)[1][r]+=b*t
        }
      }
    }
    const sign=([l,u])=>u<0n?"-":l>0n?"+":l===0n&&u===0n?"=":"?"
    const add=(a,b)=>a.map((x,i)=>x+b[i])
    function linear(base,j){
      const s=sign(base),lower=add(base,loss[j]),upper=add(base,gain[j])
      ensure(s!=="?","base interval")
      const status=sign([lower[0],upper[1]])
      if(status!=="?"||s==="=")return {status}
      const first=nll(base,s==="-"?upper:lower)
      return {status,first:first.roots[0]}
    }
    let lower=0n,upper=0n
    const mult=[]
    for(let i=0;i<20;i++){
      const f=i<10?1n:-1n
      let m=0n
      if(!same[i%10]){
        if(low[i]>=0n)m=f
        else if(high[i]<=0n)m=-f
        else{
          const span=-low[i]>high[i]?-low[i]:high[i]
          if(f>0n)upper+=span;else lower-=span
        }
      }
      mult.push(m)
      lower+=m*a.cal[i];upper+=m*a.cal[i]
    }
    for(const {j,l,c,d,t} of terms){
      const increment=(mult[j]*c+mult[l]*d)*t
      if(increment>0n)upper+=increment;else lower+=increment
    }
    const nl=linear(a.loss,0),br=linear([a.br,a.br],1)
    // A nonzero certified sign also has margin >1e-12 in the mean,
    // sufficient for ideal rounding of each score to twelve decimals.
    const n=w.reduce((s,r)=>s+BigInt(r[0]),0n)
    function margin(l,u,scale){
      const m=u<0n?-u:l
      if(m>0n)ensure(m*1000000000000n>n*scale,"tiny gap")
    }
    margin(a.loss[0]+loss[0][0],a.loss[1]+gain[0][1],S)
    margin(a.br+loss[1][0],a.br+gain[1][1],Q*Q)
    margin(lower,upper,Q)
    return {status:nl.status+br.status+sign([lower,upper]),
      ...(nl.first?{nll:nl.first}:{}),...(br.first?{brier:br.first}:{})}
  }

  const result={}
  const lines=t=>t.reduce((z,r)=>z+r[0],0)
  const fields=["nll","brier","ece"]
  const change=(a,b)=>a.map((x,h)=>fields.map(f=>x[f]>b[h][f]?"+":x[f]<b[h][f]?"-":"=").join(""))
  for(const [key,d] of Object.entries(data)){
    result[key]=[]
    const anchor=L.table(d.initial)
    const previous={rollback:d.initial,root:d.initial}
    for(let j=0;j<3;j++){
      const t=d.windows[j]
      const R=t.classes.reduce((s,c)=>s+(c.copies-(c.prior?0:1))*c.groups,0)
      const repeats=t.classes.reduce((s,c)=>s+(c.copies-1)*c.groups,0)
      const known=R-repeats
      ensure(t.classes.reduce((s,c)=>s+c.groups*c.copies,0)===512,"size")
      L.verify(t.distinct);L.verify(t.full)
      L.verify(t.full.map((row,i)=>row.map((x,j)=>x-t.distinct[i][j])))
      const out={from:t.from,known,repeats,distinctEvents:lines(t.distinct),addedEvents:lines(t.full)-lines(t.distinct)}
      for(const mode of ["rollback","root"]){
        const row=old[key].modes[mode][j],{mask,rate}=row.decision
        eq(row.from,t.from,"window");eq(row.excluded,R,"excluded")
        const parent=t[mode]
        eq(parent,previous[mode],"state")
        const f=L.merge(parent,t.train,rate)
        const candidate=parent.map((r,i)=>mask&(1<<(i>>2))?f[i]:r)
        const q=L.table(candidate),p=L.table(parent)
        const valid=L.measure(q,t.valid)
        eq(valid,row.decision.scores,"validation")
        eq(ops.keep(L.measure(q,d.initial),L.measure(anchor,d.initial)),row.retention,"protected")
        const vsParent=compare(t.distinct,t.full,q,p)
        const vsAnchor=compare(t.distinct,t.full,q,anchor)
        const changes=[]
        let prior=null
        for(let k=0;k<=R;k++){
          // k is the equivalent mass restored by equal weighting of every duplicate.
          // Intermediate scaled counts are for scoring only, never an edit.
          const v=!k?t.distinct:k===R?t.full:
            t.distinct.map((r,i)=>r.map((x,j)=>(R-k)*x+k*t.full[i][j]))
          const after=L.measure(q,v),current=L.measure(p,v),base=L.measure(anchor,v)
          const gate=ops.wins(after,current)&&ops.wins(after,base)&&row.retention
          const reversal=after.some((x,h)=>x.nll>current[h].nll||x.brier>current[h].brier)
          for(const z of [...(!k?[row.b]:[]),...(k===R?[row.a]:[])]){
            eq(after,z.after,"after");eq(current,z.current,"current");eq(base,z.anchor,"anchor")
            eq(gate,z.gate&&row.retention,"endpoint gate")
          }
          if(k===R)eq(reversal,row.reversal,"reversal")
          const state={parent:change(after,current),anchor:change(after,base),gate,reversal}
          if(JSON.stringify(state)!==prior)changes.push({k,...state})
          prior=JSON.stringify(state)
        }
        eq(changes[0].gate&&changes.at(-1).gate,row.pass,"combined")
        const envelope=[p,anchor].map(r=>[0,1].map(h=>box(t.distinct,t.full,q,r,h)))
        for(const z of changes)for(const [b,ref] of [z.parent,z.anchor].entries())for(let h=0;h<2;h++)
          ensure([...envelope[b][h].status].every((s,i)=>s==="?"||s===ref[h][i]),"envelope")
        const signs=envelope.flat().map(z=>z.status)
        const succeeds=r=>r[0]==="-"&&r[1]==="-"&&["-","="].includes(r[2])
        const fails=r=>[r[0],r[1]].some(s=>["=","+"].includes(s))||r[2]==="+"
        const definite=(!row.retention||signs.some(fails))?false:signs.every(succeeds)?true:null
        const a=signs.slice(0,2).map(s=>s.slice(0,2)).join("")
        const adverse=a.includes("+")?true:a.includes("?")?null:false
        if(definite!==null)ensure(changes.every(z=>z.gate===definite),"uniform gate")
        if(adverse!==null)ensure(changes.every(z=>z.reversal===adverse),"uniform reversal")
        out[mode]={mask,vsParent,vsAnchor,envelope,definite,adverse,changes}
        if(key==="fastfood"&&j===2&&mode==="rollback"){
          // Post-hoc localization of the first loss of guaranteed success.
          // Check ECE and all other coordinates beyond the limiting root.
          eq(parent,d.initial,"fastfood baseline")
          const v=t.distinct.map(r=>r.map(x=>1000*x))
          const bounded=m=>{
            const w=v.map((r,i)=>r.map((x,k)=>x+m*(t.full[i][k]-t.distinct[i][k])))
            return [0,1].map(h=>box(v,w,q,p,h).status)
          }
          const below=bounded(25),above=bounded(26)
          eq(below,["---","---"],"box below")
          eq(above,["-?-","---"],"box above")
          const cap=envelope[0][0].brier
          ensure(cap[0]>.025&&cap[1]<.026,"cap")
          out[mode].independentEventCap={below,cap,above}
        }
        if(mode==="root"||row.pass)previous[mode]=candidate
      }
      result[key].push(out)
    }
  }
  return result
}
if(typeof module!=="undefined")module.exports=robust
if(typeof require!=="undefined"&&require.main===module){
  const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto")
  function read(file,digest){
    const z=fs.readFileSync(path.join(__dirname,file))
    if(crypto.createHash("sha256").update(z).digest("hex")!==digest)throw Error("mismatch "+file)
    return JSON.parse(z)
  }
  const P=require("./lifetime_model.cjs")()
  const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch)
  const ops=require("./progress_select.cjs")(L)
  const data=read("progress_select_counts.json","c0d732de6779149116c4cb12b22f6df27bda668342b24675ace059c8215f5da9")
  const old=read("progress_select_first.json","5a4cb236d33fd943a4358ec7168ffc9ab6b2a34eab192f2178f88966af97408c")
  console.log(JSON.stringify(robust(data,old,L,ops)))
}
