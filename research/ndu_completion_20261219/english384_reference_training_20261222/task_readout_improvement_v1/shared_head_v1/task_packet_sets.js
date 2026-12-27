"use strict";
function deriveOriginalTaskPackets(rank) {
  const Q=16777216;
  function need(x,m){if(!x)throw Error(m);}
  need(rank.choice_bindings.length===240, "same complete public choice registry");
  const ids={left:[new Set(),new Set()],right:[new Set(),new Set()]};
  for(const row of rank.choice_bindings){
    const c=rank.packet_sets.controls[row.controls].values;
    need([0,Q].includes(c[3])&&[0,Q].includes(c[4]), "original refine controls");
    ids.left[c[3]===Q?1:0].add(row.left);
    ids.right[c[4]===Q?1:0].add(row.right);
  }
  const full=[],prefix=[];
  for(const side of ["left","right"]){
    need(ids[side][0].size===16&&ids[side][1].size===32, "same16prefix32full");
    for(const level of [0,1]){
      for(const id of [...ids[side][level]].sort((a,b)=>a-b)){
        const values=rank.packet_sets[side][id].values;
        need(values.length===384&&values.every(x=>Number.isInteger(x)&&Math.abs(x)<=Q),
             "original public384 words");
        (level?full:prefix).push({values:values.slice(),origins:[{side,packet_id:id}]});
      }
    }
  }
  need(new Set(full.map(x=>JSON.stringify(x.values))).size===64, "distinct shared full keys");
  need(new Set(prefix.map(x=>JSON.stringify(x.values))).size===32, "distinct shared prefix keys");
  return {full,prefix};
}
