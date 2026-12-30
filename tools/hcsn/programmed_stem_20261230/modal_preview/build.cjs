'use strict'
// Regenerate the embedded state head, transducers and receiver from this tree.
const fs=require('node:fs')
const {join}=require('node:path')
const {inflateSync}=require('node:zlib')
const {createHash}=require('node:crypto')
const read=p=>fs.readFileSync(join(__dirname,p),'utf8')
const sha=p=>createHash('sha256').update(p).digest('hex')
const child=JSON.parse(read('../modal_family/CHILD.json'))
const patch=JSON.parse(read('../modal_state/COLUMNS.json'))
const raw=inflateSync(Buffer.from(child.f32le_zlib,'base64'))
const bytes=Buffer.from(patch.f32le,'base64')
const {replace}=require('../modal_state/layer.cjs')
const head=replace(raw,patch.start,bytes)
if(sha(raw)!==patch.source || sha(head)!=='578d074874169a945cf4fe51dbca0bcc4321656a0b9c42d593c758d222025014')
  throw new Error('unexpected frozen head')
const view=new DataView(head.buffer,head.byteOffset,head.byteLength)
const patterns=[],alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
let a=1,b=0,data=''
for(const v of head) {a=(a+v)%65521;b=(b+a)%65521}
for(let i=0;i<head.length;i+=4) {
  const value=view.getUint32(i,true)
  if(!patterns.includes(value)) patterns.push(value)
  data+=alphabet[patterns.indexOf(value)]
}
if(patterns.length!==38 || data.length!==25600) throw new Error('unexpected dictionary')
const contents=read('preview.mjs')
const key='// BEGIN GENERATED\n'
const split=contents.indexOf(key)
if(split<0) throw new Error('module delimiter')
let source=contents.slice(0,split+key.length)
source+='const headSHA256='+JSON.stringify(sha(head))+'\n'
source+='const checkValue='+(b*65536+a)+'\n'
source+='const patterns='+JSON.stringify(patterns)+'\n'
source+='const alphabet='+JSON.stringify(alphabet)+'\n'
source+='const packed=[\n'+data.match(/.{1,128}/g).map(x=>"  '"+x+"'").join(',\n')+"\n].join('')\n"
const p=JSON.parse(read('../modal_accept/PROTOCOL.json'))
source+='const protocol='+JSON.stringify({rules:p.rules,classes:p.classes})+'\n'

function append(name,path,fn) {
  const input=read(path)
  if(!input.includes('module.exports=')) throw new Error(path)
  const body=fn(input.slice(0,input.indexOf('module.exports=')))
  if(/require\(|module\.exports|eval\(/.test(body)) throw new Error(path)
  source+='\n// '+path+'\nconst '+name+'=(()=>{\n'+body.trimEnd()+'\n})()\n'
}
append('layer','../modal_state/layer.cjs',s=>s
  .replace(/function commands[\s\S]*?(?=\/\/ Two-event)/,'')
  .replace(/function compileColumn[\s\S]*?(?=\/\/ Compile projections)/,'')+
  'return {program,project,render,bound,query}')
append('host','../modal_state/media.cjs',s=>s+'return {media,samples,read}')
append('reader','../modal_accept/receiver.cjs',s=>s+'return {compile}')
append('readerPacket','../modal_accept/packet.cjs',s=>s.slice(0,s.indexOf('function verify'))+'return {split}')
if(process.argv.includes('--write')) fs.writeFileSync(join(__dirname,'preview.mjs'),source)
else if(contents!==source) throw new Error('embedded model changed')
