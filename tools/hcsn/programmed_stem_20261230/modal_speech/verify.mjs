import {openSpeech,checkIntervention} from './speech.mjs'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'

function check(x) { if(!x) throw new Error('speech check failed') }
const sha=x=>createHash('sha256').update(x).digest('hex')
const text=readFileSync(new URL('../modal_words/RESULTS.json',import.meta.url),'utf8')
check(sha(text)==='0a7045dca1b218d7e5000745b75c17bb22647a55d59e640e8f9b3cb3ae34c971')
const ref=JSON.parse(text)
const voice=await openSpeech()
check(voice.vocabulary.length===37 && voice.headSHA256===ref.head)
const expected=ref.signal.samples_and_wav_sha256
const base={authority:'DENY_ALL',external_actions:0}
const hypothesis=answer=>({...base,status:'hypothesis',answer})
const reason=status=>({...base,status,answer:null})
const prompts=['declined','conflict','budget','signature']
let calls=0,samples=0,exact=0
const mismatches=[]
for(let j=0;j<expected.length;j++) {
  const [spoken,length,hash]=expected[j]
  let answer
  if(j>=14 && j<28) answer=hypothesis(expected[j-14][0])
  if(j>=28 && j<32) answer=reason(prompts[j-28])
  if(answer) check(voice.canSpeak(answer))
  const out=answer ? voice.fromAnswer(answer) : voice.say(spoken)
  check(out.sampleRate===16000 && out.samples.length===length && out.wav.length===44+2*length)
  check(out.spoken===spoken && out.authority==='DENY_ALL' && out.external_actions===0)
  const v=new DataView(out.wav.buffer,out.wav.byteOffset,out.wav.byteLength)
  check(out.samples.every((x,i)=>x*32768===v.getInt16(44+2*i,true)))
  const actual=sha(out.wav)
  if(actual===hash) exact++
  else mismatches.push({spoken,actual})
  calls+=out.q24Calls
  samples+=length
}
check(calls===ref.signal.hia_calls_per_pass)
check(voice.canSpeak(reason('unwitnessed')))
check(sha(voice.fromAnswer(reason('unwitnessed')).wav)===expected[28][2])
const invalid=[hypothesis('Pine Crown'),hypothesis('青贝'),hypothesis(null),hypothesis('Please repeat'),
               {...hypothesis('Mira Lake'),authority:'ALLOW'},{...hypothesis('Mira Lake'),external_actions:1},
               {...hypothesis('Mira Lake'),external_actions:false},{...hypothesis('Mira Lake'),status:'conflict'},
               reason('ok'),reason('withdrawn'),reason('inactive'),reason('rejected')]
for(const x of invalid) {
  check(!voice.canSpeak(x))
  let rejected=false
  try {voice.fromAnswer(x)} catch {rejected=true}
  check(rejected)
}
const unsupported=['',' Mira','Mira ','Mira  Lake','Mira\nLake','Hello','Mira '.repeat(6),null]
for(const x of unsupported) {
  let rejected=false
  try {voice.say(x)} catch {rejected=true}
  check(rejected)
}
const intervention=checkIntervention()
console.log(JSON.stringify({referenceHead:ref.head,phrases:expected.length,exactWav:exact,
  mismatches,samples,calls,intervention,recordCases:19,badRecords:invalid.length,
  badStrings:unsupported.length},null,2))
check(!mismatches.length)
