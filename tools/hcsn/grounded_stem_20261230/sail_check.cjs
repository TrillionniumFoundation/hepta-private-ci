'use strict'
// Synthetic checks only. No access to the maps, test labels, or commands of the corpus.
const a=require('node:assert/strict'),crypto=require('node:crypto')
const {hia,parallel}=require('./compose_cell.cjs')
const {project,reach,encode}=require('./sail_project.cjs')
const {direct,execute}=require('./sail_front.cjs')
const W=require('./sail_weights.json').weights
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
function sample(){
  const cells={}
  for(let j=0;j<4;j++){
    const x=j%2,y=j>>1,edges=[]
    for(const [u,v] of [[x,y-1],[x+1,y],[x,y+1],[x-1,y]])
      edges.push(u<0||u>1||v<0||v>1?null:{next:[u,v],floor:'',wall:''})
    cells[x+','+y]={edges,id:String(j+1),item:''}
  }
  return cells
}
function distance(a,b){
  const d=Array.from({length:a.length+1},(_,i)=>[i])
  for(let j=1;j<=b.length;j++)d[0][j]=j
  for(let i=1;i<=a.length;i++)for(let j=1;j<=b.length;j++)
    d[i][j]=Math.min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+Number(a[i-1]!==b[j-1]))
  return d[a.length][b.length]
}
function visit(cells,p,word){
  let [x,y,d]=p
  for(const t of word){
    if(t==='F'){
      x+=[0,1,0,-1][d]
      y+=[-1,0,1,0][d]
    }else d=(d+(t==='L'?3:1))%4
    if(!cells[x+','+y])return undefined
  }
  return cells[x+','+y].id
}
function words(n){
  let layer=[''],all=layer
  for(let i=0;i<n;i++){
    layer=layer.flatMap(w=>['F'+w,'L'+w,'R'+w])
    all=all.concat(layer)
  }
  return all
}
function run(){
  const cells=sample(),op=hia()
  let paths=0,projections=0,untouched=0
  for(let d=0;d<4;d++){
    const start=[0,0,d]
    for(const w of words(5)){
      const code=encode(w),out=execute(cells,start,code,W)
      const states=parallel(W,[7,...code],op.compose).map(row=>row[d])
      a.equal(direct(code),w)
      a.equal(out.actions,w)
      a.equal(states.at(-1),out.p[2])
      let expand=''
      code.forEach((t,j)=>{if(t<3)expand+='FLR'[t].repeat(1+(states[j]>>2))})
      a.equal(expand,w)
      paths++
    }
    for(const w of words(2))for(const goal of [undefined,'1','2','3','4']){
      const ans=project(cells,start,[w],goal).join('')
      const k=distance(w,ans)
      const valid=v=>{const id=visit(cells,start,v);return !!id&&(!goal||goal===id)}
      a(valid(ans))
      if(valid(w)){a.equal(ans,w);untouched++}
      // A closer edit must have length < |w|+k. Search all such words.
      if(k>0)for(const v of words(w.length+k-1))if(valid(v))a(distance(w,v)>=k)
      projections++
    }
  }
  const start=[0,1,1],truth='F',draft='FF'
  const repaired=project(cells,start,[draft]).join('')
  a.equal(repaired,'FLF')
  a(distance(truth,draft)<distance(truth,repaired))
  const misnamed=project(cells,start,[truth],'2').join('')
  a(truth!==misnamed)
  a(reach(cells,start,truth)&&reach(cells,start,misnamed))
  return {paths,projections,untouched,reference:sha(JSON.stringify(W)),hiaSubset:op.report(),
    negative:{truth,draft,repaired,misnamed}}
}
module.exports={run}
if(require.main===module)console.log(JSON.stringify(run()))
