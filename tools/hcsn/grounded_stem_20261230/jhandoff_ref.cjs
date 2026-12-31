// Reachability under a trusted, single initiating authority and replay of authentic messages.
"use strict";
function check(pcast,prior,hash) {
  function need(x){if(!x)throw Error("invariant")}
  const packet=JSON.parse(pcast), archive=JSON.parse(prior);
  const req=packet.clean.rows,plan=hash(JSON.stringify(req));
  need(plan===archive.android.reply.plan&&plan===packet.plan);
  const states=[0,1,0].map(s=>req.map(([r,o,n])=>[r,o,s?n:o,s?n-o:0]));
  const digests=states.map(arr=>hash(JSON.stringify(arr)));
  need(JSON.stringify(digests)===JSON.stringify(archive.android.reply.digests));
  const csv=states.map(rows=>rows.map(x=>x.join(",")+"\n").join(""));
  need(csv[0]===csv[2]&&csv[0]!==csv[1]);
  // A+ B+ permit dispatch. Am may transfer, A- B- may only close. X is terminal.
  // Mail bit 0 = A application, 1 = A retirement, 2 = B application, 3 = B retirement.
  // A terminal phase can always resend its persisted receipt so no ack queue is necessary.
  const todo=[["A+",0,0,0,0]],seen=new Set();
  const used=x=>x===1||x===3;
  let transitions=0,pendingCanWin=false,destinationCanApply=false;
  while(todo.length){
    const current=todo.shift(),key=current.join(":");
    if(seen.has(key))continue;
    seen.add(key);
    const [r,a,b,m,effects]=current;
    need(effects===Number(used(a))+Number(used(b))&&effects<=1);
    if(r.startsWith("B")||b!==0)need(a===2);
    if(r==="X")need(a>=2&&(b===0||b>=2));
    if(used(b))destinationCanApply=true;
    if(r==="Am"&&a===0&&(m&1))pendingCanWin=true;
    const add=(q=r,x=a,y=b,mail=m,total=effects)=>{
      transitions++;
      todo.push([q,x,y,mail,total]);
    };
    if(r!=="X")add(r,a,b,m|({"A+":1,Am:2,"A-":2,"B+":4,"B-":8})[r]);
    if(r==="A+")add("Am");
    if(r==="A+"||r==="Am")add("A-");
    if(r==="B+")add("B-");
    if((r==="Am"||r==="A-")&&a>=2)add(r==="Am"&&a===2?"B+":"X");
    if(r==="B-"&&b>=2)add("X");
    if(m&1)add(r,a===0?1:a,b,m,effects+Number(a===0));
    if(m&2)add(r,a<2?a+2:a);
    if(m&4)add(r,a,b===0?1:b,m,effects+Number(b===0));
    if(m&8)add(r,a,b<2?b+2:b);
  }
  need(pendingCanWin&&destinationCanApply);
  const edges=[[0,1],[0,2],[1,3]];
  let stable=0,repair=0,hold=0;
  for(let i=0;i<4;i++)for(let j=0;j<4;j++){
    if(i===j)stable++;
    else if(edges.some(([x,y])=>(x===i&&y===j)||(x===j&&y===i)))repair++;
    else hold++;
  }
  return {source:hash(pcast),plan,digests,csv_sha256:csv.map(x=>hash(x)),old_before_equals_undo:csv[0]===csv[2],
          states:seen.size,transitions,max_effects:1,retire_requested_can_still_apply:pendingCanWin,
          transfer_executable:destinationCanApply,local_pair:{stable,repair,hold}};
}
if(typeof module!=="undefined"&&require.main===module) {
  const fs=require("node:fs"),crypto=require("node:crypto"),path=require("node:path");
  const read=f=>fs.readFileSync(path.join(__dirname,f),"utf8");
  const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
  console.log(JSON.stringify(check(read("pcast_cpu.json"),read("regional_hosts.json"),sha),null,2));
}
