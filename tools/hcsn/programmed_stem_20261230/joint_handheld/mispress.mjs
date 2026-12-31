// No click replay. Exercise press cancellation, excessive motion, and duplicate suppression.
import {open,ready,traces,write,tap,expect,pause,peek} from './touch.mjs'
const c=await open()
const cases=[]
try{
  await ready(c,320,568)
  const [x,y]=await c.evaluate('(()=>{const r=action.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()')
  const dispatch=(type,u=x)=>c.call('Input.dispatchTouchEvent',{type,touchPoints:type==='touchCancel'||type==='touchEnd'?[]:[{x:u,y,id:1,force:.5}]})
  for(const [i,g] of [traces[0][6],traces[0][7]].entries()){
    await write(c,g)
    await tap(c,'action')
    await pause(400)
    const original=await peek(c)
    expect(original.mode==='review','compatibility click advanced')
    await dispatch('touchStart')
    await dispatch('touchCancel')
    await pause(280)
    const cancel=await peek(c)
    expect(cancel.mode==='review'&&cancel.sum===original.sum,'cancel changed state')
    await dispatch('touchStart')
    await dispatch('touchMove',x+39)
    await dispatch('touchEnd',x+39)
    await pause(300)
    const drag=await peek(c)
    expect(drag.mode==='review'&&drag.sum===original.sum,'drag confirmed')
    await tap(c,'action')
    await pause(400)
    const held=await peek(c)
    expect(held.mode==='undo'&&held.sum===original.sum,'commit not stable')
    await tap(c,'action')
    await pause(350)
    const empty=await peek(c)
    expect(empty.mode==='empty'&&!empty.ink&&empty.sum==='—','undo')
    cases.push([original.mode,cancel.mode,drag.mode,held.mode,empty.mode])
  }
  console.log(JSON.stringify({cases,events:await c.evaluate('checkEvents')},null,1))
}finally{await c.close()}
