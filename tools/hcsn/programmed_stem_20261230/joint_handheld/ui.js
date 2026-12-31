const el=id=>document.getElementById(id)
const pad=el('ink'),ctx=pad.getContext('2d',{willReadFrequently:true})
const action=el('action'),erase=el('clear'),plus=el('plus'),times=el('times')
const hint=el('hint'),note=el('notice'),sum=el('sum'),badge=el('badge')
let reader,series,mode='load',gp=false,pointer=null,point=null,bounds=null
function chart(values){
  const base=el('chart')
  base.replaceChildren()
  for(let j=0;j<5;j++){
    const item=document.createElement('div'),ink=document.createElement('i'),tick=document.createElement('small')
    item.className='day'
    item.append(values?String(values[j]):'·')
    const height=values?4+22*values[j]/Math.max(1,...values):3
    ink.style.setProperty('--h',height+'px')
    tick.textContent='第'+(j+1)+'天'
    item.append(ink,tick)
    base.append(item)
  }
}
function state(next,message){
  mode=next
  action.dataset.mode=mode
  plus.disabled=times.disabled=mode==='undo'||mode==='load'
  plus.setAttribute('aria-pressed',String(!gp));times.setAttribute('aria-pressed',String(gp))
  erase.disabled=!bounds||mode==='undo'
  action.textContent=mode==='undo'?'撤回本次':mode==='review'?'核对无误，记在本页':'识别并试算'
  action.disabled=!['ink','review','undo'].includes(mode)||pointer!==null
  if(mode!=='review'&&mode!=='undo'){
    sum.textContent='—'
    chart(null)
    badge.textContent=mode==='retry'?'请重写':'还没试算'
  }
  note.textContent=message
}
function wipe(){
  pointer=point=bounds=null
  ctx.clearRect(0,0,pad.width,pad.height)
}
function reset(message){
  wipe()
  hint.textContent='手写 0 – 9'
  state('empty',message||'笔迹只在本页处理，刷新即清空。')
}
function coordinates(ev){
  const r=pad.getBoundingClientRect()
  return [(ev.clientX-r.left)*pad.width/r.width,(ev.clientY-r.top)*pad.height/r.height]
}
function extend(x,y){
  if(!bounds)bounds=[x,y,x,y]
  else bounds=[Math.min(bounds[0],x),Math.min(bounds[1],y),Math.max(bounds[2],x),Math.max(bounds[3],y)]
}
function draw(ev){
  if(pointer!==ev.pointerId)return
  const [x,y]=coordinates(ev)
  if(x<0||y<0||x>pad.width||y>pad.height){
    reset('笔迹超出书写框，请重新写。')
    return
  }
  if(!point)point=[x,y]
  ctx.strokeStyle='#13483d'
  ctx.lineCap='round';ctx.lineWidth=26
  ctx.beginPath();ctx.moveTo(...point);ctx.lineTo(x,y);ctx.stroke()
  point=[x,y];extend(x,y)
}
pad.addEventListener('pointerdown',ev=>{
  if(mode==='load'||mode==='undo')return
  ev.preventDefault()
  if(pointer!==null){reset('一次只用一支笔，请重新写。');return}
  if(mode!=='ink')wipe()
  pointer=ev.pointerId;pad.setPointerCapture(pointer)
  hint.textContent=''
  draw(ev)
  if(pointer!==null)state('ink','可以分笔书写，写完点“识别并试算”。')
})
pad.addEventListener('pointermove',draw)
pad.addEventListener('pointerup',ev=>{
  if(pointer!==ev.pointerId)return
  draw(ev)
  if(pointer!==null){
    point=pointer=null
    state('ink','请先核对读数，识别可能出错。')
  }
})
for(const kind of ['pointercancel','lostpointercapture']){
  pad.addEventListener(kind,ev=>{if(pointer===ev.pointerId)reset('书写中断，已清空笔迹。')})
}
function sample(){
  const rgba=ctx.getImageData(0,0,240,256).data
  return seq(240,i=>{
    const x=(i%15)*16,y=Math.floor(i/15)*16
    let s=0
    for(let v=y;v<y+16;v++)for(let u=x;u<x+16;u++)s+=rgba[(v*240+u)*4+3]
    return Math.round(6*s/(255*256))
  })
}
function change(value){
  if(mode==='undo'||mode==='load'||gp===value)return
  gp=value
  state(bounds?'ink':'empty','规则已更换，请按当前规则试算。')
}
plus.onclick=()=>change(false)
times.onclick=()=>change(true)
erase.onclick=()=>reset('已清空，请重新写。')
action.onclick=()=>{
  if(mode==='undo'){reset('已撤回，读数、用量和笔迹都已清空。');return}
  if(mode==='review'){
    wipe();hint.textContent='已记在本页'
    badge.textContent=badge.textContent.replace('候选','已记下')
    state('undo','未写入文件，也未下单。刷新会清空。')
    return
  }
  if(mode!=='ink'||!bounds||pointer!==null)return
  const [x0,y0,x1,y1]=bounds
  if(y1-y0<56||x1-x0>1.45*(y1-y0)){
    state('retry','笔迹过短或过宽，请重写一位数字。');return
  }
  const hit=reader.read(sample())
  if(hit.digit<0){state('retry','看不清这个数字，请重写。');return}
  const f=forecast(series,hit.digit,gp)
  sum.textContent=String(f.total);chart(f.days)
  badge.textContent='候选 · 首日 '+hit.digit+' 张'
  state('review','请核对首日数字，读错了可点“重写”。')
}
async function unpack(item){
  const bytes=Uint8Array.from(atob(item.data),t=>t.charCodeAt(0))
  const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
  need([...digest].map(v=>v.toString(16).padStart(2,'0')).join('')===item.pin)
  return bytes
}
async function begin(){
  chart(null)
  try{
    const [pen,forecasting]=await Promise.all([unpack(fields.pen),unpack(fields.sequence)])
    reader=openReader(pen)
    series=forecasting
    reset()
  }catch{
    hint.textContent='无法核对字模'
    note.textContent='请使用支持本地摘要校验的浏览器，并确认文件完整。'
  }
}
window.addEventListener('pagehide',()=>{if(reader)reset()})
begin()
