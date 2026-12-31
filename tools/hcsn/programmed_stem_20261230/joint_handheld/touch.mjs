// Touches are Chrome's native injected touch events, never synthetic DOM events.
import path from 'node:path'
import {examples,alternate} from '../modal_digits/examples.mjs'
import {launch} from './browser.mjs'

export const settle=60
export const traces=[examples,alternate]
export function expect(ok,msg){if(!ok)throw new Error(msg)}
export const pause=ms=>new Promise(r=>setTimeout(r,ms))
export async function ready(c,w,h,ratio=1){
  await c.call('Emulation.setDeviceMetricsOverride',{width:w,height:h,deviceScaleFactor:ratio,mobile:true})
  await c.load()
  for(let n=0;n<130;n++){
    const ok=await c.evaluate("document.readyState==='complete'&&document.getElementById('action')?.dataset.mode==='empty'")
    if(ok){
      await c.evaluate("window.activations=[];window.nativeClicks=0;document.addEventListener('click',event=>{if(event.isTrusted&&event.target.tagName==='BUTTON')nativeClicks++},true);document.addEventListener(document.documentElement.dataset.gate==='press'?'pointerup':'click',event=>{if(event.isTrusted&&event.target.tagName==='BUTTON')activations.push(event.target.id)},true);window.checkEvents={touch:0,mouse:0,untrusted:0,retries:0};document.addEventListener('pointerdown',ev=>{checkEvents[ev.isTrusted?ev.pointerType:'untrusted']++},true);true")
      return
    }
    await pause(270)
  }
  throw new Error('load '+await c.evaluate("document.querySelector('#notice')?.textContent"))
}
async function dispatch(c,type,x,y){
  const touchPoints=type==='touchEnd'||type==='touchCancel'?[]:[{x,y,id:1,force:.5,radiusX:2,radiusY:2}]
  await c.call('Input.dispatchTouchEvent',{type,touchPoints})
}
async function rect(c,id){
  return c.evaluate('(()=>{const b=document.getElementById('+JSON.stringify(id)+').getBoundingClientRect();return [b.x,b.y,b.width,b.height,innerWidth,innerHeight]})()')
}
export async function tap(c,id){
  const [x,y,w,h,width,height]=await rect(c,id)
  expect(w>=44&&h>=44&&x>=0&&x+w<=width+1&&y>=0&&y+h<=height+1,'tap area '+id)
  const prior=await c.evaluate('window.activations.length')
  const before=JSON.stringify(await peek(c))
  for(let attempt=0;attempt<3;attempt++){
    if(attempt){
      expect(await c.evaluate('activations.length')===prior&&JSON.stringify(await peek(c))===before,'changed state')
      await c.evaluate('checkEvents.retries++')
    }
    await dispatch(c,'touchStart',x+w/2,y+h/2)
    await pause(74)
    await dispatch(c,'touchEnd')
    for(let i=0;i<28;i++){
      await pause(35)
      if(await c.evaluate('activations.length')>prior){
        expect((await c.evaluate('activations.at(-1)'))===id,'different control')
        return
      }
    }
  }
  throw new Error('activation unavailable '+id+' '+prior+' '+JSON.stringify(await peek(c)))
}
export async function write(c,g,cancel=false){
  const [x,y,w,h]=await rect(c,'ink')
  for(const path of g){
    let i=0
    for(const [u,v] of path){
      await dispatch(c,i++?'touchMove':'touchStart',x+w*(.23+.0054*u),y+h*(.095+v*.005))
    }
    await dispatch(c,cancel?'touchCancel':'touchEnd')
    await pause(settle)
  }
}
export async function peek(c){
  return c.evaluate("({mode,notice:note.textContent,rule:gp,sum:sum.textContent,badge:badge.textContent,enabled:!action.disabled,ink:sample().some(Boolean),days:Array.from(el('chart').children,k=>k.firstChild.nodeValue)})")
}
export async function open(){
  return launch(path.resolve(process.env.TEST_PRIOR==='1'?'.scratch/test_prior.html':'paper.html'))
}
