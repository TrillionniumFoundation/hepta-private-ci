"use strict";

function chooseOneProbe({legal,capacity,stateId,draw,probe,record}) {
  if (!Array.isArray(legal)||!legal.length||!legal.every(a=>typeof a==="string"&&a.length>0)||new Set(legal).size!==legal.length)throw Error("finite distinct legal action strings required");
  const actions=Object.freeze([...legal]);
  if (!Number.isSafeInteger(capacity)||capacity<1)throw Error("positive integral primitive reservation required");
  const id=stateId();if(typeof id!=="string"||!id)throw Error("no public-state identity");
  record({kind:"start",id,actions,capacity});
  const candidate=draw(id,"candidate");
  if(!actions.includes(candidate)||stateId()!==id)throw Error("illegal candidate or mutated state");
  record({kind:"candidate",candidate});
  const result=probe(id,candidate,capacity);
  if(!result||!Number.isSafeInteger(result.used)||result.used<1||result.used>capacity||typeof result.receipt!=="string"||!result.receipt||stateId()!==id)throw Error("invalid or uncharged simulated future");
  if(result.status==="complete"){if(typeof result.bit!=="boolean")throw Error("missing complete bit");}
  else if(result.status==="primitive_cap"){if(result.bit!==null||result.used!==capacity)throw Error("cap with invented bit or incomplete charge");}
  else throw Error("ordinary/reconciliation failures cannot be transformed into a mathematical fallback");
  record({kind:"probe",...result});
  let fallback=null;
  if(result.status==="primitive_cap"||result.bit){fallback=draw(id,"independent_fallback");if(!actions.includes(fallback)||stateId()!==id)throw Error("illegal fallback or mutated state");}
  const action=fallback===null?candidate:fallback;
  record({kind:"choice",action,candidate,fallback,real_transition_yet_to_be_drawn:true});
  return action;
}

module.exports = {chooseOneProbe};
