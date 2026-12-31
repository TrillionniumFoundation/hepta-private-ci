// Only synthetic test decisions and the common image's column trace.
// No original strokes, pixels, audio samples or device APIs enter this bridge.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {openPreview} from '../modal_preview/preview.mjs'
import {openVoice} from '../modal_receipt/voice.mjs'
import {illustrator} from '../modal_receipt/view.mjs'
import assert from 'node:assert/strict'

const sha=x=>createHash('sha256').update(x).digest('hex')
const preview=await openPreview(),voice=await openVoice()
const summaries=[]
for(const item of JSON.parse(readFileSync(0))) {
  const {answer,note,version,sequence}=item
  assert.equal(item.authority,'DENY_ALL')
  assert.equal(item.external_actions,0)
  const ok=item.status==='hypothesis'
  if(ok) assert.match(answer,/^0\.[0-9]{2}\+0\.[0-9]{2}=[01]\.[0-9]{2}$/)
  else assert.ok(item.status==='rejected' && answer===null)
  const packet=preview.emit(item)
  assert.equal(preview.read(packet).status,item.status)
  const sound=voice.speak(ok?'@'+answer+'@':'!')
  const draw=illustrator({version,sequence,note,status:item.status},packet,sound)
  summaries.push({status:item.status,answer,wav:sha(sound.wav),poster:sha(draw(-1,0)),
                  samples:sound.pcm.length,cues:sound.cues.length})
}
console.log(JSON.stringify(summaries))
