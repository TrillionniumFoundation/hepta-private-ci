// Stand-alone browser, explicit local file, touch events through the test pipe only.
import fs from 'node:fs'
import path from 'node:path'
import {launch} from '../joint_handheld/browser.mjs'
import {ready,write,tap,expect,peek,traces,pause} from '../joint_handheld/touch.mjs'
import {faults,fresh} from '../joint_handheld/controls.mjs'

function normalize(g){
  const points=g.flat(),x=points.map(v=>v[0]),y=points.map(v=>v[1])
  const x0=Math.min(...x),y0=Math.min(...y),w=Math.max(...x)-x0,h=Math.max(...y)-y0
  const a=178/Math.max(1,w,h)
  return g.map(p=>p.map(([u,v])=>[50+(u-x0-w/2)*a/(.0054*240),80+(v-y0-h/2)*a/(.005*256)]))
}
const packet=JSON.parse(fs.readFileSync(0,'utf8'))
const c=await launch(path.resolve('ink.html'))
try{
  const real=Array.isArray(packet.paths)
  const axis=real?[390,844,2]:[320,568,1]
  await ready(c,...axis)
  const view=await c.evaluate('({width:innerWidth,height:innerHeight,scroll:document.documentElement.scrollWidth,offline:!navigator.onLine,storage:localStorage.length})')
  expect(view.width===axis[0]&&view.height===axis[1]&&view.scroll<=view.width&&view.offline&&!view.storage,'viewport')
  async function one(g){
    await write(c,g)
    await tap(c,'action')
    const s=await peek(c)
    const decision=s.mode==='review'?Number(s.days[0]):-1
    const estimate=await c.evaluate('edited(reader,weights,strokes).digit')
    if(s.mode==='review'){
      expect(estimate===decision&&Number(s.sum)===5*decision+20,'wrong calculation')
      await tap(c,'action')
      const held=await peek(c)
      expect(held.mode==='undo'&&!held.ink&&held.sum===s.sum&&await c.evaluate('strokes.length===0'),'memory survived')
      await tap(c,'action')
    }else{
      expect(s.mode==='retry'&&!s.enabled,'rejection')
      await tap(c,'clear')
    }
    const blank=await peek(c)
    expect(blank.mode==='empty'&&!blank.enabled&&!blank.ink&&blank.sum==='—'&&await c.evaluate('strokes.length===0'),'clear')
    return [decision,estimate]
  }
  const rows=[],invalid=[]
  if(real){
    for(const g of packet.paths)rows.push(await one(normalize(g)))
  }else{
    for(const g of [...traces,fresh].flat())rows.push(await one(g))
    for(const [name,g] of faults)invalid.push([name,...await one(g)])
  }
  await write(c,traces[0][7],true)
  expect(await c.evaluate("mode==='empty'&&!strokes.length&&sample().every(v=>!v)"),'cancel')
  const events=await c.evaluate('({...checkEvents,nativeClicks,releases:activations.length})')
  expect(events.touch>0&&events.untrusted===0&&events.mouse===0,'non-touch')
  await c.call('Page.reload',{ignoreCache:true})
  await pause(1000)
  expect(await c.evaluate("mode==='empty'&&!strokes.length&&sample().every(v=>!v)"),'reload')
  console.log(JSON.stringify({engine:c.major,axis,view,rows,invalid,events,cancel:true,reload:true}))
}finally{await c.close()}
