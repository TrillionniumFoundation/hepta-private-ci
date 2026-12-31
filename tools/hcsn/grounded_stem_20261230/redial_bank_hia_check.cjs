'use strict'
// Canonical encoder and independent, checked V8 replay of just the emitted HIA v9 subset.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const Q=2**32,K=65535
const make=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const canon=x=>JSON.stringify(x,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
  Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v)
const names=(p,n)=>make(n,i=>p+i)
const typed=(name,type='i64')=>({name,type})
function block(id,inputs,prefix){
  const ops=[],pool=new Map(),params=inputs.map(x=>typed(x))
  function emit(op,args,attrs={}){
    const v=prefix+ops.length
    const type=op.startsWith('bool.')||op.startsWith('compare.')?'bool':'i64'
    ops.push({op,args,attrs,out:[typed(v,type)]})
    return v
  }
  function k(x){
    if(!pool.has(x))pool.set(x,emit('const',[],{value:x}))
    return pool.get(x)
  }
  const int=op=>(p,q)=>emit('int.'+op+'.checked',[p,q])
  const ge=(p,q)=>emit('compare.ge',[p,q])
  const mux=(c,p,q)=>emit('select',[c,p,q])
  const all=tests=>tests.reduce((p,q)=>emit('bool.and',[p,q]))
  const range=(x,lo,hi)=>all([ge(x,k(lo)),ge(k(hi),x)])
  function finish(tests,target,args){
    return {id,params,ops,term:{op:'branch',cond:all(tests),then:{target,args},
      else:{target:'bad',args:[]}}}
  }
  return {k,ge,all,range,add:int('add'),sub:int('sub'),mul:int('mul'),
    div:int('div'),rem:int('rem'),min:(x,y)=>mux(ge(x,y),y,x),max:(x,y)=>mux(ge(x,y),x,y),finish}
}
function build(step){
  const args=names('d',12).concat(step?['dn','dx','dy']:['near','far'])
  const g=block('entry',args,'g')
  const guard=args.slice(0,12).map(v=>g.range(v,0,15))
  if(step)guard.push(...args.slice(12).map(x=>g.range(x,0,K)),g.ge('dn','dx'),g.ge('dx','dy'))
  else guard.push(g.range('near',1,Q-1),g.range('far',1,Q-1),g.ge('near','far'))
  const entry=g.finish(guard,'work',args)
  const v=names('v',args.length),b=block('work',v,'w')
  const counts=make(3,i=>v.slice(4*i,4*i+4).reduceRight((s,x)=>b.add(b.mul(s,b.k(16)),x)))
  const tests=[b.ge(counts[0],counts[1]),b.ge(counts[1],counts[2])]
  let ret=[]
  if(step){
    const next=counts.map((x,i)=>b.add(x,v[12+i]))
    tests.push(b.range(next[0],0,K),b.ge(next[0],next[1]),b.ge(next[1],next[2]))
    for(let z of next){
      for(let j=0;j<4;j++){
        ret.push(b.rem(z,b.k(16)))
        if(j!==3)z=b.div(z,b.k(16))
      }
    }
  }else{
    const den=b.add(counts[0],b.k(16))
    for(let j=0;j<2;j++){
      const p=v[12+j]
      const allow=b.div(b.min(p,b.sub(b.k(Q),p)),b.k(8))
      const low=b.sub(p,allow),high=b.add(p,allow)
      const raw=b.div(b.add(b.mul(b.k(16),p),b.mul(b.k(Q),counts[1+j])),den)
      ret.push(b.min(high,b.max(low,raw)))
    }
    tests.push(b.range(ret[0],1,Q-1),b.range(ret[1],1,Q-1),b.ge(ret[0],ret[1]))
  }
  const work=b.finish(tests,'done',ret)
  const out=names('z',ret.length)
  const done={id:'done',params:out.map(t=>typed(t)),ops:[],term:{op:'ret',values:out}}
  const bad={id:'bad',params:[],ops:[],term:{op:'trap',code:'bounds'}}
  return {name:step?'step':'propose',params:entry.params,returns:out.map(()=>'i64'),
    effects:['trap'],entry:'entry',blocks:[entry,work,done,bad]}
}
function program(){
  return {schema:'hepta.hia.program.v9',module:'digitbank',exports:['step','propose'],
    functions:[build(true),build(false)]}
}
// This interpreter is a reference for the above integer fragment. It is not the Hepta VM.
function execute(fn,args){
  let values=args.map(BigInt),label=fn.entry
  for(let blockNumber=0;blockNumber<4;blockNumber++){
    const b=fn.blocks.find(v=>v.id===label)
    const env=Object.create(null)
    const set=(p,v)=>{
      a(!(p.name in env),'SSA')
      if(p.type==='bool')a(typeof v==='boolean')
      else a(p.type==='i64'&&typeof v==='bigint'&&v>=-(1n<<63n)&&v<(1n<<63n))
      env[p.name]=v
    }
    const get=i=>{a(i in env);return env[i]}
    a.equal(b.params.length,values.length)
    b.params.forEach((p,i)=>set(p,values[i]))
    for(const t of b.ops){
      const [x,y,z]=t.args.map(get)
      let r
      switch(t.op){
        case 'const':r=BigInt(t.attrs.value);break
        case 'bool.and':r=x&&y;break
        case 'compare.ge':r=x>=y;break
        case 'select':r=x?y:z;break
        case 'int.add.checked':r=x+y;break
        case 'int.sub.checked':r=x-y;break
        case 'int.mul.checked':r=x*y;break
        case 'int.div.checked':r=x/y;break
        case 'int.rem.checked':r=x%y;break
        default:throw Error(t.op)
      }
      set(t.out[0],r)
    }
    const t=b.term
    if(t.op==='trap'){a.equal(t.code,'bounds');return null}
    if(t.op==='ret')return t.values.map(k=>Number(get(k)))
    a.equal(t.op,'branch')
    const next=get(t.cond)?t.then:t.else
    label=next.target;values=next.args.map(get)
  }
  throw Error('flow')
}

const digits=row=>row.flatMap(v=>make(4,j=>(v>>(4*j))&15))
const nested=([n,x,y])=>K>=n&&n>=x&&x>=y&&y>=0
function vectors(){
  const out=[]
  const rows=[[0,0,0],[1,1,1],[15,9,2],[255,255,0],[4095,256,1],
    [K-1,K-1,K-1],[K,K,K],[K,1,0],[K,0,0]]
  for(const row of rows){
    const old=digits(row)
    for(const inc of [[0,0,0],[1,0,0],[1,1,0],[1,1,1],[K,0,0],[K,K,K]])out.push([0,old,inc])
    for(const pair of [[1,1],[7,1],[8,8],[15,9],[Q-1,1],[Q-1,Q-1],[Q-8,Q-9],
      [Q/2,Q/2],[Q/2+1,Q/2-1],[0xFEDCBA98,0x76543210]])out.push([1,old,pair])
  }
  const d=digits([5,3,1])
  for(let j=0;j<12;j++)for(const z of [-1,16]){
    const bad=d.slice();bad[j]=z
    out.push([0,bad,[1,1,1]],[1,bad,[100,98]])
  }
  for(const row of [[1,2,0],[2,0,1]]){
    out.push([0,digits(row),[4,2,0]],[1,digits(row),[100,98]])
  }
  for(const v of [[0,1,0],[2,1,2],[K+1,0,0],[-1,0,0],[0,-1,0],[0,0,-1],
                  [K,K+1,0],[K,K,K+1]])out.push([0,d,v])
  for(const pair of [[0,0],[1,0],[Q,1],[1,2],[Q-1,Q],[0,-1]])out.push([1,d,pair])
  return out
}
function run(){
  const file=n=>fs.readFileSync(__dirname+'/'+n,'utf8')
  const raw=file('redial_bank_hia.json')
  a.equal(canon(program()),raw)
  const P=JSON.parse(raw),old=file('redial_guard.cjs')
  a.equal(sha(old),'959791a8423a645de888341586dbc49c6299dab5e68879c4195db3b8a45d1f51')
  // Access just the closed-over proposal function of the pinned hand-written reference.
  const correct=new Function('module','require',old+'\nreturn correct')({},require)
  const totals=()=>({steps:0,proposals:0,rejected:0})
  const stats=totals()
  function test(entry,d,aux,counts=stats){
    const T=make(3,i=>d.slice(4*i,4*i+4).reduceRight((z,x)=>16*z+x,0))
    const good=d.every(v=>0<=v&&v<=15)&&nested(T)
    let want=null
    if(!entry){
      const S=aux.map((v,i)=>v+T[i])
      if(good&&nested(aux)&&nested(S))want=digits(S)
    }else if(good&&aux[0]<Q&&aux[0]>=aux[1]&&aux[1]>0){
      want=correct(aux,T.map(BigInt))
      for(let h=0;h<2;h++){
        // Verify the clamp without computing the division again.
        const allowance=Math.floor(Math.min(aux[h],Q-aux[h])/8)
        const low=aux[h]-allowance,high=aux[h]+allowance
        const p=want[h],numerator=16*aux[h]+Q*T[h+1],den=16+T[0]
        a(low<=p&&p<=high)
        a(p===low||p*den<=numerator)
        a(p===high||(p+1)*den>numerator)
      }
    }
    const got=execute(P.functions[entry],d.concat(aux))
    a.deepEqual(got,want,'reference')
    if(got===null)counts.rejected++
    else if(entry===0)counts.steps++
    else counts.proposals++
    return got
  }
  const shared=totals()
  const answers=vectors().map(v=>test(...v,shared))
  const answerSha=sha(JSON.stringify(answers))
  const small=make(125,i=>[Math.floor(i/25),Math.floor(i/5)%5,i%5])
  for(const T of small)for(const inc of small)test(0,digits(T),inc)
  const short={...stats}
  a.equal(short.steps,35*35)
  a.equal(short.rejected,125*125-35*35)
  const edges=[1,2,7,8,9,15,16,17,Q/2-1,Q/2,Q/2+1,Q-17,Q-16,Q-15,Q-9,Q-8,Q-7,Q-2,Q-1]
  for(const T of [[0,0,0],[1,1,0],[16,7,3],[K,0,0],[K,K,K],[K,K,0],[K,32768,32767]])
    for(const x of edges)for(const y of edges)test(1,digits(T),[x,y])
  let state=0x49bce
  function next(){state=(Math.imul(state,1664525)+1013904223)>>>0;return state}
  for(let j=0;j<2048;j++){
    const T=make(3,()=>next()>>>16).sort((x,y)=>y-x)
    const A=make(2,()=>next()||1).sort((x,y)=>y-x)
    test(1,digits(T),A)
    test(0,digits(T),make(3,()=>next()>>>16).sort((x,y)=>y-x))
  }
  for(const v of [-(1n<<63n),(1n<<63n)-1n])for(const [i,b] of P.functions.entries()){
    const args=Array(12).fill(0).concat(i?[Q-1,1]:[1,1,0])
    for(let j=0;j<args.length;j++){
      const bad=args.slice();bad[j]=v
      a.equal(execute(b,bad),null);stats.rejected++
    }
  }
  return {program:sha(raw),bytes:raw.length,shared,answerSha,smallStepGrid:short,
    additional:stats,reference:sha(old),seed:0x49bce}
}
module.exports={program,execute,canon,run}
if(require.main===module)console.log(JSON.stringify(run()))
