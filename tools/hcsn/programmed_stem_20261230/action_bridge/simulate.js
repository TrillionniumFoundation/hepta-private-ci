"use strict";
// Independent deterministic mathematical model. No actual device, office, OS file transaction,
// native HIA execution or UNO session is simulated as evidence. The CLI reads local fixtures only.
function bridgeModel(weights, requests, smoke) {
  const assert = (ok,why) => { if(!ok) throw Error(why) };
  const equal = (a,b) => JSON.stringify(a)===JSON.stringify(b);
  const clone = v => JSON.parse(JSON.stringify(v));
  const keys = Object.keys(weights.header);
  const names = new Map(weights.entities.flatMap(group=>group.map(x=>[x,group[0]])));
  const scenarios = {
    regular:[0,0,0],opposite:[0,0,1],reorder:[1,0,1],alias:[2,1,1],
    mixed:[1,1,1],duplicate:[2,1,0],lost_preview:[1,1,0],stale:[2,0,1],
    after_save:[0,1,1],wrong_semantics:[1,1,1],bad_cost:[2,0,1],unknown_title:[1,0,1]
  };
  const arms = ["q24_js","integer","reset","blind"];
  function compile(text) {
    let m;
    if((m=/^Bring (\w+) to (\d+) and (\w+) to (\d+) in (\w+)\. Budget (\d+)\.$/.exec(text)))
      m=[m[5],m[1],m[2],m[3],m[4],m[6]];
    else if((m=/^At (\w+), restock (\w+) to (\d+) and (\w+) to (\d+)\. Spend at most (\d+)\.$/.exec(text)))
      m=m.slice(1);
    else if((m=/^给(\p{L}+)补货，(\p{L}+)补至(\d+)，(\p{L}+)补至(\d+)，预算(\d+)。$/u.exec(text)))
      m=m.slice(1);
    else return null;
    let [site,a,x,b,y,limit]=m;
    [site,a,b]=[site,a,b].map(k=>names.get(k.toLowerCase()));
    if(!["north","south"].includes(site) || !equal([a,b].sort(),["bolt","clip"]))return null;
    if(![x,y,limit].every(z=>Number(z)>0 && Number(z)<=100))return null;
    return {site,wants:[[a,+x],[b,+y]],limit:+limit};
  }

  function controller(text, board, arm) {
    const q=weights.fixed_point;
    let time=0;
    let slots=[[0,0],[0,0]];
    const history=[];
    const lerp = (a,b,t) => {
      for(const x of [a,b,t])assert(Number.isSafeInteger(x) && x>=0 && x<=q,"Q24 bounds");
      // Exact JS reference only. An independent integer branch never substitutes for a native call.
      return arm==="q24_js" ?
        Number((BigInt(a)*BigInt(q-t)+BigInt(b)*BigInt(t))/BigInt(q)) :
        Math.floor((a*(q-t)+b*t)/q);
    };
    const mul=(w,x)=> arm==="q24_js" ? Math.sign(w)*lerp(0,Math.abs(w)*4096,+x*4096) : w*Number(x);
    const admit=(k,bits)=>{
      assert(weights[k].length===bits.length,"feature count");
      const t=k==="place_item"?"place":k;
      return weights[k].reduce((s,w,j)=>s+mul(w,bits[j]),0)>=weights[t+"_threshold"];
    };
    function edit(column) {
      const z=mul(weights.bind,1);
      slots=[0,1].map(i=>[0,1].map(j=>((i^j)===column)?z:-z));
      time=lerp(time,q,weights.pulse);
      history.push({column,time,slots});
    }
    function pick() {
      const score=weights.prior.map((b,i)=>b+mul(slots[0][i],time>=weights.pulse)-mul(slots[1][i],time>=weights.pulse));
      return +(score[1]>score[0]);
    }
    function end(status) {
      if(status.startsWith("stop/") && status!=="stop/changed_after_save")board.discard();
      return {history,status};
    }

    const order=compile(text);
    if(!order)return end("stop/goal");
    const raw=board.screen(),header=raw[0],index={};
    for(const k of keys) {
      const ids=header.map((h,i)=>weights.header[k].includes(h)?i:-1).filter(i=>i>=0);
      if(ids.length!==1)return end("stop/binding_or_budget");
      index[k]=ids[0];
    }
    const normalize=page=>page.slice(1).map(row=>Object.fromEntries(keys.map(k=>[k,row[index[k]]])));
    const initial=normalize(raw),desired=clone(initial);
    const plans=[];
    let total=0;
    for(const [sku,n] of order.wants) {
      const matches=[];
      initial.forEach((r,j)=>{
        const site=names.get(r.place.toLowerCase()),item=names.get(r.item.toLowerCase());
        if(admit("place_item",[site===order.site,item===sku,!!(r.u||r.v)]))matches.push(j);
      });
      if(matches.length!==1)return end("stop/binding_or_budget");
      const j=matches[0],r=initial[j];
      const base=r.have+r.due,size=r.pack;
      const qty=Math.max(0,Math.ceil((n-base)/size));
      const fee=mul(r.price,qty);
      if(qty>0)plans.push({j,qty,fee,base,next:base+mul(size,qty)});
      total+=fee;
    }
    if(total>order.limit)return end("stop/binding_or_budget");
    if(!plans.length)return end(equal(board.readOriginal(),raw)?"unchanged":"stop/stale");
    for(const {j,qty,fee,base,next} of plans) {
      if(arm==="reset"){time=0;slots=[[0,0],[0,0]]}
      for(let attempt=0;attempt<2;attempt++){
        let col=pick(),slot="uv"[col];
        board.enter(j,index[slot],qty);
        desired[j][slot]=qty;
        desired[j].next=next;
        desired[j].cash=fee;
        if(arm==="blind")break;
        const seen=normalize(board.screen()),r=seen[j];
        if(admit("recognize",[r.next===next,r.cash===fee,r.move===0,false])){
          if(!equal(seen,desired))return end("stop/side_effect");
          edit(col);
          break;
        }
        if(attempt || !admit("recognize",[r.next===base,r.cash===0,r.move===qty,false]))
          return end("stop/bad_preview");
        board.undo();
        desired[j]=clone(initial[j]);
        if(!equal(normalize(board.screen()),desired))return end("stop/undo");
        edit(1-col);
      }
    }
    if(arm!=="blind"){
      const review=normalize(board.preview());
      if(!admit("guard",[true,plans.length<=2,equal(review,desired),
          review.reduce((v,r)=>v+r.cash,0)===total,total<=order.limit,history.length>0,false]))
        return end("stop/readback");
    }
    if(!board.publish())return end("stop/conflict");
    if(arm!=="blind"&&!equal(normalize(board.readOriginal()),desired)) {
      board.restore();
      return end("stop/changed_after_save");
    }
    return end("complete");
  }

  function trial(scene,job,arm) {
    const [version,alias,flip]=scenarios[scene];
    const original=[
      ["Bolt","North",9,3,6,8],["Clip","North",6,2,4,5],
      ["Clip","South",11,1,4,7],["Bolt","South",7,2,5,9]];
    const sequence=[[0,1,2,3],[2,0,3,1],[3,2,1,0]][version];
    const fields=[keys,[3,8,2,6,1,11,9,4,10,0,7,5].map(i=>keys[i]),
      [7,10,3,1,8,4,6,11,0,9,5,2].map(i=>keys[i])][version];
    const headers=fields.map(k=>scene==="unknown_title"&&k==="pack"?"Size":weights.header[k][alias]);
    let rows=sequence.map(i=>{
      const [item,place,have,due,pack,price]=original[i];
      return {item,place:scene==="duplicate"?"North":place,have,due,pack,price,u:0,v:0,rev:1};
    });
    const physical=r=>flip^Number(scene==="mixed"&&r.item==="Clip");
    function display(data){
      return [headers,...data.map(r=>{
        const slot=physical(r)^Number(scene==="wrong_semantics");
        const intended=slot?r.v:r.u;
        const move=slot?r.u:r.v;
        const next=r.have+r.due+(scene==="lost_preview"?0:r.pack*intended);
        const cash=r.price*intended+Number(scene==="bad_cost");
        let row={...r,move,next,cash};
        return fields.map(k=>row[k]);
      })];
    }
    const baseline=clone(rows),stack=[];
    let live=clone(rows),exposed=null;
    let tries=0,undos=0,reverted=0,conflicts=0;
    function undo(){
      assert(stack.length,"empty undo");
      rows=stack.pop();
      undos++;
    }
    const board={
      screen:()=>display(rows),
      readOriginal:()=>display(live),
      enter(j,c,n){
        assert(["u","v"].includes(fields[c])&&n>0,"write scope");
        stack.push(clone(rows));
        rows[j][fields[c]]=n;
        tries++;
      },
      undo,
      discard(){while(stack.length)undo();assert(equal(rows,baseline),"draft survived")},
      preview:()=>display(rows),
      publish(){
        if(scene==="stale"){live[0].rev++;conflicts++;return false}
        live=clone(rows);
        if(scene==="after_save")live[0].rev++;
        exposed=clone(live);
        return true;
      },
      restore(){live=clone(baseline);reverted++}
    };
    const {history,status}=controller(job[0],board,arm);
    // The remaining code scores physical state and task validity after the model has finished.
    const expected=[0,0,0,0];
    let valid=job.length===7;
    if(valid) {
      const [,site,a,x,b,y,limit]=job;
      let charge=0;
      for(const [sku,min] of [[a,x],[b,y]]){
        const hits=baseline.map((r,j)=>r.item===sku&&r.place===site?j:-1).filter(j=>j>=0);
        if(hits.length!==1){valid=false;break}
        const i=hits[0],r=baseline[i];
        while(r.have+r.due+expected[i]*r.pack<min)expected[i]++;
        charge+=expected[i]*r.price;
      }
      if(charge>limit)valid=false;
    }
    const bought=r=>physical(r)?r.v:r.u;
    const moved=r=>physical(r)?r.u:r.v;
    const correct=data=>valid&&data.every((r,i)=>r.rev===1&&bought(r)===expected[i]&&moved(r)===0);
    let announced=status==="complete"||status==="unchanged";
    let good=announced&&correct(live);
    let bad=announced&&!good;
    const boxes=live.reduce((a,r)=>a+bought(r),0);
    const transfers=live.reduce((a,r)=>a+moved(r),0);
    if(!announced)assert(boxes===0&&transfers===0,"dirty stop");
    return {history,status,boxes,transfers,counters:{tasks:1,completed:+good,changed:+(good&&boxes>0),
        false_claim:+bad,stopped:+!announced,value:Number(good)-4*Number(bad),
        wrong_exposure:+(exposed!==null&&!correct(exposed)),staged:tries,undos,edits:history.length,
        conflicts,reverted}};
  }

  const add=(dest,v)=>Object.keys(v).forEach(k=>dest[k]=(dest[k]||0)+v[k]);
  const groups={},totals=Object.fromEntries(arms.map(a=>[a,{}]));
  let checked=0;
  for(let scene of Object.keys(scenarios)){
    let group=groups[scene]=Object.fromEntries(arms.map(a=>[a,{}]));
    requests.forEach((job,i)=>{
      let previous=null;
      for(const arm of arms){
        const row=trial(scene,job,arm);
        if(arm==="q24_js"){
          previous=row;
          if(i===smoke.job_index){
            const old=smoke.records.find(z=>z[0]===scene);
            if(old){
              const limited=[scene,row.status,row.counters.undos,row.boxes,row.transfers,!!row.counters.completed];
              assert(equal(old,limited),"development trace differs");
              checked++;
            }
          }
        }
        if(arm==="integer")assert(equal(previous,row),"arithmetic disagreement");
        add(group[arm],row.counters);
        add(totals[arm],row.counters);
      }
    });
  }
  assert(checked===5,"missing comparison");
  return {scope:"independent_js_reference_only",verified_smoke_fields:checked,
          simulated_episodes:Object.keys(scenarios).length*requests.length*arms.length,totals,groups};
}

if(typeof module!=="undefined" && typeof require==="function" && require.main===module) {
  const fs=require("fs"),path=require("path");
  const input=file=>JSON.parse(fs.readFileSync(path.join(__dirname,file),"utf8"));
  console.log(JSON.stringify(bridgeModel(input("FIELD.json"),input("JOBS.json"),input("SMOKE.json"))));
}
