'use strict'
const {readFileSync} = require('node:fs')
const {join} = require('node:path')
const {createHash} = require('node:crypto')
const {inflateSync} = require('node:zlib')
const layer = require('./layer.cjs')
const host = require('./media.cjs')
const digest=x=>createHash('sha256').update(x).digest('hex')
const text=name=>readFileSync(join(__dirname,name),'utf8')
function load() {
  const child=JSON.parse(text('../modal_family/CHILD.json'))
  const p=JSON.parse(text('COLUMNS.json'))
  const raw=inflateSync(Buffer.from(child.f32le_zlib,'base64'))
  const patch=Buffer.from(p.f32le,'base64')
  if(child.schema!=='Hepta.Name.1' || p.schema!=='Hepta.StateColumns.1' ||
     p.source!=='c91b14faef82438767d59d89ff3a9485beb371d3215afec0180aef0e3835c63c' ||
     p.columns_sha256!=='6b12860dd91bcf918ccb772db6fa4e3b47282181e0cb04ce792fc2d96fbd7a4a' ||
     p.result!=='578d074874169a945cf4fe51dbca0bcc4321656a0b9c42d593c758d222025014' ||
     p.start!==14 || JSON.stringify(p.shape)!=='[6,10,20]' ||
     child.sha256!==p.source || digest(raw)!==p.source ||
     patch.length!==4800 || digest(patch)!==p.columns_sha256) throw new Error('input')
  const head=layer.replace(raw,p.start,patch)
  if(digest(head)!==p.result) throw new Error('output')
  return {raw,patch,head}
}
function openOutput() {
  const {head}=load()
  const scores=layer.project(head)
  if(layer.bound(scores).guaranteedPPM<=180000) throw new Error('margin')
  return record=>{
    const q=layer.query(record), {rows,margin}=layer.render(scores,q)
    if(!(margin>.18)) throw new Error('threshold')
    return host.media(rows)
  }
}
module.exports={openOutput}
if(require.main===module) {
  const {raw,patch}=load()
  const abc=text('../modal_spelling/alphabet.py')
  if(digest(abc)!=='494fec19922d1eebf93e85263031bebf9b6c07b4a69d38cad5bed05035429708' ||
     digest(text('../modal_repair/book.cjs'))!=='ab69bdc7934eed9c9db4eb5052f8c388f9370237d0efd65de2b7cbe66bbdc205')
    throw new Error('reference')
  const {cells}=require('../modal_repair/book.cjs').codebook(raw,abc)
  const r=require('./experiment.cjs').run(raw,patch,cells,layer,host)
  process.stdout.write(JSON.stringify(r,null,2)+'\n')
}
