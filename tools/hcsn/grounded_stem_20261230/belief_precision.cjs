"use strict"
// Finite-horizon error budget. Never treats a failed step as a valid output.
function controller(lib){
  const {Q,bounds,pack,unpack,contractedBound,checkK,propagate,within,need,sum}=lib
  const widths=[12,16,20,24,28,32,40,48]
  const exponent=16, span=512
  const top=Q*(1000001n**2n)/(999999n**2n)
  const ceil=(n,d)=>(n+d-1n)/d
  const cost=m=>ceil(2n*top,(1n<<BigInt(m))-1n)
  const fixed={fixed24:24,fixed28:28,fixed48:48}
  function ceiling(policy,t,H){
    need(Number.isInteger(t)&&Number.isInteger(H)&&0<=t&&t<=H&&H<=1024,'horizon')
    if(policy==='greedy'||Object.hasOwn(fixed,policy))return top
    if(policy==='ramp')return Q+(top-Q)*BigInt(t+1)/BigInt(H+1)
    need(policy==='reserve32'||policy==='reserve48','policy')
    const max=policy==='reserve32'?32:48
    need(Q+BigInt(H+1)*cost(max)<=top,'no reserve')
    return top-BigInt(H-t)*cost(max)
  }
  function choose(raw,prior,policy,t,H){
    const limit=ceiling(policy,t,H)
    const choices=Object.hasOwn(fixed,policy)?[fixed[policy]]:widths
    let probes=0
    for(const m of choices){
      probes++
      const cfg=bounds(m,exponent,span)
      let candidate
      try{
        candidate=pack(raw,cfg,prior)
      }catch(e){
        if(e.message==='exponent span'||e.message==='mass')continue
        throw e
      }
      if(candidate.certificate<=limit){
        need(within(candidate.certificate,1n,1000000n),'invalid ceiling')
        return {...candidate,status:'updated',t,H,policy,probes,m,
          payload:raw.length*(m+exponent)+64+(Object.hasOwn(fixed,policy)?0:3)}
      }
    }
    return {status:'uncertified',t,probes}
  }
  function start(prior,policy,H){
    need(Array.isArray(prior)&&prior.length>0&&prior.length<=8,'prior')
    for(const x of prior)need(typeof x==='bigint'&&x>=0n&&x<(1n<<64n),'prior')
    need(sum(prior)>0n,'empty prior')
    return choose(prior,Q,policy,0,H)
  }
  function next(state,k,y){
    need(state.status==='updated'&&state.t<state.H&&widths.includes(state.m),'active state')
    const allowed=ceiling(state.policy,state.t,state.H)
    need(typeof state.certificate==='bigint'&&state.certificate>=Q&&state.certificate<=allowed,'bad certificate')
    const old=unpack(state.words,bounds(state.m,exponent,span))
    checkK(k,old.length)
    const u=propagate(old,k,y)
    if(!sum(u))return {status:'unsupported',t:state.t+1,probes:0}
    const c=contractedBound(old,k,y,u,state.certificate)
    return choose(u,c,state.policy,state.t+1,state.H)
  }
  return {start,next,cost,ceiling,top,widths}
}
if(typeof module!=='undefined')module.exports=controller(require('./belief_ratio.cjs'))
