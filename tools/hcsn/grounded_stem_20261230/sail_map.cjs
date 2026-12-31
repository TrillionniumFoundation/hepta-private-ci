'use strict'
// A separate physical feasibility experiment. Never alter the frozen semantic policy.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const {execute,canon}=require('./redial_bank_hia_check.cjs')
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const dirs=[[0,-1],[1,0],[0,1],[-1,0]]
const SINK=512
function program(){
  const typed=name=>({name,type:'i64'})
  const fields=['s','t','w','h',...seq(16,i=>'m'+i)]
  const ops=[],constants=new Map()
  function emit(op,args,attrs={}){
    const name='v'+ops.length
    const ty=op.startsWith('bool.')||op.startsWith('compare.')?'bool':'i64'
    ops.push({op,args,attrs,out:[{name,type:ty}]})
    return name
  }
  function k(x){
    if(!constants.has(x))constants.set(x,emit('const',[],{value:x}))
    return constants.get(x)
  }
  const bin=op=>(x,y)=>emit(op,[x,y]),ge=bin('compare.ge'),arith=s=>bin('int.'+s+'.checked')
  const add=arith('add'),sub=arith('sub'),mul=arith('mul'),div=arith('div'),mod=arith('rem')
  const and=bin('bool.and'),mux=(test,x,y)=>emit('select',[test,x,y])
  const range=(v,low,high)=>and(ge(v,k(low)),ge(k(high),v))
  const accept=fields.map((v,i)=>range(v,i===2||i===3?1:0,[512,2,128,128][i]??4294967295))
  const cond=accept.reduce(and)
  const entry={id:'entry',params:fields.map(typed),ops:[...ops],term:{op:'branch',cond,
      then:{target:'work',args:fields},else:{target:'bad',args:[]}}}
  const prior=ops.length
  constants.clear()
  const names=fields.map(v=>'u'+v),[state,t,w,h,...words]=names
  function select(idx,values){
    let out=values[0]
    for(let j=1;j<values.length;j++)out=mux(ge(idx,k(j)),values[j],out)
    return out
  }
  function mask(index){
    const bank=select(div(index,k(8)),words)
    const pow=select(mod(index,k(8)),seq(8,j=>k(16**j)))
    return mod(div(bank,pow),k(16))
  }
  function bit(value,d){
    return mod(div(value,select(d,[1,2,4,8].map(k))),k(2))
  }
  const n=mul(w,h),live=ge(k(511),state),q=mux(live,div(state,k(4)),k(0)),d=mod(state,k(4))
  const x=mod(q,w),loc=mask(q),open=bit(loc,d),forward=ge(k(0),t)
  const attempt=and(live,and(forward,ge(open,k(1))))
  const target=select(d,[sub(q,w),add(q,k(1)),add(q,w),sub(q,k(1))])
  const proposed=mux(attempt,target,q)
  // Horizontal wrap must fail even if both endpoints claim reciprocal edges.
  const wrapped=select(d,[k(0),div(add(x,k(1)),w),k(0),div(sub(w,x),w)])
  const valid=and(ge(proposed,k(0)),ge(sub(n,k(1)),proposed))
  const safe=mux(valid,proposed,k(0)),dest=mask(safe)
  const back=bit(dest,mod(add(d,k(2)),k(4)))
  const checkedEdge=mux(attempt,sub(back,wrapped),k(1))
  const blocking=and(forward,ge(k(0),open))
  const newD=mod(add(d,select(t,[k(0),k(3),k(1)])),k(4))
  const next=add(mul(safe,k(4)),newD)
  const answer=mux(live,mux(blocking,k(SINK),next),k(SINK))
  const ok=[ge(k(128),n),ge(sub(n,k(1)),q),ge(mux(live,loc,k(1)),k(1)),valid,ge(checkedEdge,k(1))].reduce(and)
  const work={id:'work',params:names.map(typed),ops:ops.slice(prior),term:{op:'branch',cond:ok,
    then:{target:'done',args:[answer]},else:{target:'bad',args:[]}}}
  const done={id:'done',params:[typed('answer')],ops:[],term:{op:'ret',values:['answer']}}
  const bad={id:'bad',params:[],ops:[],term:{op:'trap',code:'bounds'}}
  return {schema:'hepta.hia.program.v9',module:'routecheck',exports:['step'],functions:[{
    name:'step',params:entry.params,returns:['i64'],entry:'entry',effects:['trap'],blocks:[entry,work,done,bad]}]}
}
function chart(cells){
  // Infer a common orientation from adjacency. No dependence on source coordinate axes.
  const nodes=Object.keys(cells),xy=new Map([[nodes[0],[0,0]]])
  const graph=nodes.map(n=>cells[n].edges)
  for(const [v,[x,y]] of xy){
    const edges=cells[v].edges
    a.equal(edges.length,4)
    a(edges.some(Boolean))
    edges.forEach((e,d)=>{
      if(!e)return
      const u=e.next.join(','),q=[x+dirs[d][0],y+dirs[d][1]]
      a(cells[u]&&cells[u].edges[(d+2)%4]?.next.join(',')===v,'reciprocal')
      if(!xy.has(u))xy.set(u,q)
      else a.deepEqual(xy.get(u),q)
    })
  }
  a.equal(xy.size,nodes.length)
  const px=nodes.map(n=>xy.get(n)[0]),py=nodes.map(n=>xy.get(n)[1])
  const minX=Math.min(...px),minY=Math.min(...py)
  const w=1+Math.max(...px)-minX,h=1+Math.max(...py)-minY
  a(w*h<=128)
  const index=nodes.map((_,i)=>(py[i]-minY)*w+(px[i]-minX))
  a.equal(new Set(index).size,nodes.length)
  const digits=Array(128).fill(0)
  graph.forEach((edges,i)=>edges.forEach((e,d)=>{if(e)digits[index[i]]+=2**d}))
  const words=seq(16,i=>digits.slice(i*8,i*8+8).reduceRight((n,k)=>16*n+k,0))
  const lookup=p=>4*index[nodes.indexOf(p.slice(0,2).join(','))]+p[2]
  return {w,h,index,nodes,words,lookup}
}
function transitions(cells,M){
  const sink=4*M.nodes.length
  const T=seq(sink+1,s=>{
    if(s===sink)return [sink,sink,sink]
    const node=s>>2,d=s%4,e=cells[M.nodes[node]].edges[d]
    return [e?M.nodes.indexOf(e.next.join(','))*4+d:sink,4*node+(d+3)%4,4*node+(d+1)%4]
  })
  const encode=s=>s===sink?SINK:4*M.index[s>>2]+s%4
  return {T,sink,encode}
}
function partition(T,sink){
  const reached=new Set([0])
  for(const i of reached)for(const j of T[i])reached.add(j)
  a.equal(reached.size,T.length)
  let labels=T.map((_,i)=>Number(i===sink))
  const sizes=[2]
  while(true){
    const classes=new Map()
    const next=T.map((row,i)=>{
      const key=[labels[i],...row.map(v=>labels[v])].join(',')
      if(!classes.has(key))classes.set(key,classes.size)
      return classes.get(key)
    })
    if(classes.size===sizes.at(-1))break
    a(classes.size>sizes.at(-1))
    labels=next
    sizes.push(classes.size)
  }
  return {reachable:reached.size,sizes,minimumBits:Math.ceil(Math.log2(sizes.at(-1)))}
}

// Controls are synthetic. Every malformed i64 must trap before an unsafe computation.
function controls(fn){
  const digit=(q,t,w,h,words)=>[q,t,w,h,...words,...Array(16-words.length).fill(0)]
  const base=digit(1,0,2,1,[130]) // 2,8
  let accepted=0,bounds=0
  const rows=[]
  function check(args,want){
    const out=execute(fn,args)
    a.deepEqual(out,want===null?null:[want])
    rows.push(out)
    if(out===null)bounds++
    else accepted++
  }
  check(base,5)
  check(digit(7,0,2,1,[130]),3)
  check(digit(0,0,2,1,[130]),512)
  check(digit(1,2,2,1,[130]),2)
  check(digit(0,1,2,1,[130]),3)
  for(const t of [0,1,2])check(digit(512,t,2,1,[130]),512)
  check(digit(0,2,1,1,[4294967295]),1) // unused bits left unused, not global validation
  check(digit(1,0,1,1,[2]),null)       // no east neighbour
  check(digit(0,0,2,1,[1]),null)       // north boundary
  check(digit(2,0,2,1,[4]),null)       // south boundary
  check(digit(3,0,2,1,[8]),null)       // west boundary
  check(digit(1,0,2,1,[2]),null)       // nonreciprocal
  check(digit(5,0,2,2,[0x0820]),null)  // east wrap
  check(digit(11,0,2,2,[0x0820]),null) // west wrap
  check(digit(0,2,1,1,[0]),null)
  check(digit(512,0,15,9,[1]),null)
  check(digit(8,1,2,1,[130]),null)
  for(let j=0;j<20;j++)for(const v of [-(1n<<63n),(1n<<63n)-1n,
      j===2||j===3?0:-1,[513,3,129,129][j]??4294967296]){
    const z=base.slice();z[j]=v
    check(z,null)
  }
  for(const [w,h] of [[1,128],[16,8],[128,1]]){
    const all=Array(16).fill(4294967295)
    for(let q=0;q<128;q++)for(let d=0;d<4;d++){
      const x=q%w+dirs[d][0],y=Math.floor(q/w)+dirs[d][1]
      check(digit(4*q+d,0,w,h,all),x>=0&&x<w&&y>=0&&y<h?4*(w*y+x)+d:null)
    }
  }
  return {accepted,bounds,total:rows.length,digest:sha(JSON.stringify(rows))}
}
function run(blind,pred){
  const raw=fs.readFileSync(__dirname+'/sail_map_v9.json','utf8')
  a.equal(raw,canon(program()))
  const fn=JSON.parse(raw).functions[0]
  const M=chart(blind.cells),{T,sink,encode}=transitions(blind.cells,M)
  const minimal=partition(T,sink)
  a.equal(sha(JSON.stringify(blind)),pred.input)
  const trial=(state,t)=>{
    const out=execute(fn,[state,t,M.w,M.h,...M.words])
    a(out!==null)
    return out[0]
  }
  const rows=T.map((row,i)=>row.map((q,t)=>{
    const state=trial(encode(i),t)
    a.equal(state,encode(q))
    return state
  }))
  let holes=0
  for(let i=0;i<128;i++)if(!M.index.includes(i)){
    for(let t=0;t<3;t++)for(let d=0;d<4;d++){
      const got=execute(fn,[4*i+d,t,M.w,M.h,...M.words])
      a.equal(got,null)
      holes++
    }
  }
  const replay={}
  for(const name of ['ground','legal']){
    const plans=pred.methods[name]
    a.equal(plans.length,blind.routes.length)
    let steps=0,blocked=0
    const ends=plans.map((plan,i)=>{
      let q=M.lookup(blind.routes[i].start)
      a(q>=0&&q<SINK)
      for(const v of plan.actions.join('')){
        q=trial(q,'FLR'.indexOf(v))
        steps++
      }
      if(q===SINK)blocked++
      return q
    })
    replay[name]={steps,blocked,states:sha(JSON.stringify(ends))}
  }
  const result={program:sha(raw),bytes:raw.length,ops:fn.blocks.reduce((n,b)=>n+b.ops.length,0),
    controls:controls(fn),input:pred.input,prediction:sha(JSON.stringify(pred)+'\n'),
    dimensions:[M.w,M.h],minimum:minimal,transitionCount:3*T.length,
    transitionDigest:sha(JSON.stringify(rows)),holeControls:holes,replay}
  return result
}
module.exports={program,chart,partition,transitions,run}
if(require.main===module){
  const [input,path,expected]=process.argv.slice(2)
  const data=fs.readFileSync(path,'utf8')
  a.equal(sha(data),expected)
  console.log(JSON.stringify(run(JSON.parse(fs.readFileSync(input,'utf8')),JSON.parse(data))))
}
