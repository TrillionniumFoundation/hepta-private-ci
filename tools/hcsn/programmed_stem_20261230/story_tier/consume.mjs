// Disk readback logits from the complete dense two-event domain. No arithmetic model here.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {routeColumns} from '../arithmetic_cell/arithmetic.js'
const guard=x=>{if(!x)throw Error('invalid cached read')}
const req=JSON.parse(readFileSync(0,'utf8'))
const file=readFileSync(process.argv[2])
guard(file.length===11*128*23*4&&createHash('sha256').update(file).digest('hex')===req.digest)
const digits=/^(0|[1-9][0-9]{0,30})$/
const counts={add:0,sub:0,mul:0},addresses=new Set()
function digit(kind,x,y,c){
  guard([x,y,c].every(t=>typeof t==='string'&&/^[0-9]$/.test(t)))
  const op={add:[5,5],sub:[10,5],mul:[15,8]}[kind]
  guard(op && (kind==='mul'||Number(c)<=1))
  const i=Number(x),j=Number(c+y)
  counts[kind]++
  addresses.add(kind+'/'+i+'/'+j)
  let code=0,minMargin=Infinity
  for(let b=0;b<op[1];b++){
    const z=file.readFloatLE(4*((i*128+j)*23+op[0]+b))
    guard(Number.isFinite(z)&&Math.abs(z)>=.90)
    if(z>0)code|=1<<b
    minMargin=Math.min(minMargin,Math.abs(z))
  }
  const digit=String(code&15),carry=String(code>>>4)
  guard(digit.length===1&&carry.length===1&&(kind==='mul'||Number(carry)<=1))
  return {digit,carry,minMargin}
}
const cell={run:(op,x,y)=>routeColumns(digit,op,x,y)}
const ge=(a,b)=>a.length!==b.length?a.length>b.length:a>=b
const descending=(a,b)=>ge(a,b)?[a,b]:[b,a]
export function useCell(cell,op,left,right){
  if(![left,right].every(s=>typeof s==='string'&&digits.test(s)))return null
  let steps=0,min=Infinity
  function step(method,x,y){
    const z=cell.run(method,x,y)
    guard(z&&z.steps>0&&Number.isFinite(z.minMargin)&&z.minMargin>0)
    min=Math.min(z.minMargin,min);steps+=z.steps
    return z.answer
  }
  let answer
  if(op==='add'||op==='mul')answer=step(op,left,right)
  else if(op==='diff')answer=step('sub',...descending(left,right))
  else if(op==='div'){
    const [num,den]=descending(left,right)
    if(den==='0')return null
    let acc='0',out=''
    for(let d of num){
       acc=(acc+d).replace(/^0+(?=.)/,'')
       let n='0'
       while(ge(acc,den)){
          guard(n!=='9')
          acc=step('sub',acc,den)
          n=step('add',n,'1')
       }
       out+=n
    }
    if(acc!=='0')return null
    answer=out.replace(/^0+(?=.)/,'')
  } else return null
  guard(steps>0&&min>0&&/^(0|[1-9][0-9]*)$/.test(answer))
  return {answer,steps,min}
}
const answers=req.commands.map(cmd=>cmd.length?(useCell(cell,...cmd)?.answer??null):null)
process.stdout.write(JSON.stringify({answers,counts,unique:addresses.size}))
