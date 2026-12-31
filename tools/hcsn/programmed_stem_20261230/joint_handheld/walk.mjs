import {traces,expect,open,peek,ready,tap,write,pause} from './touch.mjs'
import {fresh,faults} from './controls.mjs'

const screens=[[320,568,1],[390,844,2]]
const cleared=s=>s.mode==='empty'&&!s.enabled&&!s.ink&&s.sum==='—'&&s.days.every(x=>x==='·')
async function screen(c,axis){
  await ready(c,...axis)
  let view=await c.evaluate('({width:innerWidth,height:innerHeight,left:document.documentElement.scrollWidth,bottom:document.documentElement.scrollHeight,offline:!navigator.onLine,storage:localStorage.length})')
  expect(view.width===axis[0]&&view.height===axis[1]&&view.left<=view.width&&view.bottom<=view.height&&view.offline&&!view.storage,'viewport')
  const hashes=await c.evaluate('Promise.all([reader.bank.flatMap(k=>Array.from(k.full)),reader.bank.flatMap(k=>Array.from(k.raw)),reader.bank.map(k=>k.id),reader.c.bias].map(async v=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",Int32Array.from(v).buffer)),k=>k.toString(16).padStart(2,"0")).join("")))')
  const items=[],bad=[]
  async function read(strokes){
    expect(cleared(await peek(c)),'stale state')
    await write(c,strokes)
    await tap(c,'action')
    const s=await peek(c)
    expect(s.mode==='review'||s.mode==='retry','no decision '+s.mode)
    const visual=await c.evaluate('sample()')
    const scores=await c.evaluate("['full','plain','alone','rotate'].map(k=>reader.read(sample(),k))")
    const digit=s.mode==='review'?Number(s.days[0]):-1
    const result={digit,rule:s.rule,visual,scores,days:s.days,total:s.sum}
    if(s.mode==='review'){
      expect(digit===scores[0].digit,'changed preview')
      await tap(c,'action')
      const held=await peek(c)
      expect(held.mode==='undo'&&!held.ink&&held.sum===s.sum&&held.days.join()===s.days.join(),'changed record')
      expect(await c.evaluate('plus.disabled&&times.disabled&&erase.disabled'),'not locked')
      await tap(c,'action')
    }else{
      expect(!s.enabled,'rejection still actionable')
      await tap(c,'clear')
    }
    expect(cleared(await peek(c)),'ink not cleared')
    return result
  }
  for(const [i,set] of [...traces,fresh].entries()){
    for(const [label,path] of set.entries()){
      const multiply=Boolean((i+label+axis[2])%2)
      if(multiply!==(await peek(c)).rule)await tap(c,multiply?'times':'plus')
      const row=await read(path)
      expect(row.rule===multiply,'wrong operation')
      items.push({set:i,label,...row})
    }
  }
  for(const [name,g] of faults)bad.push({name,...await read(g)})
  await write(c,traces[0][6],true)
  expect(cleared(await peek(c)),'cancel residue')
  await write(c,traces[0][6])
  await tap(c,'action')
  const before=await peek(c)
  expect(before.mode==='review','missing test preview')
  await tap(c,before.rule?'plus':'times')
  const after=await peek(c)
  expect(after.mode==='ink'&&after.sum==='—'&&after.rule!==before.rule,'old preview survived')
  await tap(c,'action')
  const changed=await peek(c)
  expect(changed.mode==='review'&&changed.sum!==before.sum,'no recalculation')
  await tap(c,'action')
  expect((await peek(c)).mode==='undo','confirmation')
  const clicks=await c.evaluate('({...checkEvents,nativeClicks,releases:activations.length})')
  expect(clicks.touch>0&&clicks.untrusted===0&&clicks.mouse===0,'non touch input')
  await c.call('Page.reload',{ignoreCache:true})
  await pause(1000)
  expect(cleared(await peek(c)),'reload state')
  return {axis,view,hashes,items,bad,clicks,change:[before.sum,changed.sum],cancel:true,reload:true}
}
const client=await open()
try{
  const rows=[]
  for(const axis of screens)rows.push(await screen(client,axis))
  console.log(JSON.stringify({engine:client.major,rows}))
}finally{await client.close()}
