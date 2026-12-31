// Receipt layout. Every monetary glyph comes from the HCSN ink stream.
function glyphs(ink) {
  const v=new DataView(ink.buffer,ink.byteOffset,ink.byteLength)
  return Array.from({length:ink.length/108},(_,i)=>{
    let d=''
    for(let k=0;k<18;k++) {
      const j=108*i+6*k,op=v.getUint8(j+5)
      if(!op) continue
      const x=v.getUint16(j+2,true)-18*i,y=v.getUint8(j+4)
      if(x<1 || x>16 || y<2 || y>17 || (op!==1 && op!==2))
        throw Error('invalid ink')
      d+=(op===1?'M':'L')+x+','+y
    }
    return d
  })
}

function waveBars(pcm) {
  const heights=[]
  for(let j=0;j<72;j++) {
    let z=0
    const a=Math.floor(pcm.length*j/72),b=Math.floor(pcm.length*(j+1)/72)
    for(let k=a;k<b;k++) z+=pcm[k]*pcm[k]
    heights.push(Math.min(21,2+Math.round(Math.sqrt(z/(b-a))/400)))
  }
  return heights
}
export function illustrator(state,packet,voice) {
  const d=glyphs(packet.ink),heights=waveBars(voice.pcm)
  const ok=state.status==='hypothesis',gone=state.status==='withdrawn'
  const title=ok?'候选金额':gone?'已撤回':'请重写'
  const accent=ok?'#076e63':gone?'#9c3d36':'#8c5313'
  const bg=ok?'#e1f2ec':gone?'#fbe9e4':'#fbefd6'
  const dark='#152d39',quiet='#496371'
  return function frame(active,mark) {
    const out=[`<svg xmlns="http://www.w3.org/2000/svg" width="480" height="548" viewBox="0 0 480 548" role="img" aria-label="${title}" data-active="${active}" data-version="${state.version}" data-sequence="${state.sequence}">`]
    const box=(x,y,w,h,c,r=0)=>out.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`)
    const text=(x,y,label,size=16,color=dark,weight=500,anchor='start')=>
      out.push(`<text x="${x}" y="${y}" font-family="Noto Sans CJK SC, sans-serif" font-size="${size}" fill="${color}" font-weight="${weight}" text-anchor="${anchor}">${label}</text>`)
    const glyph=(j,x,y,s=2.2,tone=dark)=>{
      const on=active===j
      if(on) box(x-1,y,18*s,19*s,'#fae7a8',6)
      out.push(`<path data-slot="${j}" transform="translate(${x} ${y}) scale(${s})" d="${d[j]}" fill="none" stroke="${on?accent:tone}" stroke-linecap="round" stroke-linejoin="round" stroke-width="${on?1.8:1.46}"/>`)
    }
    box(0,0,480,548,'#eef1ef')
    box(10,10,460,528,'#fffefb',20)
    text(37,47,'手写小计',23,dark,700)
    text(37,74,'HCSN   /   V'+state.version+' • '+state.sequence,13,quiet,500)
    box(299,30,140,42,bg,21)
    glyph(0,310,39,1.25,accent)
    text(369,57,title,16,accent,700,'middle')
    glyph(d.length-1,405,39,1.25,accent)
    box(36,99,408,1,'#dce4df')
    if(ok) {
      const drawRow=(start,count,y,color=dark)=>{
        for(let k=0;k<count;k++) glyph(start+k,438-(count-k)*42,y,2.2,color)
      }
      text(39,162,'第一行',17,quiet)
      drawRow(1,4,132)
      text(39,244,'第二行',17,quiet)
      glyph(5,154,214)
      drawRow(6,4,214)
      out.push('<path d="M37 291H443" fill="none" stroke="#99afa9" stroke-width="1.4" stroke-dasharray="4 6"/>')
      text(39,352,'小计',21,dark,700)
      glyph(10,154,322,2.2,accent)
      drawRow(11,d.length-12,322,accent)
      text(39,401,state.note,14,quiet)
    } else {
      box(36,128,408,280,bg,16)
      glyph(0,204,170,4,accent)
      text(240,302,title,28,accent,700,'middle')
      text(240,344,gone?'原金额已停止展示':'请重新填写两行数字',17,quiet,500,'middle')
    }
    box(36,434,408,1,'#dce4df')
    text(39,467,'合成读音',16,dark,700)
    text(441,467,ok?'候选 · 请核对原始数字':'当前无金额',14,accent,500,'end')
    heights.forEach((h,j)=>box(41+5.55*j,498-h,3,h*2,j<72*mark?accent:'#b5c9c1',1.5))
    out.push('</svg>')
    return out.join('')
  }
}
