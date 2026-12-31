'use strict'
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const {execute,canon}=require('./redial_bank_hia_check.cjs')
const cfg=require('./compose_cell_weights.json')
const make=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const digest=x=>sha(JSON.stringify(x))
const flat=int=>int.map(v=>v.slice())
const I=make(16,i=>i)
function program(){
  const names=(p,n)=>make(n,i=>p+i),typed=name=>({name,type:'i64'})
  const X=names('x',32),U=names('u',32)
  function assembler(prefix){
    const ops=[],constants=new Map()
    function emit(op,args,attrs={}){
      const name=prefix+ops.length
      const type=op.startsWith('compare.')||op.startsWith('bool.')?'bool':'i64'
      ops.push({op,args,attrs,out:[{name,type}]})
      return name
    }
    function k(x){if(!constants.has(x))constants.set(x,emit('const',[],{value:x}));return constants.get(x)}
    const bin=op=>(x,y)=>emit(op,[x,y]),ge=bin('compare.ge'),arith=s=>bin('int.'+s+'.checked')
    function select4(t,rows){
      let r=rows[0]
      for(let i=1;i<4;i++)r=emit('select',[ge(t,k(i)),rows[i],r])
      return r
    }
    return {ops,k,ge,select4,and:bin('bool.and'),add:arith('add'),mul:arith('mul'),div:arith('div'),rem:arith('rem')}
  }
  const b=assembler('g')
  const ok=X.flatMap(v=>[b.ge(v,b.k(0)),b.ge(b.k(15),v)]).reduce(b.and)
  const entry={id:'entry',params:X.map(typed),ops:b.ops,term:{op:'branch',cond:ok,
     then:{target:'work',args:X},else:{target:'bad',args:[]}}}
  const c=assembler('z')
  const R=make(4,i=>U.slice(16+4*i,20+4*i).reduceRight((z,v)=>c.add(c.mul(z,c.k(16)),v)))
  const weights=[1,16,256,4096].map(c.k)
  const out=U.slice(0,16).map(v=>{
    const chunk=c.select4(c.div(v,c.k(4)),R)
    const divisor=c.select4(c.rem(v,c.k(4)),weights)
    return c.rem(c.div(chunk,divisor),c.k(16))
  })
  const work={id:'work',params:U.map(typed),ops:c.ops,term:{op:'ret',values:out}}
  const bad={id:'bad',params:[],ops:[],term:{op:'trap',code:'bounds'}}
  return {schema:'hepta.hia.program.v9',module:'operation',exports:['compose'],functions:[{
    name:'compose',params:entry.params,returns:out.map(()=>'i64'),entry:'entry',effects:['trap'],blocks:[entry,work,bad]}]}
}
// Independent task specification. No transition-table values enter this function.
function specification(s,t,blocked){
  const at=s%8,row=at>>2,col=at%4,carry=s>=8?8:0
  switch(t){
    case 0:return carry+4*row+Math.min(3,col+Number(!(blocked&&s===9)))
    case 1:return carry+4+col
    case 2:return carry+4*row+Math.max(0,col-1)
    case 3:return carry+col
    case 4:return at===0?8:s
    case 5:return at===3?3:s
    case 6:return 0
    case 7:return s
    default:throw Error('command')
  }
}
const valid=(x,n)=>(Number.isInteger(x)&&x>=0&&x<n)
const row=x=>Array.isArray(x)&&x.length===16&&I.every(i=>valid(x[i],16))
function hia(){
  const raw=fs.readFileSync(__dirname+'/compose_cell_hia.json','utf8')
  a.equal(raw,canon(program()))
  const fn=JSON.parse(raw).functions[0]
  let queries=0,misses=0
  const cache=new Map()
  function compose(L,R){
    a(row(L)&&row(R))
    queries++
    const id=String.fromCharCode(...L,...R)
    if(!cache.has(id)){
      const out=execute(fn,L.concat(R))
      a.deepEqual(out,L.map(x=>R[x]))
      cache.set(id,Object.freeze(out));misses++
    }
    return cache.get(id)
  }
  for(let i=0;i<32;i++)for(const v of [-1,16,-(1n<<63n),(1n<<63n)-1n]){
    const bad=I.concat(I);bad[i]=v
    a.equal(execute(fn,bad),null)
  }
  return {compose,report:()=>({queries,distinct:misses,denied:128,program:sha(raw),
    bytes:raw.length,ops:fn.blocks.reduce((sum,b)=>sum+b.ops.length,0)})}
}
function parallel(weights,word,compose){
  let values=word.map(t=>weights[t])
  for(let d=1;d<word.length;d*=2)
    values=values.map((right,i)=>i<d?right:compose(values[i-d],right))
  return values
}
function sequential(weights,word){
  let v=I
  return word.map(t=>v=v.map(x=>weights[t][x]))
}
function expected(word,blocked){
  let v=I
  return word.map(t=>v=v.map(s=>specification(s,t,blocked)))
}

// The same one-tick scalar differential flow as scale_replay.py, evaluated in JS.
// Only the proposed address channel is simulated. No 24-layer claim is made here.
function flow(drive){
  const d1=5/9,d2=(1+4*d1)/9,s=2/3,r=(3*d2-s*d1)/(3-s)
  const j=2*(d2-r),k=1+2*(1-d2),w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,aa=k/4-b-u
  const clip=x=>Math.max(0,Math.min(1,x)),y=.825-drive,z=Math.exp(-y),gap=1-z
  const call=clip(gap**2*((aa/b)*(2+z)+(u/b)*(3+2*z+z*z))+(w/b)*(y*z**4-gap))
  const put=clip((1+3*y)*Math.exp(-3*y)),hit=clip((.625+.5*y)*z*z)
  const dt=.525,lam=.5+hit,eq=.5/lam,steady=(3*call+9*put+4*eq*hit)/16
  const db=Math.exp(-.75*dt),x=(lam-.75)*dt
  const g=.1875*hit*dt*db*(x===0?1:-Math.expm1(-x)/x)
  return .5*db+g*(.5-eq)+(1-db)*steady
}
function address(weights){
  const f=Math.fround,sigmoid=g=>1/(1+Math.exp(-g))
  const factor=6*(flow(f(.55))-.375)/Math.sqrt(24),unit=1/4096
  const gain=f(.0015116292051970959)
  const stored=weights.map(row=>row.map(x=>f(x*gain)))
  let maxError=0
  const read=make(8,i=>make(16,s=>{
    let y=0
    for(let j=0;j<8;j++){
      const overlap=Number(i===j)*2+Number(Math.abs(i-j)===3)
      const gate=f(sigmoid(76*overlap/2-64))
      y=f(y+f(stored[j][s]*f(gate*factor)))
    }
    const z=y/unit,q=Math.round(z),err=Math.abs(z-q)
    maxError=Math.max(maxError,err)
    a(err<.25&&q>=0&&q<16)
    return q
  }))
  a.deepEqual(read,weights)
  return {read,maxError,stored}
}
// One causal head per layer, logarithmically many layers. Position zero carries
// the identity. Logits are query (2*beta*(i-d),-beta) dot key (j,j*j).
// Each current right map has one successor per state, so zero right indicators
// can be skipped analytically. The optional dense path also evaluates those zeros.
const ramp=v=>Math.max(0,2*v-2.5)-Math.max(0,2*v-3.5)
function attention(W,word,beta=4,dense=false){
  let V=[I,...word.map(t=>W[t])]
  for(let d=1;d<word.length;d*=2){
    V=V.map((r,i)=>{
      const logits=make(i+1,j=>beta*(2*(i-d)*j-j*j))
      const high=Math.max(...logits),ex=logits.map(z=>Math.exp(z-high))
      const denom=ex.reduce((t,x)=>t+x,0)
      return I.map(s=>{
        const z=Array(16).fill(0),y=Array(16).fill(0)
        for(let j=0;j<=i;j++)z[V[j][s]]+=ex[j]/denom
        for(let b=0;b<16;b++){
          if(dense)for(let e=0;e<16;e++)y[e]+=ramp(z[b]+Number(e===r[b]))
          else y[r[b]]+=ramp(z[b]+1)
        }
        const winner=y.findIndex(v=>Math.abs(v-1)<1e-10)
        if(winner<0||y.some((v,e)=>e!==winner&&Math.abs(v)>1e-10))throw Error('attention ambiguity')
        return winner
      })
    })
  }
  return V.slice(1)
}
// Derive a shortest certificate from transition values, not an answer cache.
// Success is the transition 11 -> 3 with the drop command. Do not count clear.
function synthesize(W,budget){
  let plans=I.map(()=>null)
  for(let k=0;k<budget;k++){
    const next=plans.slice()
    for(const s of I)if(next[s]===null){
      for(let t=0;t<=5;t++){
        const v=W[t][s]
        if(t===5&&s===11&&v===3){next[s]=[t];break}
        if(plans[v]!==null){next[s]=[t,...plans[v]];break}
      }
    }
    plans=next
  }
  return plans
}
function shortest(s,blocked){
  const seen=new Set([s]),queue=[[s,[]]]
  for(let j=0;j<queue.length;j++){
    const [state,word]=queue[j]
    for(let t=0;t<=5;t++){
      const v=specification(state,t,blocked),update=word.concat(t)
      if(state===11&&t===5&&v===3)return update
      if(!seen.has(v)){seen.add(v);queue.push([v,update])}
    }
  }
  return null
}
function edit(W,patch){
  const {action:t,state:s,from,to}=patch
  a(Number.isInteger(t)&&t>=0&&t<8&&Number.isInteger(s)&&s>=0&&s<16)
  a(Number.isInteger(to)&&to>=0&&to<16&&to!==from)
  a.equal(W[t][s],from,'stale value')
  const fresh=flat(W);fresh[t][s]=to
  return fresh
}
// Product automaton with one extra bit for a past divergence. Count actual
// initial-state / command-word pairs. These are finite counts, not IID samples.
function influence(W,U,until=128){
  let V=Array(512).fill(0n)
  for(const s of I)V[s*17]=1n
  const rows=[]
  for(let n=1;n<=until;n++){
    const Z=Array(512).fill(0n)
    V.forEach((count,i)=>{
      if(!count)return
      const j=(i>>4)&15,k=i&15
      for(let t=0;t<8;t++){
        const p=W[t][j],q=U[t][k]
        const hit=(i>=256||p!==q)
        a.equal(hit,i>=256||(j===9&&t===0))
        Z[256*Number(hit)+16*p+q]+=count
      }
    })
    V=Z
    if(n<=4||!(n&(n-1))){
      let total=0n,changed=0n,terminal=0n
      for(let i=0;i<512;i++){
        total+=V[i];if(i>=256)changed+=V[i]
        if(((i>>4)&15)!==(i&15))terminal+=V[i]
      }
      a.equal(total,16n*8n**BigInt(n))
      rows.push({n,total:String(total),trace:String(changed),terminal:String(terminal),
        hidden:String(changed-terminal)})
    }
  }
  return rows
}

// Trusted, fully observed deterministic trace. Never use an endpoint as a local label.
function infer(W,start,word,observed){
  if(!valid(start,16)||!Array.isArray(word)||!Array.isArray(observed)||
     !word.length||word.length!==observed.length)return null
  let patch=null,s=start
  const seen=new Map()
  for(let i=0;i<word.length;i++){
    const t=word[i],q=observed[i]
    if(!valid(t,8)||!valid(q,16))return null
    const k=16*t+s
    if(seen.has(k)&&seen.get(k)!==q)return null
    seen.set(k,q)
    if(q!==W[t][s]){
      if(patch&&(patch.state!==s||patch.action!==t))return null
      patch={action:t,state:s,from:W[t][s],to:q}
    }
    s=q
  }
  return patch
}
const trace=(W,s,word)=>word.map(t=>s=W[t][s])
function identify(W,start,word,observation){
  let tried=0,terminal=0,full=0
  for(let t=0;t<8;t++)for(const s of I)for(const to of I)if(to!==W[t][s]){
    const U=edit(W,{action:t,state:s,from:W[t][s],to})
    const acts=trace(U,start,word)
    tried++
    terminal+=Number(acts.at(-1)===observation.at(-1))
    full+=Number(acts.every((v,j)=>observation[j]===v))
  }
  return {tried,terminal,full}
}
function rejects(test,pattern){
  try{test()}catch(e){if(pattern)a(pattern.test(String(e)));return}
  throw Error('expected denial')
}
// Diagnostic only. Reset to zero is provided by a synthetic environment.
// First reach a source state under the old specification, then probe one outgoing edge.
function coverage(W,oldPlan,observed){
  const routes=[[]]
  for(let i=0;i<16;i++){
    if(!routes.some(p=>p.length===i))break
    for(const [j,p] of Object.entries(routes))if(p.length===i)
      for(let t=0;t<=5;t++){
        const q=specification(Number(j),t,false)
        if(!routes[q])routes[q]=p.concat(t)
      }
  }
  a(I.every(s=>Array.isArray(routes[s])))
  const tests=I.flatMap(s=>make(8,t=>routes[s].concat(t)))
  let alternatives=0,passive=0,active=0,corrupt=0,falseEdit=0
  for(const state of I)for(let action=0;action<8;action++)for(const to of I){
    const from=W[action][state]
    if(from===to)continue
    alternatives++
    const target={action,state,from,to}
    const tryWord=word=>{
      let s=0
      const obs=word.map(t=>s=(s===state&&t===action)?to:specification(s,t,false))
      const r=infer(W,0,word,obs)
      if(!r)return false
      a.deepEqual(r,target)
      return true
    }
    if(tryWord(oldPlan))passive++
    if(tests.some(tryWord))active++
  }
  a.equal(alternatives,1920);a.equal(active,alternatives)
  for(let i=0;i<observed.length;i++)for(const v of I)if(v!==observed[i]){
    const bad=observed.slice();bad[i]=v;corrupt++
    const r=infer(W,0,oldPlan,bad)
    if(r){a(JSON.stringify(r)!==JSON.stringify(cfg.edit));falseEdit++}
  }
  return {alternatives,passive,active,tests:tests.length,
    maxCommands:tests.reduce((t,p)=>t+p.length,0),corrupt,falseEdit}
}
function run(){
  const W=cfg.weights,h=hia(),oldPlan=synthesize(W,16)[0]
  a.deepEqual(oldPlan,[4,0,0,0,5])
  const observed=expected(oldPlan,true).map(r=>r[0])
  const proposal=infer(W,0,oldPlan,observed)
  a.deepEqual(proposal,cfg.edit)
  const witnesses=identify(W,0,oldPlan,observed)
  a.equal(witnesses.full,1);a(witnesses.terminal>1)
  for(const bad of [trace(W,0,oldPlan),[8,9,9,10,10],[8,9,9,9,4],[8,9,9,9],[8,9,9,9,16]])
    a.equal(infer(W,0,oldPlan,bad),null)
  const U=edit(W,proposal)
  rejects(()=>edit(U,proposal))
  a.deepEqual(edit(U,{...proposal,from:proposal.to,to:proposal.from}),W)
  const A=address(W),B=address(U)
  const changes=A.stored.flat().filter((v,i)=>v!==B.stored.flat()[i]).length
  a.equal(changes,1)
  const both=[A.read,B.read]
  const control=both.flatMap(M=>M.flatMap(L=>M.map(R=>h.compose(L,R))))
  a.equal(control.length,128)
  for(const bad of [[...I,1],I.slice(1),[65536,...I.slice(1)],[false,...I.slice(1)]])
    rejects(()=>h.compose(bad,I))
  const counts=influence(W,U)
  const cache=new Map(),memo={correct:0,wrong:0,abstain:0}
  const grid=[]
  for(let n=1;n<=4;n++){
    let touched=0,terminal=0
    for(let key=0;key<8**n;key++){
      const word=make(n,j=>Math.floor(key/8**(n-1-j))%8)
      const out=both.map((M,blocked)=>{
        const G=expected(word,Boolean(blocked))
        a.deepEqual(sequential(M,word),G)
        a.deepEqual(parallel(M,word,h.compose),G)
        a.deepEqual(attention(M,word),G)
        return G
      })
      for(const s of I){
        const old=out[0].map(v=>v[s]),fresh=out[1].map(v=>v[s])
        const id=s+':'+word.join(',')
        if(n<=2)cache.set(id,old)
        if(n===1&&s===proposal.state&&word[0]===proposal.action)cache.set(id,[proposal.to])
        let match=cache.get(id)
        if(!match)memo.abstain++
        else if(match.every((v,i)=>fresh[i]===v))memo.correct++
        else memo.wrong++
        if(old.some((v,i)=>v!==fresh[i]))touched++
        if(old[n-1]!==fresh[n-1])terminal++
      }
    }
    const rows=16*8**n
    a.deepEqual([String(rows),String(touched),String(terminal)],
      [counts[n-1].total,counts[n-1].trace,counts[n-1].terminal])
    grid.push({n,words:8**n,rows,touched,terminal})
  }
  a.deepEqual(memo,{correct:1137,wrong:15,abstain:73728})
  const seed=0x245cba6
  let random=seed
  function rng(){random^=random<<13;random^=random>>>17;random^=random<<5;return random>>>29}
  const lengths=[8,17,65,129,257],stress=[]
  for(const n of lengths){
    const word=make(n,rng)
    const stamps=both.map((M,b)=>{
      const G=expected(word,Boolean(b))
      a.deepEqual(sequential(M,word),G)
      a.deepEqual(parallel(M,word,h.compose),G)
      a.deepEqual(attention(M,word),G)
      if(n===8)a.deepEqual(attention(M,word,4,true),G)
      return digest(G)
    })
    stress.push({n,word:digest(word),stamps})
  }
  rejects(()=>attention(W,[0,7],0),/attention ambiguity/)
  const plans=both.map((M,b)=>{
    const solutions=synthesize(M,16)
    for(const s of I){
      const p=solutions[s],len=p.length
      a.deepEqual(p,shortest(s,Boolean(b)))
      a.equal(synthesize(M,len-1)[s],null)
      a.deepEqual(synthesize(M,len)[s],p)
      const states=parallel(M,p,h.compose).map(r=>r[s])
      a.equal([s,...states].at(-2),11);a.equal(states.at(-1),3)
      a.equal(p.at(-1),5)
    }
    return solutions
  })
  const invalidOld=I.filter(s=>{
    const states=trace(U,s,plans[0][s])
    return [s,...states].at(-2)!==11||states.at(-1)!==3
  })
  const revised=plans[1][0]
  a.deepEqual(revised,[4,0,1,0,0,3,5])
  const masked=both.map(M=>trace(M,9,[0,6]))
  a.deepEqual(masked,[[10,0],[9,0]])
  return {schema:'hepta.compose.audit.v1',logicalControls:{shared:control.length,pairSha:digest(control),
    hiaSubset:h.report(),invalidHost:4},lane:{changedF32:changes,
    peakErrorNanodigits:[A,B].map(d=>Math.ceil(d.maxError*1e9))},
    coverage:coverage(W,oldPlan,observed),identification:{oldPlan,original:trace(W,0,oldPlan),observed,proposal,witnesses,
      deniedTraces:5,revised,revisedTrace:trace(U,0,revised),invalidOld,
      shortestLength:plans.map(ps=>ps.map(p=>p.length))},
    regimes:2,grid,wholeWordMemo:{entries:cache.size,afterLocalEdit:memo},
    stress:{seed,cases:stress,denseN:8,ambiguousBetaZero:true},
    influence:counts,masked}
}
module.exports={program,specification,hia,parallel,sequential,expected,flow,address,attention,
                synthesize,shortest,edit,influence,trace,infer,identify,run}
if(require.main===module)console.log(JSON.stringify(run()))
