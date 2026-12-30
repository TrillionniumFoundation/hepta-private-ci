'use strict'
// Prior instructions in this block only. The current instruction contributes its two operand names.
function scan(text,lines){
 const src=text.split(/\r\n?|\n/),known=new Set(),out=[]
 let pos=0,block=false
 for(let n of lines){
  if(!Number.isInteger(n)||n<=pos||n>src.length)throw Error('line order')
  while(pos<n-1){
   const s=src[pos++].trim()
   if(!s)continue
   if(/^block\s/.test(s)){known.clear();block=true;continue}
   if(/^(fn\s|end$)/.test(s)){known.clear();block=false;continue}
   if(!block)continue
   const a=/^([A-Za-z_]\w*):bool = (compare\.(?:eq|ne|gt|lt|ge|le)|bool\.(?:or|and|not))\(([^()]*)\)$/.exec(s)
   const b=/^([A-Za-z_]\w*):bool = const\(\)\s*\{\s*"value"\s*:\s*(true|false)\s*\}$/.exec(s)
   if(a&&a[3].split(',').length===(a[2]==='bool.not'?1:2))known.add(a[1])
   else if(b)known.add(b[1])
   else{
    const cut=s.indexOf(' = ')
    if(cut<0){known.clear();continue}
    const left=s.slice(0,cut)
    for(const key of left.matchAll(/([A-Za-z_]\w*):/g))known.delete(key[1])
   }
  }
  const raw=src[n-1],j=raw.indexOf('('),end=raw.indexOf(')',j+1)
  const args=raw.slice(j+1,end).split(',').map(v=>v.trim())
  out.push(block&&j>=0&&end>j&&args.length===2?args.filter(v=>known.has(v)).length:0)
 }
 return out
}
module.exports=scan
