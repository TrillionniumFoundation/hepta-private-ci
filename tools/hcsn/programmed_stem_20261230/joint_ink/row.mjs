// Private in-memory stream. The child sees coordinates and physical fields only.
import fs from 'node:fs'
import vm from 'node:vm'
const code=fs.readFileSync('../joint_handheld/reader.js','utf8')+'\n'+fs.readFileSync('geometry.js','utf8')
const run=vm.runInThisContext('(()=>{'+code+'\nreturn {openReader,feature,shorten,imprint,segments,edited}})()')
const data=JSON.parse(fs.readFileSync(0,'utf8'))
const reader=run.openReader(new Uint8Array(Buffer.from(data.pen,'base64')))
const {paths,partial}=data
function verify(ok){if(!ok)throw new Error('feature mismatch')}
const out=new Float64Array(paths.length*866)
for(let i=0;i<paths.length;i++){
  const g=run.shorten(paths[i],partial),f=run.feature(reader,g,true)
  verify(f.length===866&&f.every(Number.isFinite))
  if(i<64){
    const image=run.imprint(run.segments(g))
    for(let j=0;j<2;j++){
      const gold=reader.read([...image],j?'plain':'full')
      const rank=f.slice(j*10,j*10+10).sort((a,b)=>b-a)
      verify(Math.abs(rank[0]-gold.score)<1e-12&&Math.abs(rank[0]-rank[1]-gold.margin)<1e-12)
    }
  }
  out.set(f,i*866)
}
process.stdout.write(Buffer.from(out.buffer))
