'use strict'
// Product of a public map and a candidate word. No corpus or reference is imported.
const moves='FLR'
function transition(cells,p,t){
  const [x,y,d]=p
  if(t==='F'){
    const e=cells[x+','+y].edges[d]
    return e?[...e.next,d]:null
  }
  return [x,y,(d+(t==='L'?3:1))%4]
}
function reach(cells,p,word){
  for(const t of word){
    p=transition(cells,p,t)
    if(!p)break
  }
  return p
}
function project(cells,start,parts,goal){
  const allowed=p=>p&&(!goal||cells[p[0]+','+p[1]].id===goal)
  const word=parts.join(''),n=word.length
  if(allowed(reach(cells,start,word)))return [...parts]
  const anchor=parts.flatMap((s,j)=>Array(s.length).fill(j))
  const base=1+8*(n+4*Object.keys(cells).length)
  // Dijkstra. Equal costs are broken by discovery order, with movement order F,L,R.
  const heap=[],best=new Map()
  let serial=0
  const before=(u,v)=>u.dist<v.dist||u.dist===v.dist&&u.serial<v.serial
  function add(i,p,dist,prev,op){
    if(!p)return
    const k=i+':'+p.join(',')
    if(best.has(k)&&best.get(k)<=dist)return
    best.set(k,dist)
    const u={i,p,dist,prev,op,k,serial:serial++}
    let j=heap.length
    while(j>0&&before(u,heap[(j-1)>>1])){
      heap[j]=heap[(j-1)>>1]
      j=(j-1)>>1
    }
    heap[j]=u
  }
  function pop(){
    const root=heap[0],v=heap.pop()
    if(!heap.length)return root
    let j=0
    while(j*2+1<heap.length){
      let k=j*2+1
      if(k+1<heap.length&&before(heap[k+1],heap[k]))k++
      if(before(v,heap[k]))break
      heap[j]=heap[k]
      j=k
    }
    heap[j]=v
    return root
  }
  add(0,start,0,null,'')
  while(heap.length){
    const u=pop()
    if(best.get(u.k)!==u.dist)continue
    const {i,p,dist}=u
    if(i===n&&allowed(p)){
      const out=parts.map(()=>'')
      for(let z=u;z.prev;z=z.prev)if(z.op){
        const j=anchor[z.prev.i]??(parts.length-1)
        out[j]=z.op+out[j]
      }
      return out
    }
    for(const t of moves){
      const q=transition(cells,p,t)
      if(!q)continue
      if(i<n)add(i+1,q,dist+(word[i]===t?0:base+5),u,t)
      add(i,q,dist+base+(t==='F'?2:1),u,t)
    }
    if(i<n)add(i+1,p,dist+base+8,u,'')
  }
  if(goal)return project(cells,start,parts,undefined)
  throw Error('zero-length route should be feasible')
}
function encode(s){
  const code=[]
  for(let i=0;i<s.length;){
    let n=1
    while(n<4&&s[i+n]===s[i])n++
    if(n>1)code.push(n+1)
    code.push(moves.indexOf(s[i]))
    i+=n
  }
  return code.concat(7)
}
module.exports={transition,reach,project,encode}
