'use strict'
// Post-hoc support simulation only. Never substitutes a label-derived answer for a model proposal.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const W=require('./sail_event_weights.json').weights
const controls=require('./sail_event_replay.json')
const oldPins={jelly:'00638dad93deede6304d206ba5527f8fa0a204aa56698cd5f08f9e58dbe90d23',
 l:'1c964a39f302bb6337da1913b433f326fbd9966e5b9927eae783221a14d241c1',
 grid:'be1c0d7088f5f6c2bdb5c1419590e2caff173b5f0f0f1a5b7101f500917fa65b'}
const stamp=t=>crypto.createHash('sha256').update(t).digest('hex')
const flip=x=>x.split('').reverse().join('')
const sum=v=>v.reduce((a,b)=>a+b,0)
function matrix(x,y){
  const T=[Array.from({length:x.length+1},(_,i)=>i)]
  for(const c of y){
    const prev=T.at(-1),next=[prev[0]+1]
    for(let i=0;i<x.length;i++)next.push(Math.min(1+next[i],1+prev[i+1],prev[i]+Number(x[i]!==c)))
    T.push(next)
  }
  return T
}
const dist=(x,y)=>matrix(x,y).at(-1).at(-1)
// exact = sharp supremum for an unrestricted continuation.
// equal = certified upper bound conditional on the total true length equalling the proposal length.
// direction = bound using only a one-sided comparison with the proposal length.
function support(x,y){
  const n=x.length,m=y.length,F=matrix(x,y),R=matrix(flip(x),flip(y))
  const all=[]
  for(const [reverse,A,B] of [[false,F,R],[true,R,F]]){
    let last=n+m
    for(let k=0;k<=m;k++){
      const tail=m-k
      let exact=-Infinity,equal=-Infinity,direction=-Infinity
      for(let i=0;i<=n;i++){
        const old=n-i,s=B[tail][old],cost=A[k][i]
        const envelope=n>m?tail-Math.max(0,old-tail):old
        exact=Math.max(exact,s-cost)
        equal=Math.max(equal,Math.min(s,tail-Math.abs(old-tail))-cost)
        direction=Math.max(direction,Math.min(s,envelope)-cost)
      }
      a(equal<=direction&&direction<=exact&&exact<=last)
      if(k===m)a.equal(exact,n-m)
      last=exact
      all.push({reverse,k,exact,equal,direction})
    }
  }
  return all.sort((u,v)=>u.k-v.k||Number(u.reverse)-Number(v.reverse))
}
// Compute queries from x,y only. This is not the reply function.
// The requested prefix/suffix is strictly shorter than y. A length-only check has k=0.
function query(x,y,type,cap=8,all=support(x,y)){
  if(x===y)return null
  a(['equal','exact','direction'].includes(type)&&Number.isSafeInteger(cap)&&cap>=0)
  const match=all.find(v=>v.k<y.length&&v.k<=cap&&v[type]<=0)
  if(!match)return null
  const {reverse,k}=match
  return {type,reverse,k,part:(reverse?flip(y):y).slice(0,k),n:x.length,m:y.length,bound:match[type]}
}
function oracle(q,g){
  const len=q.type==='equal'?g.length===q.m:
    q.type==='direction'?(q.n>q.m?g.length<=q.m:g.length>=q.m):true
  return len&&(q.reverse?flip(g):g).startsWith(q.part)
}
function choose(x,y,read,mode='exact',cap=8){
  const q=query(x,y,mode,cap)
  return q&&read(q)===true?y:x
}
function first(x,y){
  if(x===y)return -1
  let j=0
  while(x[j]===y[j])j++
  return j
}
function feedbackTests(){
  const words=['']
  for(let n=0;n<4;n++)for(const p of words.filter(s=>s.length===n))
    for(const t of 'LR')words.push(p+t)
  const short=words.filter(s=>s.length<=3)
  let rows=0,pairs=0,tests=0
  for(const x of short)for(const y of short){
    pairs++
    const all=support(x,y)
    for(const {reverse,k,exact,equal,direction} of all){
      const p=(reverse?flip(y):y).slice(0,k)
      let seen=-Infinity
      rows++
      for(const t of words){
        const g=reverse?flip(p+t):p+t
        const diff=dist(y,g)-dist(x,g)
        seen=Math.max(seen,diff)
        if(g.length===y.length)a(diff<=equal)
        if(x.length>y.length?g.length<=y.length:g.length>=y.length)a(diff<=direction)
        tests++
      }
      a.equal(seen,exact)
    }
  }
  // One correct bit can preserve exactness and yet worsen Levenshtein distance.
  const x='LR',y='RLR',g='R'
  a.equal(first(x,y),0);a.equal(g[0],y[0])
  a.equal(dist(y,g)-dist(x,g),1)
  // The fixed-length cap is not always tight.
  const r=support('LL','L')[0]
  a.equal(r.equal,0)
  a.equal(Math.max(...['F','L','R'].map(v=>dist('L',v)-dist('LL',v))),-1)
  // A repeated, correlated error defeats triple agreement.
  a.equal(choose('LL','RR',()=>false),'LL')
  a.equal(choose('LL','RR',()=>true,'equal',1),'RR')
  return {pairs,rows,tests,firstCounterexample:{x,y,g},conservativeGap:1}
}
// Fault model: replace one of the 128 nibbles by any other valid value.
function play(start,events,patch){
  let q=start,out=''
  for(const e of events){
    q=patch&&patch[0]===e&&patch[1]===q?patch[2]:W[e][q]
    out+=q===0?'.':q===1?'!':q===14?'L':q===15?'R':'F'
    if(q<=1||q>=14)break
  }
  return out
}
function faults(logs){
  const used=new Map()
  for(const [start,events] of logs){
    let q=start
    for(const e of events){
      const k=e*16+q
      if(!used.has(k))used.set(k,new Map())
      used.get(k).set(start+':'+events.join(''),[start,events])
      q=W[e][q]
    }
  }
  const buckets=[0,0,0,0,0]
  let inert=0,exposed=0,observed=0
  for(let e=0;e<8;e++)for(let q=0;q<16;q++)for(let to=0;to<16;to++){
    if(to===W[e][q])continue
    if(q<=1||q>=14){inert++;continue}
    const patch=[e,q,to],stream=[e,7,7,7,7]
    const z=play(q,stream),w=play(q,stream,patch)
    const j=first(z,w)
    a(j>=0&&j<5);buckets[j]++
    const selected=used.get(16*e+q)
    if(!selected)continue
    exposed++
    if([...selected.values()].some(([s,r])=>play(s,r)!==play(s,r,patch)))observed++
  }
  a.equal(sum(buckets),1440);a.equal(inert,480)
  a.equal(exposed,used.size*15);a.equal(observed,exposed)
  return {logs:logs.length,used:used.size,unseenActiveSlots:96-used.size,
          observableByChosenLogs:observed,undetectedActive:1440-observed,
          firstDifference:buckets,inert,alternatives:inert+sum(buckets)}
}

function planPair(x,y,ablations){
  const all=support(x,y),j=first(x,y),cost=dist(x,y)
  a(j>=0)
  const modes={all:{forced:true},blind:{forced:ablations.every(z=>z[j]===y[j])},
    symbol:{at:j},symbol2:cost<=2?{at:j}:null}
  for(const type of ['exact','equal','direction'])for(const cap of [0,1,2,4,8])
    modes[type+cap]=query(x,y,type,cap,all)
  modes.equal8cost2=cost<=2?modes.equal8:null
  modes.blindEqual8={forced:!!modes.equal8&&ablations.every(v=>oracle(modes.equal8,v))}
  modes.blindEqual8cost2={forced:cost<=2&&modes.blindEqual8.forced}
  // Scores the lower bound on changes to recover every literal y-only win.
  // The label itself is not a legitimate deployment witness.
  modes.hindsight={hindsight:true}
  return {modes,cost}
}
function summarize(rows){
  const out={}
  for(const c of rows){
    const {x,y,g,plan}=c
    const win=Number(g.length>0&&y===g),loss=Number(g.length>0&&x===g)
    const diff=dist(y,g)-dist(x,g)
    a(Math.abs(diff)<=plan.cost)
    for(const [mode,q] of Object.entries(plan.modes)){
      const z=out[mode]??={asks:0,matchedSymbolsRequested:0,lengthTests:0,changes:0,wins:0,losses:0,
        cost:0,distanceChange:0,closer:0,worse:0,saved:0,flips:[]}
      if(!q)continue
      let take
      if(q.hindsight)take=!!win
      else if('forced' in q)take=q.forced
      else{
        z.asks++
        if('at' in q){
          take=g[q.at]===y[q.at]
          z.matchedSymbolsRequested++
          if(take)a(x!==g)
        }else{
          take=oracle(q,g)
          z.matchedSymbolsRequested+=q.k
          z.lengthTests+=Number(q.type!=='exact')
          if(take)a(diff<=q.bound&&q.bound<=0&&x!==g)
        }
        // Any adversarial bit inversion switches this choice. Worst costs
        // and worst exactness need not be attained by the same subset.
        z.flips.push([diff*(take?-1:1),(win-loss)*(take?1:-1)])
      }
      if(take){
        z.changes++;z.wins+=win;z.losses+=loss;z.cost+=plan.cost
        z.distanceChange+=diff;z.closer+=Number(diff<0);z.worse+=Number(diff>0)
        if(q.type)z.saved-=q.bound
      }
    }
  }
  for(const z of Object.values(out)){
    if(z.asks){
      z.adversarial=[]
      for(const k of [1,3,10]){
        const top=j=>sum(z.flips.map(v=>Math.max(v[j],0)).sort((a,b)=>b-a).slice(0,k))
        z.adversarial.push({k,netFloor:z.wins-z.losses-top(1),distanceCeiling:z.distanceChange+top(0)})
      }
    }
    delete z.flips
  }
  return out
}
function run(triples){
  const splits={},allLogs=[],allPairs=[]
  for(const [ref,old,trial] of triples){
    const name=ref.source.name
    a(oldPins[name]&&!Object.hasOwn(splits,name))
    a.equal(old.input,ref.input);a.equal(trial.input,old.input)
    a.equal(stamp(JSON.stringify(old)+'\n'),oldPins[name])
    a.equal(stamp(JSON.stringify(trial)+'\n'),controls[name].prediction)
    a.equal(ref.labels.length,trial.methods.full.length)
    const get=(v,i)=>v[i].actions.join('')
    const logs=trial.methods.full.flatMap(r=>r.notes.flatMap(c=>c.log))
    const pairs=[]
    for(let i=0;i<ref.labels.length;i++){
      const x=get(old.methods.legal,i),y=get(trial.methods.full,i)
      if(x===y)continue
      const variants=['noTarget','noCount','neither'].map(k=>get(trial.methods[k],i))
      const plan=planPair(x,y,variants)
      // Only here do we take a simulated reply from the private reference.
      const g=ref.labels[i].map(v=>v.action).join('')
      pairs.push({x,y,g,plan})
    }
    allLogs.push(...logs);allPairs.push(...pairs)
    splits[name]={input:ref.input,routes:ref.labels.length,disagree:pairs.length,faults:faults(logs),
      methods:summarize(pairs)}
  }
  return {tests:feedbackTests(),splits,total:{disagree:allPairs.length,faults:faults(allLogs),methods:summarize(allPairs)}}
}
module.exports={run,support,query,choose,faults}
if(require.main===module){
  const files=process.argv.slice(2)
  a(files.length>0&&files.length%3===0)
  const triples=[]
  for(let i=0;i<files.length;i+=3)triples.push(files.slice(i,i+3).map(p=>JSON.parse(fs.readFileSync(p,'utf8'))))
  console.log(JSON.stringify(run(triples)))
}
