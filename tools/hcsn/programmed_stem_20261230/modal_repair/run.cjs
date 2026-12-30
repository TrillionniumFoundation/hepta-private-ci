'use strict'
const {readFileSync} = require('node:fs')
const {join} = require('node:path')
const {createHash} = require('node:crypto')
const {inflateSync} = require('node:zlib')
const {codebook,segments} = require('./book.cjs')
const api = require('./receiver.cjs')
const pins = {
  'modal_family/CHILD.json':'761b6a2d2f2bcd2dd5e8246d0ebf95e5a412d45a17bf860714484c36c4800d22',
  'modal_family/update.py':'51e9cce54cff0cb1fa0455909d6080e1f31b3505ba86843630a34e406ed0d959',
  'modal_spelling/__init__.py':'b0afe930a981e6c0010a31fd579f092f946e234b8973422f019a9303c2568d9e',
  'modal_spelling/build.py':'0afa4ebb5e188eadf0fada717281d96a855045396a5a6e67281421019a9150bc',
  'modal_spelling/alphabet.py':'494fec19922d1eebf93e85263031bebf9b6c07b4a69d38cad5bed05035429708'
}
const expected = 'c91b14faef82438767d59d89ff3a9485beb371d3215afec0180aef0e3835c63c'

function digest(x) { return createHash('sha256').update(x).digest('hex') }
function load() {
  const files = {}
  for (const [name,sha] of Object.entries(pins)) {
    const text = readFileSync(join(__dirname,'..',name),'utf8')
    if (digest(text)!==sha) throw new Error('unexpected source revision: '+name)
    files[name]=text
  }
  const child = JSON.parse(files['modal_family/CHILD.json'])
  if (child.schema!=='Hepta.Name.1' || child.sha256!==expected) throw new Error('unexpected head')
  const raw = inflateSync(Buffer.from(child.f32le_zlib,'base64'))
  if (digest(raw)!==expected) throw new Error('head digest mismatch')
  return {...codebook(raw,files['modal_spelling/alphabet.py']),segments}
}

function openReader() {
  const {read,marker,encode,fromAnswer,receive}=api.compile(load().cells)
  return Object.freeze({read,marker,encode,fromAnswer,receive})
}
module.exports = {openReader}
if (require.main===module) {
  const result=require('./experiment.cjs').run(load(),api)
  process.stdout.write(JSON.stringify(result,null,2)+'\n')
}
