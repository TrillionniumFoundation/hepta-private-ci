'use strict';
// Row addresses are packed predicates, high bit first.
const {weights}=require('./bp_weights.json');
const {motor}=require('./sg_motor.json');
const {selector}=require('./sg_model.cjs');
const {read}=require('./sg_motor.cjs');
const {compact}=require('./bp_logic.cjs');
const {check,good}=require('./sv_form.cjs');
const verbs=['stop','pick-up','put-down','stack','unstack','move','pick','drop','denied'];
const ids=Array.from({length:16},(_,i)=>i);
function design(){
  const w=weights.slice(0,4).map(t=>t.slice());
  const row=f=>ids.map(i=>f(...[8,4,2,1].map(b=>!!(i&b))));
  w.push(row((held,ready,object,done)=>done?0:held?(ready&&object?3:2):ready?(object?4:1):8));
  w.push(row((drop,pick,carry,fetch)=>drop?7:pick?6:carry||fetch?5:0));
  w.push(row((eligible,ready,stacked,table)=>!eligible?0:ready?(table?3:2):stacked?1:0));
  w.push(row((wanted,here,canPick,same)=>!wanted?0:!here?1:canPick?(same?3:2):0));
  check(good(w),'policy');return w;
}
function ordinary(r,a,b,c,d){
  if(r===4){
    if(d)return 0;
    if(a)return b&&c?3:2;
    if(!b)return 8;
    return c?4:1;
  }
  if(r===5){
    if(a)return 7;
    if(b)return 6;
    if(c||d)return 5;
    return 0;
  }
  if(r===6){
    if(a&&b&&d)return 3;
    if(a&&b)return 2;
    if(a&&c)return 1;
    return 0;
  }
  if(!a)return 0;
  if(!b)return 1;
  if(!c)return 0;
  return 2+Number(d);
}
function connect(s,m,w,direct=false){
  check(good(s)&&good(m)&&good(w),'bank');
  const api=compact(s),calls=[0,0,0,0,0,0];
  const code=read(s,7,3,0);
  check(code===3||code===4,'selector');
  return {
    calls,
    both(a,b){
      calls[0]++;
      return direct?a&&b:!!api.member(code-1,a,b);
    },
    higher(score,best){
      calls[1]++;
      return direct?score>best:read(m,5,best,score)===0;
    },
    policy(r,a,b,c,d){
      calls[r-2]++;
      if(direct)return ordinary(r,a,b,c,d);
      return read(w,r,2*Number(a)+Number(b),2*Number(c)+Number(d));
    }
  };
}
module.exports={design,ordinary,verbs,connect,selector,motor};
if(require.main===module)process.stdout.write(JSON.stringify({planner:design(),verbs})+'\n');
