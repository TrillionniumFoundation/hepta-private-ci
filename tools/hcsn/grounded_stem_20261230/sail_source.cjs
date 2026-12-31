'use strict'
// Private input splitter. No policy or predictions here. Never publish the input or split files.
const fs=require('node:fs'),crypto=require('node:crypto'),a=require('node:assert/strict')
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
const rev='275e90c1243e81f6fe9ed8f11c20928eec45e2e6'
const key=p=>p[0]+','+p[1]
function readMap(xml,name){
  const attrs=s=>Object.fromEntries(Array.from(s.matchAll(/([a-z0-9]+)\s*=\s*"([^"]*)"/gi),m=>[m[1],m[2]]))
  const header=attrs(xml.match(/<map\b[^>]*>/)[0]),cells={}
  a.equal(header.name.toLowerCase(),name)
  const orient=['xplus','xminus','yplus','yminus'].map(k=>Number(header[k])/90)
  a.deepEqual(orient.slice().sort(),[0,1,2,3])
  for(const [tag] of xml.matchAll(/<node\b[^>]*>/g)){
    const h=attrs(tag),p=[Number(h.x),Number(h.y)],j=key(p)
    a(p.every(Number.isInteger)&&!Object.hasOwn(cells,j))
    cells[j]={id:h.id||'',item:h.item||'',edges:[null,null,null,null]}
  }
  for(const [tag] of xml.matchAll(/<edge\b[^>]*>/g)){
    const h=attrs(tag)
    for(const [u,v] of [[h.node1,h.node2],[h.node2,h.node1]]){
      const p=u.split(',').map(Number),q=v.split(',').map(Number)
      const dx=q[0]-p[0],dy=q[1]-p[1]
      a(Math.abs(dx)+Math.abs(dy)===1&&cells[key(p)]&&cells[key(q)],'edge')
      const d=orient[dx>0?0:dx<0?1:dy>0?2:3]
      a(!cells[key(p)].edges[d])
      cells[key(p)].edges[d]={next:q,wall:h.wall||'',floor:h.floor||''}
    }
  }
  return cells
}
function parse(line,cells){
  const tokens=line.split(';').map(v=>v.trim()).filter(Boolean),poses=[]
  let action=''
  for(let i=0;i<tokens.length;i++){
    const m=/^(?:(FORWARD|LEFT|RIGHT)(?:\[I\])?)?\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*\)$/.exec(tokens[i])
    a(m&&Boolean(m[1])===(i<tokens.length-1),'step syntax')
    const p=[+m[2],+m[3],+m[4]/90]
    a(cells[key(p)]&&[0,1,2,3].includes(p[2]),'position')
    poses.push(p)
    if(m[1])action+=m[1][0]
  }
  a(poses.length>0)
  return {poses,action}
}
function split(name,raw,xml){
  a(['jelly','l','grid'].includes(name))
  const cells=readMap(xml,name),routes=[],labels=[]
  for(const record of raw.replace(/\r/g,'').trim().split(/\n[ \t]*\n+/)){
    const lines=record.split('\n')
    a(lines.length>=4&&lines.length%2===0,'record')
    a(lines[1].split(/\s+/).some(s=>s.toLowerCase()==='map='+name),'map mismatch')
    // No copying the row header, source identity, target properties, or intermediate poses.
    const text=[],truth=[]
    for(let i=2;i<lines.length;i+=2){
      a(lines[i].trim().length>0)
      text.push(lines[i])
      truth.push(parse(lines[i+1],cells))
    }
    routes.push({start:truth[0].poses[0],text})
    labels.push(truth)
  }
  const blind={cells,routes}
  const ref={labels,input:sha(JSON.stringify(blind)),
    source:{rev,name,raw:sha(raw),xml:sha(xml),routes:routes.length}}
  return {blind,ref}
}
module.exports={split,readMap}
if(require.main===module){
  const [name,raw,xml,x,y]=process.argv.slice(2)
  const {blind,ref}=split(name,fs.readFileSync(raw,'utf8'),fs.readFileSync(xml,'utf8'))
  for(const [p,obj] of [[x,blind],[y,ref]])fs.writeFileSync(p,JSON.stringify(obj)+'\n',{flag:'wx',mode:0o600})
  console.log(JSON.stringify({input:ref.input,source:ref.source}))
}
