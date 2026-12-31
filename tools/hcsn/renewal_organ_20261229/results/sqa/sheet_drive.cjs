'use strict'
// Hand-assigned integer synapses, compiled onto the five-tick physical address carrier.
const {materialize}=require('../openpi/child_openpi.cjs')
const {createHash}=require('node:crypto')
const clock=require('./row_clock.cjs')
const patient=require('./row_clock.json').selected
const {decode}=clock.decoder(patient)
const sha=x=>createHash('sha256').update(x).digest('hex')
const names={
  ask:'literal synonym first adjacent person location time label late ordinal second_label bias',
  cell:'exact complete several text year qualified frequent common metric partial ambiguity bias',
  measure:'literal synonym scalar time metric label nearby order predicate where specific bias',
  scope:'pronoun explicit new_request unique multiple anchored ordinal literal exclusion total open bias',
  answer:'same_head plural general other carry pronoun mentioned type sort context present bias',
  replay:'strong unique weak omitted intersect whole changed one refers history different bias',
  wide:'both phrase peer exact common_head stem same_old same_type needed long or bias'
}
const weights={
 ask:    [18,10, 8, 4,12,13,14, 5,-6,-6, 4,-4],
 cell:   [14, 4, 7, 4, 5, 6,-5,-9,-9,-3,-7,-9],
 measure:[14, 8, 7, 9, 5,-4, 8, 5, 6, 4, 6,-5],
 scope:  [ 9, 6,-6, 6, 2,-9, 4, 4,-8, 1, 3,-6],
 answer: [ 5, 4, 3, 4, 7, 6,-4,-3, 4, 4, 3,-5],
 replay: [-9,-4, 1, 3, 3,-3, 3, 3, 4, 3,-4,-9],
 wide:   [ 5, 6, 4, 3,-4, 4, 2, 1, 8,-2, 1,-12]
}
function dot(w,i){let a=0;for(let j=0;j<12;j++)if((i>>j)&1)a+=w[j];return a}
function planes(w=weights){
 if(JSON.stringify(Object.keys(w))!==JSON.stringify(Object.keys(names)))throw Error('roles')
 for(const k in names)if(names[k].split(' ').length!==12||w[k].length!==12||w[k].some(x=>!Number.isInteger(x)||Math.abs(x)>64))throw Error('word '+k)
 const {all,report,fields}=materialize(w,sha)
 return {projection:{weights:w,names,report,fields},bank:Object.fromEntries(Object.entries(all).map(([k,v])=>[k,v.cells]))}
}
function arithmetic(w=weights){
 return Object.fromEntries(Object.entries(w).map(([k,a])=>[k,Int16Array.from({length:4096},(_,i)=>dot(a,i))]))
}
const mask=(...flags)=>{
 if(flags.length!==11)throw Error('arity')
 let m=2048
 for(let i=0;i<11;i++)if(flags[i])m|=1<<i
 return m
}
function lane(size,kind){
 const pairs=Array.from({length:size},()=>[131071,patient.cold])
 const bits=new Uint8Array(size)
 function read(){
  return pairs.map((p,i)=>{
   if(kind==='static')return 0
   if(kind==='previous'||kind==='linear')return bits[i]
   const u=decode(p[1])
   if(p[1]<patient.rows[u][0]||p[1]>patient.rows[u][1])throw Error('illegal band')
   return u
  })
 }
 function push(selected){
  for(let i=0;i<size;i++){
   const b=+selected.has(i)
   if(kind==='static')continue
   if(kind==='linear'||kind==='previous')bits[i]=(kind==='previous'?0:bits[i]>>1)|(b<<7)
   else pairs[i]=clock.write(patient,pairs[i],b)
  }
 }
 return {read,push}
}
module.exports={names,weights,dot,planes,arithmetic,mask,lane,sha}
