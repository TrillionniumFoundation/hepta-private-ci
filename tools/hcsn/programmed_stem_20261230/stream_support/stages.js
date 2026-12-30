'use strict'
// Each cell is a direct integer gate weight in Q20. No score, gradient or future label enters an edit.
const {project,typed,inside,top,PAIR,ALL}=require('./project.js')
const Q=2**20,need=x=>{if(!x)throw Error('invalid stage')}
const address=k=>{need(Number.isInteger(k)&&k>=0&&k<32);return k}
function interpolate(p,mask,g){
 need(Number.isInteger(g)&&g>=0&&g<=Q)
 const target=project(p,mask),out=p.slice()
 let spent=0
 for(const i of inside(mask)){
  const use=Math.floor((target.x[i]-p[i])*g/Q)
  spent+=use;out[i]+=use
 }
 for(let j=5;j>=0&&spent>0;j--)if(!((mask>>j)&1)){
  const k=Math.min(spent,p[j]-1)
  out[j]-=k;spent-=k
 }
 need(!spent)
 if((mask>>top(p))&1)need(top(out)===top(p))
 return out
}
class Machine{
 #live=Object.freeze({})
 #gates=new Uint32Array(32)
 #history=[]
 current(){return this.#live}
 image(){
   const x=new Uint8Array(128),v=new DataView(x.buffer)
   this.#gates.forEach((g,i)=>v.setUint32(i*4,g,true))
   return x
 }
 read(key,p,count,admitted=false){
   const g=this.#gates[address(key)]
   return interpolate(p,typed(count,admitted),g)
 }
 promote(expected,key,count,admitted=false){
   need(expected===this.#live)
   const j=address(key),before=this.#gates[j]
   if(typed(count,admitted)!==PAIR||before===Q)return this.#live
   this.#history.push([j,before])
   this.#gates[j]=Math.ceil((Q+before)/2)
   this.#live=Object.freeze({})
   return this.#live
 }
 undo(expected){
   need(expected===this.#live&&this.#history.length)
   const [j,g]=this.#history.pop()
   this.#gates[j]=g
   this.#live=Object.freeze({})
   return this.#live
 }
}
module.exports={Machine,Q,interpolate}
