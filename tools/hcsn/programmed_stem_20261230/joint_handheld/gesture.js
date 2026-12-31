// Match a physical press and release. A compatibility click must not perform the next step.
function bindPress(button){
  const task=button.onclick
  button.onclick=null
  let start=null
  const matches=e=>start&&e.pointerId===start.id&&Math.hypot(e.clientX-start.x,e.clientY-start.y)<13
  button.addEventListener('pointerdown',e=>{
    start=e.isPrimary&&!button.disabled&&e.button===0?
      {id:e.pointerId,x:e.clientX,y:e.clientY,stage:mode}:null
  })
  button.addEventListener('pointermove',e=>{if(!matches(e))start=null})
  button.addEventListener('pointercancel',()=>{start=null})
  button.addEventListener('pointerleave',()=>{start=null})
  button.addEventListener('pointerup',e=>{
    const b=button.getBoundingClientRect()
    const good=matches(e)&&start.stage===mode&&!button.disabled&&
      e.clientX>=b.left&&e.clientX<=b.right&&e.clientY>=b.top&&e.clientY<=b.bottom
    start=null
    if(good)task()
  })
  button.addEventListener('click',e=>{
    if(!button.disabled&&e.detail===0&&!e.pointerType)task()
  })
}
for(const button of [plus,times,erase,action])bindPress(button)
document.documentElement.dataset.gate='press'
