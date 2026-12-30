'use strict'
// Restrict input to the fixed JS spelling host envelope. Normalize first and
// last slots independently without consulting the body text or source state.
function check(x) { if(!x) throw new Error('malformed state packet') }
function frame(n,path) {
  return '<svg xmlns="http://www.w3.org/2000/svg" width="'+n*108+
         '" height="120" viewBox="0 0 '+n*18+' 20"><rect width="100%" height="100%" fill="white"/>'+
         '<path d="'+path+'" fill="none" stroke="#102a43" stroke-width="1.24" '+
         'stroke-linejoin="round" stroke-linecap="round"/></svg>'
}
function split(packet) {
  check(packet && typeof packet==='object' && !Array.isArray(packet))
  check(Object.keys(packet).every(k=>['ink','svg','wav','touch'].includes(k)))
  const {ink,svg,wav,touch}=packet
  let n
  function count(m) {
    check(Number.isInteger(m) && m>=3 && m<=40 && (n===undefined || n===m))
    n=m
  }
  if(ink!=null) {check(ink instanceof Uint8Array);count(ink.length/108)}
  if(touch!=null) {check(touch instanceof Uint8Array);count(touch.length/360)}
  let audio
  if(wav!=null) {
    check(wav instanceof Uint8Array)
    count((wav.length-44)/5760)
    audio=new DataView(wav.buffer,wav.byteOffset,wav.byteLength)
    const id=i=>String.fromCharCode(...wav.subarray(i,i+4))
    const u=i=>audio.getUint32(i,true), v=i=>audio.getUint16(i,true)
    check(id(0)==='RIFF' && u(4)===wav.length-8 && id(8)==='WAVE' && id(12)==='fmt ' &&
          u(16)===16 && v(20)===1 && v(22)===1 && u(24)===8000 && u(28)===16000 &&
          v(32)===2 && v(34)===16 && id(36)==='data' && u(40)===wav.length-44)
  }
  const paths=['','']
  if(svg!=null) {
    check(typeof svg==='string' && svg.length<9000)
    const width=svg.match(/ width="([0-9]{1,4})"/)
    const path=svg.match(/<path d="([ML0-9,]*)"/)
    check(width && path)
    count(Number(width[1])/108)
    check(svg===frame(n,path[1]))
    let prev=-1,consumed=0
    for(const m of path[1].matchAll(/([ML])([0-9]{1,3}),([0-9]{1,2})/g)) {
      check(m.index===consumed)
      consumed+=m[0].length
      const x=Number(m[2]), y=Number(m[3]),j=Math.floor((x-1)/18)
      const local=x-j*18
      check(j>=0 && j<n && j>=prev && local>=1 && local<=16 && y>=2 && y<=17)
      check(j===prev || m[1]==='M')
      if(j===0 || j===n-1) paths[Number(j>0)]+=m[1]+local+','+y
      prev=j
    }
    check(consumed===path[1].length)
  }
  if(n===undefined) return [null,null]
  return [0,n-1].map((j,index)=>{
    const slot={}
    if(audio) slot.pcm=Int16Array.from({length:2880},(_,i)=>audio.getInt16(44+2*(2880*j+i),true))
    if(touch!=null) slot.touch=Uint8Array.from(touch.subarray(360*j,360*j+360))
    if(svg!=null) slot.svg=frame(1,paths[index])
    if(ink!=null) {
      slot.ink=Uint8Array.from(ink.subarray(108*j,108*j+108))
      const d=new DataView(slot.ink.buffer)
      for(let k=0;k<18;k++) {
        const o=6*k,t=d.getUint16(o,true),x=d.getUint16(o+2,true)
        check(t===360*j+16*(k+1))
        d.setUint16(o,t-360*j,true)
        if(x) {
          check(x>18*j && x<=18*j+16)
          d.setUint16(o+2,x-18*j,true)
        }
      }
    }
    return slot
  })
}

function verify(emit,read,protocol) {
  const item={authority:'DENY_ALL',external_actions:0,answer:'Mira Lake'}
  const cases=[item,{...item,answer:'青贝'},{...item,answer:'ÉáéøćėŠš'},
               {...item,answer:'A'.repeat(38)}]
  const totals={tested:0,correct:0,unknown:0,malformed:0}
  for(const record of cases) for(const status of protocol.classes.slice(0,3)) {
    const frames=emit({...record,status})
    for(let mask=0;mask<16;mask++) {
      const packet={}
      ;['ink','svg','wav','touch'].forEach((k,i)=>{if(mask&(1<<i)) packet[k]=frames[k]})
      const expected=[mask&3,mask&4,mask&8].filter(Boolean).length>=2
      const got=read.packet(packet)
      check(got.status===(expected?status:'unknown') && got.external_actions===0 &&
            got.authority==='DENY_ALL' && got.label===null)
      totals.tested++
      totals[expected?'correct':'unknown']++
    }
  }
  const clean=emit({...item,status:'hypothesis'})
  const wrong=clean.wav.slice();wrong[0]=1
  for(const packet of [{...clean,wav:wrong},{...clean,touch:clean.touch.slice(360)},
        {...clean,svg:'<svg/>'},{...clean,ink:new Uint8Array(1)},{...clean,status:'hypothesis'}]){
    let failed=false
    try {read.packet(packet)} catch {failed=true}
    check(failed)
    totals.malformed++
  }
  return totals
}
module.exports={split,verify}
