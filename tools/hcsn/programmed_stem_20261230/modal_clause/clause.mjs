import {openPreview} from '../modal_preview/preview.mjs'
import {createVoices} from './voices.mjs'
import {detect,pcm,combine} from './signal.mjs'

const policy=Object.freeze({authority:'DENY_ALL',external_actions:0})
const unknown=()=>({...policy,status:'unknown',label:null})
const equal=(x,y)=>typeof y==='string' ? x===y :
    x instanceof Uint8Array && x.length===y.length && x.every((v,i)=>v===y[i])
const rule={"blockSamples":160,"activeRmsRatio":0.11,"mergeOffBlocks":2,"minGroup":3,"firstMs":[240,390],"secondMs":[140,280],"gapMs":[50,150],"correlationMin":0.44,"lagSamples":[70,160],"vowelWindowMs":[110,30],"brightHz":[1900,3000],"lowHz":[800,1750],"minBrightOverLow":1}

export async function openClause() {
  const cues=await openPreview(),voices=createVoices()
  function send(record) {
    if(!record || record.authority!=='DENY_ALL' || record.external_actions!==0 ||
       record.status!=='hypothesis') throw new TypeError('candidate record required')
    const name=record.answer
    if(!voices.names.includes(name)) throw new RangeError('unsupported name')
    const cue=cues.emit({...policy,status:'hypothesis',answer:name})
    return {...voices.render(name),cue}
  }
  // The listener receives a copy of the body WAV alone. An independent
  // transcript must agree with every surviving media track. Unknown or
  // conflicting evidence never becomes a positive assertion.
  async function receive(packet,listen) {
    if(typeof listen!=='function' || !packet) return unknown()
    try {
      const {first,last,body,cue}=packet
      if(!(detect(first,rule) || detect(last,rule))) return unknown()
      if(!pcm(body).some(v=>Math.abs(v)>100)) return unknown()
      if(cues.read(cue).status!=='hypothesis') return unknown()
      const text=await listen(Uint8Array.from(body))
      if(typeof text!=='string' || !/^[A-Za-z]+ [A-Za-z]+[.]?$/.test(text)) return unknown()
      const label=voices.names.find(c=>c.toLowerCase()===text.replace(/[.]$/,'').toLowerCase())
      if(!label) return unknown()
      const expected=cues.emit({...policy,status:'hypothesis',answer:label})
      for(const k of ['ink','svg','touch','wav']) {
        if(cue[k]!=null && !equal(cue[k],expected[k])) return unknown()
      }
      return {...policy,status:'hypothesis',label}
    } catch {
      return unknown()
    }
  }
  return Object.freeze({send,receive,combine,changedFloats:voices.changed})
}
