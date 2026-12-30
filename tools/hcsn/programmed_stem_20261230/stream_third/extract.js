'use strict'
// Independent inert-text adapter. Comparison name and output id are only inspected AFTER encoding.
function extract(text){
 const operators=['eq','ne','lt','ge','gt','le']
 const lines=text.split(/\r\n?|\n/)
 let types=new Map(),out=[]
 const arg=(t='other',d='?',n=null)=>({t,d,n})
 function key(l,r){
    let s=l.t,v=r.n
    if(v==null){
       if(l.n!=null)return 30
       if(r.t==='length')return 0
       if(s==='length')return 1
       if(s==='arith')return 2
       if(s==='load')return 3
       if(s==='call')return 4
       return l.d==='usize'?5:l.d==='u8'?6:7
    }
    const match=(...a)=>a.some(u=>BigInt(u)===v)
    if(s==='length')return v===0n?8:v<256n?9:v<4096n?10:11
    if(s==='call')return v===0n?12:13
    if(s==='load')return match(48,65,97)?14:match(57,70,90,102,122)?15:16
    if(l.n!==null)return 31
    if(v===0n)return s==='arith'?17:(['usize','u64'].includes(l.d)?18:19)
    if(v===1n)return 20
    if(match(48,65,97))return 21
    if(match(57,70,90,102,122))return 22
    if(match(34,44,58,91,93,123,125,92,32,13,10,9))return 23
    if(v<127n)return v>=32n?24:25
    if(match(255,65535,4294967295,18446744073709551615n))return 26
    if(v>=(1n<<31n))return 27
    return s==='arith'?28:29
 }
 for(let pos=0;pos<lines.length;pos++){
    const s=lines[pos]
    if(/^(fn|block) /.test(s)){
       types.clear()
       for(let [,name,d] of s.matchAll(/([\p{L}\p{N}_]+):([\p{L}\p{N}_]+)/gu))
          types.set(name,arg('param',d))
       continue
    }
    const line=/^\s*([\p{L}\p{N}_]+):([\p{L}\p{N}_]+) = ([.\p{L}\p{N}_]+)\(([^)]*)\)(.*)$/u.exec(s)
    if(!line){
       if(s.includes(' = compare.'))throw Error('comparison syntax')
       continue
    }
    const [,name,d,opcode,list,meta]=line
    const a=list.split(',').map(v=>types.get(v.trim())||arg())
    if(opcode.startsWith('compare.')&&operators.includes(opcode.split('.')[1])){
       if(a.length!==2)throw Error('arity')
       const input=key(a[0],a[1])
       out.push([pos+1,input,operators.indexOf(opcode.split('.')[1])])
    }
    let def
    if(opcode==='const'){
       let obj
       try{obj=JSON.parse(meta)}catch{throw Error('constant syntax')}
       let m=/"value"\s*:\s*(-?\d+)(?=\s*[,}])/.exec(meta)
       def=arg('const',d,Number.isInteger(obj.value)&&m?BigInt(m[1]):null)
    }else if(opcode==='int.cast')def=arg(a[0].t,d,a[0].n)
    else def=arg(opcode==='buffer.len'?'length':opcode.startsWith('buffer.load')?'load':
            opcode==='call'?'call':/^(?:int\.|bit\.)/.test(opcode)?'arith':'other',d)
    types.set(name,def)
 }
 return out
}
if(typeof module!=='undefined')module.exports=extract
