'use strict'
// Fixed host transducers from the spelling format. Input is only motor words.
function check(x) { if (!x) throw new Error('bad media') }
function even(x) {
  const i=Math.floor(x)
  return x-i===.5 ? i+(i&1) : Math.round(x)
}
function ascii(v,k,s) { for(let i=0;i<s.length;i++) v.setUint8(k+i,s.charCodeAt(i)) }
const notes=Array.from({length:8},(_,i)=>Int16Array.from({length:640},(_,k)=>
  even(12000*Math.min(1,k/40,(639-k)/40)*Math.sin(2*Math.PI*(i+4)*k/80))))
function media(rows) {
  const n=rows.length
  check(n>0 && n<=40)
  const ink=new Uint8Array(n*108), touch=new Uint8Array(n*360), wav=new Uint8Array(44+n*5760)
  const w=new DataView(wav.buffer), pen=new DataView(ink.buffer), path=[]
  ascii(w,0,'RIFF'); w.setUint32(4,wav.length-8,true); ascii(w,8,'WAVEfmt ')
  w.setUint32(16,16,true); w.setUint16(20,1,true); w.setUint16(22,1,true)
  w.setUint32(24,8000,true); w.setUint32(28,16000,true)
  w.setUint16(32,2,true); w.setUint16(34,16,true); ascii(w,36,'data')
  w.setUint32(40,wav.length-44,true)
  rows.forEach((v,i)=>{
    check(v.length===20 && v.every(x=>Number.isInteger(x)&&x>=0&&x<=1023))
    check(v[18]>>9===1 && v[19]>>8===3)
    const onset=360*i+16
    let ended=false
    for(let k=0;k<18;k++){
      const token=v[k], p=108*i+6*k
      pen.setUint16(p,onset+16*k,true)
      if(!token) { ended=true; continue }
      check(!ended && (token&512) && (k || !(token&256)))
      const x=18*i+1+((token>>4)&15), y=2+(token&15), draw=(token>>8)&1
      path.push((draw?'L':'M')+x+','+y)
      pen.setUint16(p+2,x,true); pen.setUint8(p+4,y); pen.setUint8(p+5,1+draw)
    }
    for(let k=0;k<3;k++) {
      const p=8*(onset+104*k), a=notes[(v[18]>>(3*k))&7]
      for (let j=0;j<a.length;j++) w.setInt16(44+2*(p+j),a[j],true)
    }
    for(let k=0;k<8;k++) {
      const p=onset+38*k, end=p+11+16*((v[19]>>k)&1)
      touch.fill(180,p,end)
    }
  })
  const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+n*108+
            '" height="120" viewBox="0 0 '+n*18+' 20"><rect width="100%" height="100%" fill="white"/>'+
            '<path d="'+path.join('')+'" fill="none" stroke="#102a43" stroke-width="1.24" '+
            'stroke-linejoin="round" stroke-linecap="round"/></svg>'
  return {ink,svg,wav,touch}
}

// Each diagnostic slot has already been isolated by time. The slot's DFT,
// width measurements and shapes below never inspect the source commands.
function samples(slot) {
  check(slot.ink.length===108 && slot.wav.length===5804 && slot.touch.length===360)
  const w=new DataView(slot.wav.buffer,slot.wav.byteOffset,slot.wav.byteLength)
  check(w.getUint32(24,true)===8000 && w.getUint32(40,true)===5760)
  return {ink:slot.ink.slice(),svg:slot.svg,touch:slot.touch.slice(),
          pcm:Int16Array.from({length:2880},(_,i)=>w.getInt16(44+2*i,true))}
}
const bins=Array.from({length:8},(_,i)=>Array.from({length:80},(_,k)=>{
  const a=2*Math.PI*(4+i)*k/80
  return [Math.cos(a),Math.sin(a)]
}))
function note(pcm,j) {
  const start=8*(16+104*j)+80
  let energy=0
  const spectrum=new Float64Array(8)
  for(let g=0;g<6;g++) {
    for(let k=0;k<80;k++) energy+=pcm[start+80*g+k]**2
    for(let v=0;v<8;v++) {
      let a=0,b=0
      for(let k=0;k<80;k++) {
        const x=pcm[start+80*g+k]
        a+=bins[v][k][0]*x
        b+=bins[v][k][1]*x
      }
      spectrum[v]+=2*(a*a+b*b)/80
    }
  }
  const top=Math.max(...spectrum)
  return energy<480*800**2 || top<.35*energy ? null : spectrum.indexOf(top)
}
function read(x) {
  const a=x.pcm ? [0,1,2].map(j=>note(x.pcm,j)) : Array(3).fill(null)
  const t=Array(8).fill(null)
  if (x.touch) for(let i=0;i<8;i++) {
    const p=16+38*i
    let count=0
    for(let k=0;k<38;k++) count+=Number(x.touch[p+k]>90)
    if (count>=2) t[i]=Number(count>19)
  }
  return {a,t,ink:x.ink ? x.ink.join(',') : null,svg:x.svg??null}
}
module.exports={media,samples,read}
