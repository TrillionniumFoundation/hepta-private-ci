import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {openClause} from './clause.mjs'
import {counterfactuals} from './voices.mjs'
import {detect,pcm} from './signal.mjs'
import {openSpeech} from '../modal_speech/speech.mjs'
import {openPreview} from '../modal_preview/preview.mjs'

function check(x) { if(!x) throw new Error('clause audit') }
const digest=x=>createHash('sha256').update(x).digest('hex')
function loadJSON(path,expected) {
  const text=readFileSync(new URL(path,import.meta.url),'utf8')
  check(digest(text)===expected)
  return JSON.parse(text)
}
const cfg=loadJSON('PROTOCOL.json','b3e1ee9ec833a50ea96de9557b77024b80ba59f5539a0b501e8de474ea0964d4')
const ledger=loadJSON('../modal_words/RESULTS.json','0a7045dca1b218d7e5000745b75c17bb22647a55d59e640e8f9b3cb3ae34c971').signal.samples_and_wav_sha256
const history=loadJSON('../modal_words/FRESH.json','1812e14cd1d607caeec0f27c15f5f13bc827bf3c0cfb765c5b3c5e88e87ebe9e')
const chain=await openClause(),voice=await openSpeech(),preview=await openPreview()
const candidate=answer=>({status:'hypothesis',authority:'DENY_ALL',external_actions:0,answer})
const tags=wav=>detect(wav,cfg.detector)
const names=ledger.slice(0,14).map(x=>x[0])
const packets=[]
const unknown=r=>r.status==='unknown' && r.label===null
const heard={}
for(const key of ['phrases','words']) {
  const byWave=new Map()
  for(let j=0;j<14;j++) {
    check(names[j].toLowerCase()===history.order[j])
    byWave.set(ledger[j][2],history.scopes[key].main.heard[j])
  }
  heard[key]=wav=>byWave.get(digest(wav))
}
const result={changedFloats:chain.changedFloats,bodyHashes:0,joinedHashes:0,
              markerHashes:[],calls:{},negativeTags:{},transmission:{},channel:{}}
for(let j=0;j<14;j++) {
  const packet=chain.send(candidate(names[j]))
  check(digest(packet.body)===ledger[j][2])
  result.bodyHashes++
  const joined=voice.fromAnswer(candidate(names[j])).wav
  check(digest(joined)===ledger[j+14][2])
  result.joinedHashes++
  const combined=pcm(chain.combine(packet))
  const marks=[digest(packet.first),digest(packet.last)]
  if(j===0) result.markerHashes=marks
  check(marks.every((v,k)=>v===result.markerHashes[k]))
  let pos=0
  for(const raw of [packet.first,packet.body,packet.last]) {
    const a=pcm(raw)
    check(a.every((x,i)=>x===combined[pos+i]))
    pos+=a.length
  }
  check(pos===combined.length)
  check(tags(packet.first) && tags(packet.last))
  result.negativeTags.bare=(result.negativeTags.bare||0)+Number(tags(packet.body))
  packets.push(packet)
}
for(const key of ['phrases','words']) {
  const old=history.scopes[key].main
  const q={archivedJoinedExact:old.marked,archivedBareExact:old.plain,
           agreement:0,wrong:0,unknown:0,oldBareInsteadOfMarked:0}
  for(let j=0;j<14;j++) {
    const x=await chain.receive(packets[j],heard[key])
    if(unknown(x)) q.unknown++
    else if(x.status==='hypothesis' && x.label===names[j]) q.agreement++
    else q.wrong++
    if(old.heard[j+14]===history.order[j]) q.oldBareInsteadOfMarked++
  }
  result.calls[key]=q
}
const counters=counterfactuals()
result.negativeTags.substitutedOnset=tags(counters.stop)
result.negativeTags.substitutedVowel=tags(counters.otherVowel)
const failed=[]
for(const word of voice.vocabulary) {
  if(word!=='maybe' && tags(voice.say(word).wav)) failed.push(word)
}
result.negativeTags.otherWords={n:36,accepted:failed}
result.originalAlone=tags(voice.say('Maybe').wav)

function disturb(raw,rate,seed) {
  const x=pcm(raw),n=Math.floor(x.length/rate)
  const y=new Uint8Array(44+2*n)
  y.set(raw.subarray(0,44))
  const d=new DataView(y.buffer)
  d.setUint32(4,y.length-8,true);d.setUint32(40,2*n,true)
  const {limit,noisePeak}=cfg.channel
  for(let i=0;i<n;i++) {
    const t=i*rate,j=Math.floor(t),w=t-j
    seed=(Math.imul(1664525,seed)+1013904223)>>>0
    const noise=noisePeak*(2*seed/4294967296-1)
    const a=x[j]*(1-w)+(x[j+1]||0)*w+noise
    d.setInt16(44+2*i,Math.round(Math.max(-limit,Math.min(limit,a))),true)
  }
  return y
}
const sample=packets[0]
for(const rate of cfg.channel.rateFactors) {
  const s={trials:cfg.channel.seeds,first:0,last:0,either:0,both:0}
  for(let j=0;j<s.trials;j++) {
    const a=tags(disturb(sample.first,rate,j+1400))
    const b=tags(disturb(sample.last,rate,j+2400))
    s.first+=Number(a);s.last+=Number(b);s.either+=Number(a||b);s.both+=Number(a&&b)
  }
  result.channel[rate]=s
}
const denied=preview.emit({status:'rejected',authority:'DENY_ALL',external_actions:0})
const flags=['noListener','noTags','noBody','noCue','onlyOneDomain','noReference',
             'oppositeState','bodySwitched','cueSwitched','oneTagLeft','oneTagRight','coherentReplacement']
for(const k of flags) result.transmission[k]={n:0,sameCandidate:0,wrongCandidate:0,unknown:0}
for(let j=0;j<14;j++) {
  const p=packets[j],other=packets[(j+1)%14]
  const oneBit=p.body.slice();oneBit[60]^=1
  const trials=[p,{...p,first:null,last:null},{...p,body:null},{...p,cue:null},
      {...p,cue:{ink:p.cue.ink,svg:p.cue.svg}},{...p,body:oneBit},{...p,cue:denied},
      {...p,body:other.body},{...p,cue:other.cue},{...p,last:null},{...p,first:null},
      {...p,body:other.body,cue:other.cue}]
  for(let i=0;i<trials.length;i++) {
    const r=await chain.receive(trials[i],i===0?null:heard.phrases)
    const bin=result.transmission[flags[i]]
    check(r.authority==='DENY_ALL' && r.external_actions===0)
    bin.n++
    if(unknown(r)) bin.unknown++
    else {
      check(r.status==='hypothesis')
      if(r.label===names[j]) bin.sameCandidate++
      else bin.wrongCandidate++
    }
  }
}
for(const k of flags.slice(0,9)) check(result.transmission[k].unknown===14)
for(const invalid of [{},candidate('Pine Crown'),candidate('青贝'),{...candidate('Mira Lake'),external_actions:1},
    {...candidate('Mira Lake'),authority:'ALLOW'},{...candidate('Mira Lake'),status:'rejected'}]) {
  let failed=false
  try {chain.send(invalid)} catch {failed=true}
  check(failed)
}
result.invalid=6
console.log(JSON.stringify(result,null,2))
