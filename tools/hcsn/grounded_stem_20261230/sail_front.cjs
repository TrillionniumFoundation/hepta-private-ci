'use strict'
// Only the hand-assigned dictionary, public scene, initial pose and instructions reach this module.
const config=require('./sail_weights.json'),V=config.vote
const key=p=>p[0]+','+p[1],heading=(d,t)=>(4+d+t)%4
const turnCost=t=>Math.min(t,4-t)
const turn=t=>[[],[2],[6],[1]][t]
const normalize=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim()
 .replace(/\b(?:foward|fwd|forwards|foreward|ahead)\b/g,'forward')
 .replace(/\b(?:wlak|walking)\b/g,'walk').replace(/\brt\b/g,'right')
 .replace(/\b(?:turning|turned)\b/g,'turn').replace(/\b(?:straight|directly forward)\b/g,'forward')
 .replace(/\b(?:take|make) (?:a |an )?(left|right) turn\b/g,'turn $1')
const place=s=>(s.match(/\b(?:position|pos|p|point|place|spot|number|station|location) (?:number )?([1-9])\b/)||[])[1]
const find=(s,dict)=>Object.keys(dict).find(k=>(' '+s+' ').includes(' '+k+' '))
function tags(s){
  const tag=k=>config[k][find(s,config[k])]
  return {id:place(s),item:tag('item'),floor:tag('floor'),wall:tag('wall')}
}
function amount(s){
  const plain=s.replace(/\b(?:position|pos|point|spot|place|location|number|p) [0-9]+\b/g,'')
  const w=plain.match(/\b(once|twice|thrice|one|two|three|four|five|six|seven|eight|nine|ten|[1-9]|10)\b/)
  return w?(config.numbers[w[1]]||Number(w[1])):0
}
function repeat(op,n){
  const out=[]
  while(n>0){
    const k=Math.min(n,4)
    if(k>1)out.push(k+1)
    out.push(op)
    n-=k
  }
  return out
}
function ray(cells,p,d){
  const v=[]
  for(let j=0;j<Object.keys(cells).length;j++){
    const e=cells[key(p)].edges[d]
    if(!e)break
    const cell=cells[key(e.next)]
    v.push({cell,floor:e.floor,wall:e.wall,at:e.next})
    p=e.next
  }
  return v
}
function corners(c,d){
  return [heading(d,1),heading(d,-1)].filter(v=>c.edges[v]).length
}
function options(s,cells,p,ground){
  const {item,floor,wall}=tags(s)
  const end=/\b(?:end|deadend|wall|all the way|very last)\b/.test(s)&&!/\b(?:pictures|painting|on the wall)\b/.test(s)
  const branch=/\b(?:intersections?|junction|crossing|corner|branch|opening|crossroad|crossroads|turnoff)\b/.test(s)
  const straight=/\b(?:forward|continue|keep|past)\b/.test(s)
  const past=/\b(?:pass|past|passing|beyond)\b/.test(s)
  const side=s.match(/\b(left|right)\b/)
  const direction=side?(side[1]==='left'?3:1):0
  const sidePos=side?side.index:Infinity
  const before=s.slice(0,sidePos)
  const relative=/\b(?:on|at|to) (?:your |the )?$/.test(before)&&
    !/\b(?:turn|take|go|make|move) (?:to )?(?:your |the |a )?$/.test(before)
  const turnVerb=/\b(?:turn|make|take|rotate|veer|bear)\b/.test(s)
  const forward=/\b(?:go|move|travel|walk|follow|proceed|advance|continue|head|forward|pass|take|cross|down|along|keep|enter)\b/.test(s)
  const face=/\b(?:face|look|facing|orient|turn|stand)\b/.test(s)
  if(/\b(?:turn|spin|go|face|rotate) (?:yourself |directly )?(?:around|backwards|back|about|180)\b/.test(s))return [6]
  if(/^(?:you (?:are|will|should)|it is|here|this is|the (?:end|goal)|there is|stop|finish|remain)\b/.test(s)&&!turnVerb)return []
  let prefixTurn=0,postTurn=0
  if(direction&&(!relative||turnVerb)){
    if(!turnVerb&&!forward&&!face&&!/^(?:left|right)\b/.test(s))return []
    const later=/\b(?:at|until|past|intersection|corner|end|first|next|second|opening|when|after)\b/.test(before)||
      /\b(?:left|right) (?:at|when|after|upon)\b/.test(s)||
      (/\b(?:go|move|walk|forward|continue|follow|travel)\b/.test(before)&&turnVerb&&
       !/\b(?:go|move|walk) (?:to )?(?:your |the )?$/.test(before))
    const follow=/\b(?:left|right) (?:and )?(?:go|forward|along|continue|down|walk|move|for|follow|advance)\b/.test(s)
    if(later)postTurn=direction
    else if(follow)prefixTurn=direction
    else if(/\b(?:twice|180|two times)\b/.test(s))return repeat(direction===3?1:2,2)
    else return turn(direction)
  }
  const target=face&&!forward&&!postTurn
  if(!target&&!forward&&!postTurn&&!/^(?:one|two|three|four|[1-9]|to the|down the)\b/.test(s))return []
  const n=target?0:amount(s),d0=p[2]
  const at=(c)=>Boolean(item&&c.item===item)
  const on=(e)=>Boolean(e&&((floor&&e.floor===floor)||(wall&&e.wall===wall)))
  const desired=Boolean(item||floor||wall)
  if(!ground)return [...turn(prefixTurn),...repeat(0,target?0:n||1),...turn(postTurn)]
  const here=cells[key(p)]
  if(postTurn&&!n&&here.edges[heading(d0,postTurn)]&&
     (at(here)||(!here.edges[d0]&&end)))return turn(postTurn)
  let winner=null
  function consider(score,code){if(!winner||score>winner.score)winner={score,code}}
  for(const t of [0,3,1,2]){
    if(prefixTurn?t!==prefixTurn:((straight||postTurn)&&t!==0))continue
    const d=heading(d0,t),r=ray(cells,p,d)
    if(!r.length)continue
    const head=(floor&&floor===r[0].floor?V.floor:0)+(wall&&wall===r[0].wall?V.wall:0)
    const offset=(prefixTurn?0:-V.rotation*turnCost(t))+(straight&&t===0?V.front:0)+head
    if(target){
      let i=r.findIndex(v=>at(v.cell))
      if(desired&&i<0&&head===0)continue
      let look=t
      if(/\b(?:behind|back to|away from)\b/.test(s))look=heading(t,2)
      consider(offset+(i<0?0:V.face-i),turn(look))
      continue
    }
    let hits=0
    for(let i=0;i<r.length;i++){
      const k=i+1,c=r[i].cell
      const sideEdge=postTurn?c.edges[heading(d,postTurn)]:null
      const cross=corners(c,d)>0
      if(sideEdge)hits++
      let score=offset-V.near*k
      if(n)score+=k===n?V.exact:-V.exact*Math.abs(k-n)
      if(!n){
        if(end&&!c.edges[d])score+=V.end
        if(branch&&cross)score+=V.branch
        if(at(c)&&!past)score+=V.known
        if(past&&i&&at(r[i-1].cell))score+=V.known
        if(item&&i+1<r.length&&at(r[i+1].cell)&&/\b(?:see|before)\b/.test(s))score+=V.visible
        if((floor||wall)&&c.edges.some((edge,j)=>j!==heading(d,2)&&on(edge))&&!on(r[i]))score+=V.visible
        if(!end&&!branch&&!desired&&!postTurn&&/\b(?:down|follow|along)\b/.test(s)&&k===r.length)score+=V.next
      }
      if(postTurn&&sideEdge)score+=V.turn+Number(on(sideEdge))*V.open+Number(hits===(/\bsecond\b/.test(s)?2:1))*V.next
      consider(score,[...turn(t),...repeat(0,k),...turn(postTurn)])
    }
  }
  if(winner)return winner.code
  return target?[]:[...turn(prefixTurn),...repeat(0,n||1),...turn(postTurn)]
}
function boundary(s){
  return normalize(s).split(/\s+(?:then|and then|and|now|next)\s+(?=(?:go|move|turn|walk|face|take|make|travel|forward|continue|proceed|follow|look|stop|keep|head|rotate|turn|at)\b)/)
}
function lexical(s){
  return (normalize(s).match(/\b(?:forward|left|right|go|walk|move)\b/g)||[])
    .map(t=>t==='left'?1:t==='right'?2:0)
}
function execute(cells,p,codes,W){
  let [x,y,d]=p,s=d,actions='',crashes=0
  for(const t of codes){
    const k=(s>>2)+1,prior=s&3
    s=W[t][s]
    d=s&3
    if(t===0){
      actions+='F'.repeat(k)
      for(let j=0;j<k;j++){
        const e=cells[x+','+y].edges[prior]
        if(e)[x,y]=e.next
        else crashes++
      }
    }else if(t===1||t===2)actions+=(t===1?'L':'R').repeat(k)
    else if(t===6)actions+='LL'
  }
  return {p:[x,y,d],actions,crashes}
}
function direct(code){
  let n=1,a=''
  for(const t of code){
    if(t<3)a+='FLR'[t].repeat(n)
    if(t===6)a+='LL'
    n=t>=3&&t<=5?t-1:1
  }
  return a
}
function predict(cells,start,text,method){
  const code=[]
  let p=start
  for(const line of text){
    let commands=[]
    for(const s of boundary(line)){
      const chunk=method==='lexical'?lexical(s):options(s,cells,p,method==='ground')
      commands.push(...chunk)
      if(method==='ground')p=execute(cells,p,chunk,config.weights).p
    }
    code.push([...commands,7])
  }
  return code
}
module.exports={predict,execute,direct,goal:text=>place(normalize(text.join(' ')))}
