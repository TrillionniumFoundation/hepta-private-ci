'use strict'
// Candidate generator. Inputs are one public scene and text with an initial pose.
// The counter and event policy are encoded as one 8 by 16 table.
const base=require('./sail_front.cjs')
const lex=require('./sail_weights.json')
const cfg=require('./sail_event_weights.json')
const C=cfg.cost
function need(x){if(!x)throw Error('invalid controller state')}
const key=p=>p[0]+','+p[1]
const add=(d,b)=>(d+b+4)%4
const ordinal=(n,side=0)=>{need(Number.isInteger(n)&&1<=n&&n<=4&&[0,1,2].includes(side));return 1+4*side+n}
function controller(mode='full',original=cfg.weights){
  need(['full','noTarget','noCount','neither'].includes(mode))
  return original.map((row,e)=>row.map((z,s)=>{
    const channel=(mode==='noTarget'||mode==='neither')?e|2:e
    const q=(mode==='noCount'||mode==='neither')&&s>=2&&s<14?s-((s-2)%4):s
    return original[channel][q]
  }))
}
function manual(s,event){
  if(s===0||s===14||s===15)return 0
  if(s===1)return 1
  const n=(s-2)%4+1,side=Math.floor((s-2)/4)
  const hit=(event&6)===6
  if(hit&&n===1)return [0,14,15][side]
  return event&1?s-Number(hit):1
}
const emit=q=>q===0?'':q===1?null:q===14?'L':q===15?'R':'F'
function play(cells,start,state,predicate,W){
  const initial=state,events=[]
  let p=start,word='',prev=null
  const cap=Object.keys(cells).length
  for(let j=0;j<=cap;j++){
    const c=cells[key(p)],d=p[2],ahead=c.edges[d]
    const [target,slot]=predicate(c,d,j,prev,ahead)
    const e=Number(!!ahead)+2*Number(!!target)+4*Number(!!slot)
    events.push(e)
    state=W[e][state]
    if(state===1)return null
    const v=emit(state)
    word+=v
    if(v!=='F'){
      const q=[p[0],p[1],add(d,v==='L'?-1:v==='R'?1:0)]
      return {word,p:q,log:[[initial,events]],cost:0}
    }
    if(!ahead)return null
    prev=c
    p=[...ahead.next,d]
  }
  throw Error('ray cycle')
}
function chain(a,b){
  if(!a||!b)return null
  return {word:a.word+b.word,p:b.p,log:a.log.concat(b.log),cost:a.cost+b.cost}
}
const empty=p=>({p,word:'',log:[],cost:0})
function literal(cells,p,word,W){
  let v=empty(p)
  for(const t of word){
    const x=t==='F'?play(cells,v.p,2,(_,d,j)=>[true,j>0],W):
      play(cells,v.p,t==='L'?6:10,()=>[true,true],W)
    if(!x)return null
    v=chain(v,x)
  }
  return v
}
const norm=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim()
  .replace(/\b(foward|forwards|fwd|ahead|straight)\b/g,'forward')
  .replace(/\b(wlak|walking)\b/g,'walk').replace(/\brt\b/g,'right')
  .replace(/\b(turning|turned)\b/g,'turn').replace(/\bamek\b/g,'make')
  .replace(/\b(?:make|take) (?:a |an )?(left|right) turn\b/g,'turn $1')
  .replace(/\b(?:position|pos|place|station|location|spot|p|point) (?:number )?[0-9]+\b/g,'place')
const phrases=s=>norm(s).split(/\s+(?:and then|and|then|now|next)\s+(?=(?:go|move|walk|follow|turn|look|stand|take|pass|face|at|make|head|enter|veer|bear|keep|proceed|continue|rotate|stop|forward)\b)/)
function keyword(s,dict){
  for(const k in dict)if((' '+s+' ').includes(' '+k+' '))return dict[k]
}
function references(s){
  const item=keyword(s,lex.item),floor=keyword(s,lex.floor),wall=keyword(s,lex.wall)
  const edge=e=>!!e&&(!floor||e.floor===floor)&&(!wall||e.wall===wall)
  return {item,floor,wall,edge,object:c=>Boolean(item&&c&&c.item===item)}
}
function parse(s){
  const marker=references(s)
  const show=/\b(?:look|face|facing|orient|stand|back to|your back)\b/.test(s)
  const verb=/\b(?:walk|advance|go|move|pass|cross|follow|forward|head|travel|proceed|continue|along|down|enter|past)\b/.test(s)
  const around=/\b(?:turn|spin|go|face|rotate) (?:yourself |directly )?(?:around|back|about|180|backwards)\b/.test(s)
  const relative=/\b(?:on|at) (?:your |the )?(?:left|right)\b/.test(s)
  const turn=s.match(/\b(left|right)\b/)
  const explicit=/\b(?:turn|take|make|rotate|bear|veer)\b/.test(s)
  const side=turn&&!relative&&(explicit||verb||show||turn.index===0)?(turn[1]==='left'?1:2):0
  const prior=side?s.slice(0,turn.index):''
  const late=side&&(/\b(?:first|second|third|fourth|1st|2nd|3rd|next|last|past|intersection|corner|end|until|at|when|after|forward|walk)\b/.test(prior)||
               /\b(?:left|right) (?:at|when|upon|after|once)\b/.test(s))
  const nth=({first:1,second:2,third:3,fourth:4,'1st':1,'2nd':2,'3rd':3,'4th':4})[
    (s.match(/\b(first|second|third|fourth|1st|2nd|3rd|4th)\b/)||[])[1]]||1
  const how=s.match(/\b(one|two|three|four|once|twice|thrice|[1-4])\b/)
  const n=how?(lex.numbers[how[1]]||Number(how[1])):0
  const end=/\b(?:end|deadend|wall|all the way|very last)\b/.test(s)&&!/\bon the wall\b/.test(s)
  const cross=/\b(?:intersection|junction|crossing|corner|openings?|crossroads?|turnoff)\b/.test(s)
  const prefix=side&&!late
  const follow=prefix&&/\b(?:right|left) (?:go|walk|forward|down|along|move|for|towards|enter|follow)\b/.test(s)
  if(around)return {literal:'LL'}
  if(prefix&&!follow)return {literal:(side===1?'L':'R').repeat(/\b(?:twice|two times)\b/.test(s)?2:1)}
  if(/^(?:there is|you will|you are|the goal|it is|this is|stop)\b/.test(s)&&!explicit)return null
  const vision=show&&!verb&&!late||(!verb&&explicit&&!side)
  if(!vision&&!verb&&!late&&!/^(?:one|two|three|four|to the|[1-4]|take)\b/.test(s))return null
  const type=vision?'face':n?'count':end?'end':marker.item?'object':cross?'cross':
    late?'branch':/\b(?:follow|along|down)\b/.test(s)?'end':'count'
  return {...marker,type,n:n||nth,side:late?side:0,first:prefix?side:0,
    reverse:/\b(?:back to|back against|back is|behind|away from|your back)\b/.test(s),
    past:/\b(?:past|pass|passing|beyond)\b/.test(s),
    visible:/\b(?:before|until you see|see the)\b/.test(s),
    directional:/\b(?:forward|continue|keep|past)\b/.test(s),
    now:late&&/\b(?:at the|from the|here|you are)\b/.test(s)}
}
function choices(cells,p,s,task,W){
  if(!task)return []
  if(task.literal)return [literal(cells,p,task.literal,W)]
  const out=[],c=cells[key(p)],direction=p[2]
  const spins=['','R','LL','L']
  const rich=!!(task.floor||task.wall)
  for(const k of [0,3,1,2]){
    if(task.first?k!==(task.first===1?3:1):(task.side||task.directional)&&k!==0)continue
    const d=add(direction,k),e=c.edges[d]
    const match=rich&&task.edge(e)
    const v=task.type==='face'
    let witness=false
    if(task.item){
      let edge=e
      for(let j=0;j<Object.keys(cells).length&&edge;j++){
        const target=cells[key(edge.next)]
        if(task.object(target)){witness=true;break}
        edge=target.edges[d]
      }
    }
    if(v&&!(witness||match))continue
    const spin=v&&task.reverse?(k+2)%4:k
    const first=literal(cells,p,spins[spin],W)
    if(!first)continue
    if(!task.first)first.cost=spins[spin].length*C.extraTurn
    if(rich&&!match&&!task.side)first.cost+=C.prior
    if(v){out.push(first);continue}
    const event=(cell,head,j,prev,ahead)=>{
      const left=cell.edges[add(head,-1)],right=cell.edges[add(head,1)]
      const side=task.side===1?left:task.side===2?right:null
      const available=!task.side||!!side
      const ok=(j>0||task.now)&&available
      switch(task.type){
        case 'count':return [true,ok]
        case 'end':return [!ahead,ok]
        case 'object':return [task.object(task.past?prev:task.visible&&ahead?cells[key(ahead.next)]:cell),ok]
        case 'branch':return [!rich||task.edge(side),ok]
        case 'cross':return [!!(left||right),ok]
        default:throw Error('predicate')
      }
    }
    const trail=play(cells,first.p,ordinal(task.n,task.side),event,W)
    const cand=chain(first,trail)
    if(cand)out.push(cand)
  }
  return out
}

// Dynamic programming keeps only the least cost hypothesis per end pose at each clause.
// No teacher reset. Unsupported clauses use the old blind parser or a marked omission.
function plan(cells,start,text,mode='full',source=cfg.weights){
  const W=controller(mode,source),notes=[]
  let layer=new Map([[start.join(','),{pose:start,cost:0,prev:null}]])
  for(const [line,q] of text.entries())for(const s of phrases(q)){
    const task=parse(s),next=new Map()
    for(const h of layer.values()){
      const p=h.pose
      const add=(v,kind,extra)=>{
        if(!v)return
        const cost=h.cost+v.cost+extra+C.unit*v.word.length
        const id=v.p.join(','),old=next.get(id)
        if(!old||old.cost>cost)next.set(id,{prev:h,pose:v.p,word:v.word,log:v.log,line,cost,kind})
      }
      for(const v of choices(cells,p,s,task,W))add(v,'event',0)
      const legacy=base.direct(base.predict(cells,p,[s],'ground')[0])
      if(legacy.length)add(literal(cells,p,legacy,W),'legacy',task?C.prior:C.secondary)
      add(empty(p),'skip',task||legacy.length?C.omit:0)
    }
    need(next.size&&next.size<=4*Object.keys(cells).length)
    layer=next
  }
  const best=[...layer.values()].reduce((x,y)=>x.cost<=y.cost?x:y)
  for(let node=best;node.prev;node=node.prev)
    notes.push({line:node.line,kind:node.kind,log:node.log})
  notes.reverse()
  const actions=text.map(()=>'')
  for(const {line,log} of notes)for(const [s,ev] of log){
    let u=s
    for(const e of ev){
      u=W[e][u]
      need(u!==1)
      actions[line]+=emit(u)
    }
    need(u===0||u===14||u===15)
  }
  return {actions,notes,cost:best.cost}
}


// A bounded, no-label switch based on support of a single changed clause.
// The strict switch keeps all unchanged suffix poses whenever a suffix is present.
const {project,reach}=require('./sail_project.cjs')
function edit(a,b){
  let row=Array.from({length:b.length+1},(_,j)=>j)
  for(const t of a){
    const next=[row[0]+1]
    for(let j=0;j<b.length;j++)next.push(Math.min(row[j]+Number(b[j]!==t),row[j+1]+1,next[j]+1))
    row=next
  }
  return row.at(-1)
}
function gate(cells,start,text,old,trial,source=cfg.weights){
  const changed=trial.actions.map((s,j)=>s===old[j]?-1:j).filter(j=>j>=0)
  if(changed.length!==1)return 'defer'
  const j=changed[0],s=old[j],t=trial.actions[j]
  if(!t.length||s===t||edit(s,t)>2)return 'defer'
  const segments=phrases(text[j])
  const group=trial.notes.filter(n=>n.line===j)
  if(segments.length!==1||group.length!==1||group[0].kind!=='event')return 'defer'
  const p=reach(cells,start,old.slice(0,j).join(''))
  const opts=choices(cells,p,segments[0],parse(segments[0]),controller('full',source))
  if(!opts.length)return 'defer'
  const values=opts.map(v=>v.cost+C.unit*v.word.length)
  const wins=opts.filter((v,k)=>values[k]===Math.min(...values))
  if(!wins.every(v=>v.word===t))return 'defer'
  const before=reach(cells,p,s),after=reach(cells,p,t)
  if(!before||!after)return 'defer'
  return before.join()===after.join()||!old.slice(j+1).join('').length?'strict':'local'
}
function build(blind,source=cfg.weights){
  need(JSON.stringify(source)===JSON.stringify(cfg.weights))
  const crypto=require('node:crypto')
  const motifs=['full','noTarget','noCount','neither']
  const methods=Object.fromEntries(motifs.map(mode=>[mode,[]])),switches=[]
  need(Object.keys(blind).sort().join(',')==='cells,routes')
  for(const row of blind.routes){
    need(Object.keys(row).sort().join(',')==='start,text')
    const {start,text}=row
    for(const m of motifs)methods[m].push(plan(blind.cells,start,text,m,source))
    const prior=base.predict(blind.cells,start,text,'ground').map(base.direct)
    const old=project(blind.cells,start,prior)
    switches.push(gate(blind.cells,start,text,old,methods.full.at(-1),source))
  }
  const input=crypto.createHash('sha256').update(JSON.stringify(blind)).digest('hex')
  return {input,methods,switches}
}
module.exports={controller,manual,emit,play,choices,phrases,parse,plan,edit,gate,build}
if(require.main===module){
  const fs=require('node:fs'),crypto=require('node:crypto'),[source,destination,readback]=process.argv.slice(2)
  const table=readback?JSON.parse(fs.readFileSync(readback,'utf8')):cfg.weights
  const raw=JSON.stringify(build(JSON.parse(fs.readFileSync(source,'utf8')),table))+'\n'
  fs.writeFileSync(destination,raw,{flag:'wx',mode:0o600})
  console.log(crypto.createHash('sha256').update(raw).digest('hex'))
}
