'use strict'
// Verify the original authoring files and regenerate the module data.
const fs=require('node:fs')
const {join}=require('node:path')
const {inflateSync}=require('node:zlib')
const {createHash}=require('node:crypto')
const read=p=>fs.readFileSync(join(__dirname,p),'utf8')
const hash=p=>createHash('sha256').update(p).digest('hex')
const pins={
  "modal_voice/source.py": "7c170c5a064a555f3e5da0fa4ad513fdf82eba51625c68d986bf94b22ed891cd",
  "modal_words/tract.py": "298c89ae7acd411ea74070eaee9c47a95e929e167fa87df4be2d99ca057627ce",
  "modal_words/__init__.py": "89cf2ee9ee9135c21ea3952c03a4558993242365122ea69f63761e50953153dc",
  "modal_words/HEAD.json": "a88565554793cf406a998460c37515a3124b69dff8bcfd0d2cea5bd337cd310c",
  "modal_words/build.py": "aef99d0794b7c6fb94bad686e27f346bc472f655b557038d44ae5423c2d342dd"
}
const files={}
for(const [k,v] of Object.entries(pins)) {
  files[k]=read('../'+k)
  if(hash(files[k])!==v) throw new Error('source revision')
}
const ph={}
for(const key of ['modal_voice/source.py','modal_words/tract.py'])
  for(const m of files[key].matchAll(/^    '([A-Za-z]+)':\s+\(([0-9, ]+)\),$/gm))
    ph[m[1]]=m[2].split(',').map(Number)
const s=files['modal_words/__init__.py']
const names=Array.from(s.split('NAMES_EN = (')[1].split(')')[0].matchAll(/'([^']+)'/g),x=>x[1])
const fields=s.split('MESSAGES = {')[1].split('}')[0]
const messages=Object.fromEntries(Array.from(fields.matchAll(/'([^']+)': '([^']+)'/g),x=>[x[1],x[2]]))
const dict=JSON.parse(files['modal_words/HEAD.json'])
const raw=inflateSync(Buffer.from(dict.f32le_zlib,'base64'))
const prefix=Uint8Array.from(dict.words.join(' ')+'\n',x=>x.charCodeAt(0))
const all=new Uint8Array(prefix.length+raw.length)
all.set(prefix);all.set(raw,prefix.length)
if(hash(all)!==dict.sha256 || raw.length!==98304) throw new Error('word image')
const patterns=[],alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
const view=new DataView(raw.buffer,raw.byteOffset,raw.byteLength)
let data='',a=1,b=0
for(let i=0;i<raw.length;i+=4) {
  const x=view.getUint32(i,true)
  if(!patterns.includes(x)) patterns.push(x)
  data+=alphabet[patterns.indexOf(x)]
}
for(const z of raw) {a=(a+z)%65521;b=(b+a)%65521}
if(patterns.length!==19 || data.length!==24576 || Object.keys(ph).length!==37 ||
   names.length!==14 || Object.keys(messages).length!==5) throw new Error('dictionary')
const before=read('speech.mjs'),key='// BEGIN MODEL\n'
if(!before.includes(key)) throw new Error('module boundary')
let src=before.slice(0,before.indexOf(key)+key.length)
src+='const words='+JSON.stringify(dict.words)+'\n'
src+='const phones='+JSON.stringify(Object.values(ph))+'\n'
src+='const names='+JSON.stringify(names)+'\n'
src+='const messages='+JSON.stringify(messages)+'\n'
src+="const expectedHead='"+dict.sha256+"'\n"
src+='const dictionary='+JSON.stringify(patterns)+'\n'
src+='const checkValue='+(65536*b+a)+'\n'
src+='const packed=[\n'+data.match(/.{1,128}/g).map(z=>"  '"+z+"'").join(',\n')+"\n].join('')\n"
if(process.argv.includes('--write')) fs.writeFileSync(join(__dirname,'speech.mjs'),src)
else if(src!==before) throw new Error('module data mismatch')
