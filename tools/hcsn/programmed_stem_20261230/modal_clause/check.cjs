'use strict'
// Keep the published renderer and marker modifications separately auditable.
const {readFileSync}=require('node:fs')
const {join}=require('node:path')
const {createHash}=require('node:crypto')
const read=p=>readFileSync(join(__dirname,p),'utf8')
const hash=s=>createHash('sha256').update(s).digest('hex')
const src=read('../modal_speech/speech.mjs')
const plan=read('PROTOCOL.json')
const port=read('voices.mjs')
if(hash(src)!=='d4a60e73addbd8dbf70e316b94b58a3b9322fdeee45af604f1f77a6bd4bbccda' ||
   hash(plan)!=='b3e1ee9ec833a50ea96de9557b77024b80ba59f5539a0b501e8de474ea0964d4' ||
   hash(read('../modal_preview/preview.mjs'))!=='99c42034f71b6d8cd0a92003a3f01ad11e4db367ad1a0ac7e981f277da41ba07')
  throw new Error('revision')
const original=src.slice(0,src.indexOf('function message(record)'))+
               src.slice(src.indexOf('// BEGIN MODEL'))
const prefix=original+'\nconst protocol='+plan+'\n'
const suffix=port.slice(prefix.length)
if(!port.startsWith(prefix) || !suffix.startsWith('// Two private images'))
  throw new Error('changed speech core or marker plan')
const detector='const rule='+JSON.stringify(JSON.parse(plan).detector)+'\n'
if(!read('clause.mjs').includes(detector)) throw new Error('changed rule')
