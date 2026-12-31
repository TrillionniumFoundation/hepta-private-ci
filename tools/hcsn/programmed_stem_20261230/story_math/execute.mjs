// Execute only two-operand proposals. The public reference is scored separately.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {makeArithmetic} from '../arithmetic_cell/arithmetic.js'
const guard=x=>{if(!x)throw Error('arithmetic invariant')}
const arith=makeArithmetic(),digits=/^(0|[1-9][0-9]{0,30})$/
const digest=b=>createHash('sha256').update(b).digest('hex')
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
const all=JSON.parse(readFileSync(0,'utf8'))
const results=all.map(([op,x,y])=>useCell(arith,op,x,y))
process.stdout.write(JSON.stringify({image:digest(new Uint8Array(arith.weights().buffer)),results})+'\n')
