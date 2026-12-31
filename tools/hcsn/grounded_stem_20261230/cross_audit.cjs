'use strict'
// Frozen CrossWOZ aggregate audit. No raw messages, labels per dialogue or device.
const a=require('node:assert/strict'),fs=require('node:fs')
const sha=s=>require('node:crypto').createHash('sha256').update(s).digest('hex')
const read=n=>fs.readFileSync(__dirname+'/'+n,'utf8')
const parse=k=>JSON.parse(read('cross_'+k+'.json'))
const enc=x=>JSON.stringify(x)+'\n'
const locked={
  "cross_gate": "b59dacfc39064f6753123520a05319e83b53ad05a860a03aafdc7f4d32bdfb4d",
  "cross_source": "6dc3e12553ef2d621f77265fce65e097b9238be5bb3a1b9f9e4489e32a6430d2",
  "cross_fit": "35c22f643a165739913a27d57429643a75f2477ec5c6c2cbae52f2090f769dab",
  "cross_review": "778b164f1b180c6f6b973af5fadbe5d379e03863b4ebea0d1d4dac9a7053b526",
  "cross_score": "5eca48631dda1d3d9a5635094d80aa12c4fc2cee850b021579567ba1a244c414"
}
const Q=4294967296,q=4294967296n,abs=x=>x<0n?-x:x
const ids=Array.from({length:64},(_,i)=>i)
const pair=f=>[f(0),f(1)]
const bin=v=>Number(10n*BigInt(v)/q)
const refs=['fixed8','carry','adaptive']
const clip=u=>Math.max(1,Math.min(Q-1,u))
const sum=(v,f)=>v.reduce((s,x)=>s+f(x),0)
function integrity(){
  const checked=new Set()
  for(const [k,seal] of Object.entries(locked)){
    const raw=read(k+'.sha256')
    a.equal(sha(raw),seal)
    for(const line of raw.trimEnd().split('\n')){
      const [h,n]=line.split('  ')
      a(/^[a-z0-9_.]+$/.test(n));a.equal(sha(read(n)),h,n)
      checked.add(n)
    }
  }
  for(const [src,out] of [['train','fit'],['dev','review'],['test','score']]){
    const receipt=parse(out+'_receipt'),data=parse(src)
    a.equal(receipt.stage,src);a.equal(receipt.exit,0)
    a.equal(receipt.archive,data.metadata.sha256)
    a.deepEqual(receipt.meta,data.metadata)
    for(const [k,line] of [[src,receipt.input],[out,receipt.output]]){
      const name='cross_'+k+'.json',raw=read(name)
      a.deepEqual([name,Buffer.byteLength(raw),sha(raw)],line)
    }
    const rows=src==='test'?[data.test]:data[src]
    a.equal(data.metadata.ref,'df82c9fdff91b9b130f2d6b89110d3870ba6260e')
    a.equal(data.metadata.turns,{train:84692,dev:8458,test:8476}[src])
    a.deepEqual(data.metadata.duplicates,rows.map(()=>0))
    for(const t of rows){
      a.deepEqual(t.full,t.distinct)
      a.equal(t.positions,sum(t.full,r=>r[0]))
      a.equal(t.full.length,64)
      for(const [n,x,y] of t.full)a(n>=x&&x>=y&&y>=0)
    }
  }
  const original=require('./cross_gate.cjs')
  const fit=enc(original.fit(read('cross_train.json')))
  a.equal(fit,read('cross_fit.json'))
  const review=enc(original.review(fit,sha(fit),()=>read('cross_dev.json')))
  a.equal(review,read('cross_review.json'))
  const score=enc(original.score(review,sha(review),()=>read('cross_test.json')))
  a.equal(score,read('cross_score.json'))
  let opened=false,refused=false
  try{original.score(review,sha(score),()=>{opened=true;return read('cross_test.json')})}
  catch(e){refused=true}
  a(refused&&!opened)
  return {manifests:Object.keys(locked).length,uniqueFiles:checked.size,
    fit:sha(fit),review:sha(review),score:sha(score),wrongScoreSealRefused:refused}
}
// Rebuild carry, fixed8 and all adaptive corrections from historical counts.
function origin(state){
  const prior=[[10,11,3,8,5,9,1,4],[6,8,1,4,2,5,1,2]]
  const total=(i,span,h)=>BigInt(sum(state.slice(i-i%span,i-i%span+span),r=>r[h]))
  const parent=ids.map(i=>pair(h=>{
    const n=total(i,8,0),m=total(i,2,0),k=BigInt(prior[h][i>>3])
    const top=32n*k+24n*total(i,8,h+1)+(n+16n)*total(i,2,h+1)
    return clip(Number(q*top/((n+16n)*(m+24n))))
  }))
  const fixed8=ids.map(i=>pair(h=>clip(Number((8n*BigInt(parent[i][h])+
    q*BigInt(state[i][h+1]))/(8n+BigInt(state[i][0]))))))
  return {fixed8,parent}
}
function restore(fit,train){
  const R=[0,1].map(()=>pair(()=>Array.from({length:10},()=>({n:0,r:0}))))
  const state=ids.map(()=>[0,0,0])
  for(const [j,w] of train.entries()){
    if(j>1){
      const P=origin(state).fixed8
      a.equal(sha(enc(P)),fit.prefixDigests[j-2])
      for(const i of ids)for(const h of [0,1]){
        const p=P[i][h],n=w.full[i][0],r=R[Number(j>=5)][h][bin(p)]
        r.n+=n;r.r+=Q*w.full[i][h+1]-n*p
      }
    }
    for(const i of ids)for(let h=0;h<3;h++)state[i][h]+=w.full[i][h]
  }
  a.deepEqual(R,fit.bins)
  const {fixed8,parent}=origin(state)
  a.deepEqual(parent,fit.forecasts.carry);a.deepEqual(fixed8,fit.forecasts.fixed8)
  const flags={}
  for(const model of ['pooled','proposal']){
    const D=pair(h=>R[0][h].map((r,b)=>{
      const t=R[1][h][b],v=Math.trunc(r.r/(64+r.n)),w=Math.trunc(t.r/(64+t.n))
      const u=model==='pooled'?Math.trunc((r.r+t.r)/(128+r.n+t.n)):
        Math.sign(v)===Math.sign(w)?Math.sign(v)*Math.min(Math.abs(v),Math.abs(w)):0
      return Math.max(-Q/32,Math.min(Q/32,u))||0
    }))
    const f=fit.corrections[model]
    a.deepEqual(D,f.D)
    flags[model]=ids.map(i=>{
      const old=fixed8[i],raw=old.map((p,h)=>p+(state[i][0]?D[h][bin(p)]:0))
      const adjusted=raw.map(clip),pool=adjusted[1]>adjusted[0]
      const result=pool?pair(()=>Math.floor((adjusted[0]+adjusted[1])/2)):adjusted
      a.deepEqual(result,fit.forecasts[model][i])
      return {clipped:raw.map((v,h)=>v!==adjusted[h]),projected:pool}
    })
    a.equal(sum(flags[model],x=>x.clipped.filter(Boolean).length),f.clipped)
    a.equal(flags[model].filter(x=>x.projected).length,f.projected)
  }
  return {flags,state}
}

// Enclosure of -ln(m/Q) using integer floors and the tail of 2 atanh(t).
const scale=10n**30n,unit=scale/1000000000n,cache=new Map()
function series(x,y){
  a(0n<=x&&3n*x<=y)
  let t=x,d=y,lo=0n
  for(let j=1n;j<97n;j+=2n){
    lo+=2n*scale*t/(j*d)
    t*=x*x;d*=y*y
  }
  return [lo,lo+49n+2n*scale*t*y*y/(97n*d*(y*y-x*x))]
}
const ln2=series(1n,3n)
function cost(m){
  if(cache.has(m))return cache.get(m)
  a(m>0&&m<Q&&Number.isSafeInteger(m))
  let w=BigInt(m),k=0n
  while(w*2n<=q){w*=2n;k++}
  const c=series(q-w,q+w).map((v,i)=>v+k*ln2[i])
  cache.set(m,c)
  return c
}
const zero=()=>[0n,0n]
const plus=(u,v)=>[u[0]+v[0],u[1]+v[1]]
const diff=(u,v)=>[u[0]-v[1],u[1]-v[0]]
const times=(u,n)=>u.map(x=>x*BigInt(n))
function nano([l,r]){
  const round=x=>x>=0n?(x+unit/2n)/unit:-((-x+unit/2n)/unit)
  a.equal(round(l),round(r),'rounding undecided')
  a(Number.isSafeInteger(Number(round(l))))
  return Number(round(l))
}
function metric(T,P,h){
  const residual=Array(10).fill(0n)
  let b=0n,err=0n,L=1n,nll=zero()
  for(const i of ids){
    const p=P[i][h],r=BigInt(p),row=T[i]
    for(const [j,count] of [row[0]-row[1],row[1]-row[2],row[2]].entries()){
      const pos=j>h,n=BigInt(count),m=pos?p:Q-p
      const d=pos?r-q:r
      b+=n*d*d
      if(pos!==(p>=Q/2))err+=n
      const idx=[1,2,3,4,5,6,7,8,9].filter(j=>r>=(q*BigInt(j)+9n)/10n).length
      residual[idx]+=d*n
      L*=BigInt(m)**n;nll=plus(nll,times(cost(m),count))
    }
  }
  const e=residual.reduce((s,v)=>s+abs(v),0n)
  return {residual,L,nll,b,e,err}
}
function verifyScores(T,P,s,count){
  const tables={}
  for(const k of Object.keys(s.scores)){
    tables[k]=pair(h=>{
      const m=metric(T,P[k],h),r=s.scores[k][h]
      const exact=nano(m.nll)/1e9
      if(exact!==r[0])count.rounding.push([k,h,r[0],exact])
      a.deepEqual(r.slice(1),[Number(m.b)/2**64,Number(m.e)/Q,Number(m.err),String(m.b)])
      count.metrics++
      return m
    })
  }
  for(const k of Object.keys(tables))for(const t of refs)for(const h of [0,1]){
    const m=tables[k][h],u=tables[t][h]
    const reported=s.scores[k][h][0]<s.scores[t][h][0],exact=m.L>u.L
    a.deepEqual([reported&&exact,m.b<u.b,m.e<=u.e,m.err<=u.err,reported,exact,m.L===u.L],
      s.checks[k][t][h])
    count.checks++
  }
  return tables
}
function analyzeGate(dev,review,test,score){
  const count={metrics:0,checks:0,rounding:[],mixtures:0}
  const P=review.forecasts
  for(const field of ['full','distinct']){
    const block=review.audit[field]
    const tables=dev.map((w,j)=>verifyScores(w[field],P,block.endpoints[j],count))
    let pass=true
    for(const t of refs)for(const h of [0,1]){
      const b=tables.map(T=>T[t][h].residual),u=tables.map(T=>T.proposal[h].residual)
      const at=(r,v,w)=>r[0].reduce((s,x,i)=>s+abs(x*v+r[1][i]*w),0n)
      const weights=block.envelopes[t][h].checks
      a.equal(weights.length,2+b[0].filter((x,i)=>x*b[1][i]<0n).length)
      for(const j of b[0].keys())if(b[0][j]*b[1][j]<0n)
        a(weights.some(([v,w])=>BigInt(v)*b[0][j]+BigInt(w)*b[1][j]===0n))
      let safe=true
      for(const row of weights){
        const [v,w,d]=row.map(BigInt)
        a.equal(at(u,v,w)-at(b,v,w),d)
        if(d>0n)safe=false
        count.mixtures++
      }
      a.equal(safe,block.envelopes[t][h].pass)
      if(t!=='adaptive'&&(!safe||block.endpoints.some(e=>!e.checks.proposal[t][h].slice(0,4).every(Boolean))))pass=false
    }
    a.equal(block.pass,pass);a(!pass)
    verifyScores(test[field],P,score.panels[field],count)
  }
  a(!review.accepted&&!score.accepted&&!score.passed)
  a.deepEqual(P.U,P.fixed8)
  return count
}

// Signed differences relative to fixed8. Each outcome contributes ln(old/new).
function decomposition(T,A,P,h,flags){
  const cells=ids.map(i=>{
    const n=T[i][0],x=T[i][h+1],old=A[i][h],v=P[i][h]
    const positive=times(diff(cost(v),cost(old)),x)
    const negative=times(diff(cost(Q-v),cost(Q-old)),n-x)
    return {i,n,x,old,v,clipped:flags[i].clipped[h],projected:flags[i].projected,
      tail100:100*Math.min(old,Q-old)<=Q,tail1000:1000*Math.min(old,Q-old)<=Q,
      positive,negative,loss:plus(positive,negative)}
  })
  const group=f=>{
    const rows=cells.filter(f)
    const total=k=>nano(rows.reduce((p,r)=>plus(p,r[k]),zero()))
    return {addresses:rows.length,positions:sum(rows,c=>c.n),positive:total('positive'),
      negative:total('negative'),nanoNLL:total('loss')}
  }
  const select=c=>[c.i,c.n,c.x,c.old,c.v,nano(c.positive),nano(c.negative),nano(c.loss)]
  const ordered=cells.filter(c=>c.n&&c.old!==c.v).sort((x,y)=>nano(y.loss)-nano(x.loss)||x.i-y.i)
  const all=group(()=>true)
  a.equal(all.nanoNLL,nano(diff(metric(T,P,h).nll,metric(T,A,h).nll)))
  return {all,clip:group(c=>c.clipped),noClip:group(c=>!c.clipped),
    projected:group(c=>c.projected),onePercent:group(c=>c.tail100),onePerThousand:group(c=>c.tail1000),
    costly:ordered.slice(0,3).map(select),beneficial:ordered.slice(-3).reverse().map(select),
    excludingLargest:group(c=>c.i!==ordered[0].i),
    excludingTwo:group(c=>c.i!==ordered[0].i&&c.i!==ordered[1].i)}
}
// Sensitivity in the aggregate outcome space only. Each event lies in one
// of the states 0=neither, 1=near only, 2=both, preserving far <= near.
function flips(T,A,P){
  const baseline=pair(h=>diff(metric(T,P,h).nll,metric(T,A,h).nll))
  const changes=[]
  for(const i of ids){
    const [n,x,y]=T[i]
    for(const [j,c] of [n-x,x-y,y].entries())if(c>0){
      for(const k of [0,1,2])if(k!==j){
        const delta=pair(h=>{
          const d=t=>t>h?diff(cost(P[i][h]),cost(A[i][h])):diff(cost(Q-P[i][h]),cost(Q-A[i][h]))
          return diff(d(k),d(j))
        })
        changes.push({i,j,k,delta})
      }
    }
  }
  const single=changes.map(({i,j,k,delta})=>[i,j,k,...pair(h=>nano(plus(baseline[h],delta[h])))])
  const near=single.filter(r=>r[3]<0),far=single.filter(r=>r[4]<0)
  a(!single.some(r=>r[3]<=0&&r[4]<=0));a(near.length&&far.length)
  const first=changes.find(r=>r.i===2&&r.j===0&&r.k===1)
  const second=changes.find(r=>r.i===55&&r.j===1&&r.k===2)
  const both=pair(h=>nano(plus(baseline[h],plus(first.delta[h],second.delta[h]))))
  a(both.every(n=>n<0))
  return {oneEditTypes:single.length,near,far,pair:[[2,0,1],[55,1,2]],pairedNano:both}
}
function protect(A,P){
  // Diagnostic only. Simultaneous two-sided Bernoulli mass ratio guard.
  return A.map((r,i)=>{
    const v=r.map((p,h)=>{
      const d=Math.floor(Math.min(p,Q-p)/8)
      const u=Math.min(p+d,Math.max(p-d,P[i][h]))
      a(8*Math.abs(u-p)<=Math.min(p,Q-p))
      return u
    })
    a(v[1]<=v[0])
    return v
  })
}
function compare(T,A,U,h){
  const base=metric(T,A,h),next=metric(T,U,h)
  return [nano(diff(next.nll,base.nll)),String(next.b-base.b),
    String(next.e-base.e),Number(next.err-base.err)]
}
function checkSmall(){
  let cases=0
  // Nested, ordered Q=32 toy forecasts on all strictly interior pairs.
  const L=32
  for(let x=1;x<L;x++)for(let y=1;y<=x;y++)for(let u=1;u<L;u++)for(let v=1;v<=u;v++){
    const edit=(p,s)=>{
      const d=Math.floor(Math.min(p,L-p)/8)
      const z=Math.min(p+d,Math.max(p-d,s))
      a(8*z>=7*p&&8*(L-z)>=7*(L-p)&&8*z<=9*p&&8*(L-z)<=9*(L-p))
      return z
    }
    a(edit(x,u)>=edit(y,v))
    cases++
  }
  return cases
}

function run(){
  const seals=integrity(),fit=parse('fit'),review=parse('review'),score=parse('score')
  const train=parse('train').train,dev=parse('dev').dev,test=parse('test').test
  const {flags,state}=restore(fit,train)
  const numerical=analyzeGate(dev,review,test,score)
  const F=fit.forecasts,A=F.fixed8,T=test.full
  const subsets=[...dev.map(w=>w.full),T]
  const evidence={}
  for(const model of ['proposal','pooled']){
    const P=F[model],protectedP=protect(A,P)
    evidence[model]={test:pair(h=>decomposition(T,A,P,h,flags[model])),
      original:subsets.map(t=>pair(h=>compare(t,A,P,h))),
      guarded:subsets.map(t=>pair(h=>compare(t,A,protectedP,h)))}
  }
  const selected=[2,53,55].map(i=>[i,state[i],...subsets.map(t=>t[i])])
  return {postHoc:true,seals,numerical,evidence,selected,tailSensitivity:flips(T,A,F.proposal),
    syntheticNestedCases:checkSmall()}
}
module.exports={run}
if(require.main===module)console.log(JSON.stringify(run()))
