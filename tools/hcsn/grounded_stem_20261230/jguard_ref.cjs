// Finite state closure; a commit is an index change, never an arbitrary external side effect.
"use strict";
function prove(){
  const heads=[[0,0],[1,0],[2,0],[3,0],[2,1],[2,2],[2,3]];
  const past=[[0],[0,1],[0,2],[0,1,3]],used=t=>Number(t===1||t===3);
  const need=b=>{if(!b)throw Error("index")};
  function decide(g,t,op,a,b){
    const x=heads[g][t];
    if(a!==x||b!==x)return "unsynced";
    if(t===1&&heads[g][0]!==2)return "closed";
    if(op==="put"&&x>=2)return "closed";
    if((op==="put"&&x===1)||(op==="stop"&&x>=2))return "repeat";
    const target=heads[g].slice();
    target[t]=op==="put"?1:x+2;
    const i=heads.findIndex(v=>v[0]===target[0]&&v[1]===target[1]);
    need(i>=0);return i;
  }
  const agenda=[[0,[0,0,0,0],0]],seen=new Set(),pair=new Set();
  let moves=0,repair=0,rollback=0,stop=0,repeats=0;
  while(agenda.length){
    const [g,copies,total]=agenda.shift(),key=[g,...copies,total].join(",");
    if(seen.has(key))continue;
    seen.add(key);
    const [A,B]=heads[g];need(total===used(A)+used(B)&&total<=1);
    if(copies.every(x=>!x))pair.add([A,B].join(","));
    for(let t of [0,1]){
      const k=2*t,v=heads[g][t],a=copies[k],b=copies[k+1];
      need(past[v].includes(a)&&past[v].includes(b));
      // Earlier values are independently restorable. Sequential restoration also covers paired rollback.
      for(let index of [k,k+1])for(let old of past[copies[index]]){
        if(old===copies[index])continue;
        let q=copies.slice();q[index]=old;agenda.push([g,q,total]);rollback++;
      }
      function project(next,n){
        let d=copies.slice();
        for(let i=0;i<=2;i++){
          if(i>0)d[k+i-1]=heads[next][t];
          agenda.push([next,d.slice(),n]);
        }
      }
      if(a!==v||b!==v){
        project(g,total);repair++;
      }
      for(let op of ["put","stop"]){
        let y=decide(g,t,op,a,b);
        if(a!==v||b!==v)need(y==="unsynced");
        if(y==="repeat"){repeats++;continue}
        if(typeof y!=="number"){stop++;continue}
        project(y,total+Number(op==="put"));moves++;
      }
    }
  }
  need(pair.size===heads.length);
  // After projection rollback on A, retaining g=6 blocks the initial permit.
  // Reverting the visible index too makes exactly the same permit admissible again.
  need(decide(6,0,"put",0,0)==="unsynced"&&decide(0,0,"put",0,0)===1);
  return {states:seen.size,advances:moves,repeat:repeats,blocked:stop,sync:repair,rollback,
          projected_states_with_all_copies_reset:pair.size,min_logical_bits:Math.ceil(Math.log2(pair.size)),
          max_effects_under_monotonicity:1,all_visible_records_rewound_allows_second_effect:true};
}
if(typeof module!=="undefined"&&require.main===module)console.log(JSON.stringify(prove(),null,2));
