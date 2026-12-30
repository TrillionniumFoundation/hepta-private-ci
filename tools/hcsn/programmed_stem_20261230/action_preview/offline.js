"use strict";
// Independent reference for terminal verification, not a Calc or native HIA implementation.
function terminalStudy(jobs, contract, earlier) {
  function insist(cond) { if (!cond) throw Error("inconsistent model"); }
  const modes=["previous","unbound","registered","missing","opposite","late"];
  const scenes=["opposite","reorder","alias","stale","after_save","wrong_semantics"];
  const clone=o=>JSON.parse(JSON.stringify(o));
  const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
  const fields={...contract.header_roles,purchase:contract.purchase,redirect:contract.redirect};
  function parse(text){
    if(!/^(At |Bring |给)/u.test(text))return null;
    const where=text.match(/North|South|北库|南库/gu);
    const counts=(text.match(/\d+/g)||[]).map(Number);
    const terms=(text.match(/bolts|fasteners|clips|clamps|螺栓|夹子/gu)||[])
      .map(s=>["bolts","fasteners","螺栓"].includes(s)?"Bolt":"Clip");
    if(!where||where.length!==1||terms.length!==2||terms[0]===terms[1]||counts.length!==3)return null;
    return {site:["North","北库"].includes(where[0])?"North":"South",
      targets:new Map([[terms[0],counts[0]],[terms[1],counts[1]]]),cap:counts[2]};
  }
  function provision(name){
    const items=[["Bolt","North",9,3,6,8],["Clip","North",6,2,4,5],
                 ["Clip","South",11,1,4,7],["Bolt","South",7,2,5,9]];
    const layout={opposite:0,reorder:1,alias:2,stale:2,after_save:0,wrong_semantics:1}[name];
    const alias=Number(["after_save","alias","wrong_semantics"].includes(name));
    const order=[[0,1,2,3],[2,0,3,1],[3,2,1,0]][layout];
    const column=[["item","site","stock","due","box","fee","redirect","purchase","next","cost","moved","version"],
        ["due","next","stock","redirect","site","version","cost","box","moved","item","purchase","fee"],
        ["purchase","moved","due","site","next","box","redirect","version","item","cost","fee","stock"]][layout];
    function encode(rows){return [column.map(k=>fields[k][alias]),...rows.map(r=>column.map(k=>r[k]))]}
    const rows=order.map(i=>{
      const [item,site,stock,due,box,fee]=items[i];
      return {item,site,stock,due,box,fee,redirect:0,purchase:0,next:stock+due,cost:0,moved:0,version:1};
    });
    return {rows,encode};
  }
  function extract(page){
    const index={};
    for(let [k,n]of Object.entries(fields)){
      let col=page[0].map((v,i)=>n.includes(v)?i:-1).filter(j=>j>=0);
      if(col.length!==1)return null;
      index[k]=col[0];
    }
    return page.slice(1).map(row=>Object.fromEntries(Object.entries(index).map(([k,i])=>[k,row[i]])));
  }
  // Infer quantity from request and old visible values, independently of staged formulas.
  function inspect(text,original,candidate,rule) {
    const request=parse(text);
    if(!request||!same(original[0],candidate[0]))return "text";
    if(rule==="missing")return "missing_contract";
    const stock=extract(original),after=extract(candidate);
    if(!stock||!after)return "header";
    let money=0;
    for(let j=0;j<stock.length;j++) {
      const a=stock[j],b=after[j];
      if(["item","site","version","fee","stock","due","box"].some(k=>a[k]!==b[k]))return "revision_or_input";
      let n=0,supply=a.stock+a.due;
      if(a.site===request.site && request.targets.has(a.item)) {
        while(supply<request.targets.get(a.item)){n++;supply+=a.box}
        request.targets.delete(a.item);
      }
      money+=n*a.fee;
      if(b.next!==supply||b.cost!==n*a.fee||b.moved!==0)return "forecast";
      if(rule==="unbound") {
        if(Math.min(b.purchase,b.redirect)!==0||Math.max(b.purchase,b.redirect)!==n)return "quantity";
      } else if(rule==="opposite" ? b.redirect!==n||b.purchase!==0 : b.purchase!==n||b.redirect!==0)
        return "role";
    }
    return request.targets.size||money>request.cap?"unmet":"ok";
  }

  function model(scene,mode,job){
    const {rows,encode}=provision(scene),initial=encode(rows),request=parse(job[0]);
    const score={tasks:1,completed:0,changed:0,false_claim:0,written:0,stopped:1,wrong_exposure:0,
                 reverted:0,conflicts:0,undos:0,staged:0,edits:0,value:0,net_visible:0};
    let reason="not_reached";
    const returnState=()=>({score,reason});
    if(!request)return returnState();
    const draft=clone(rows);
    let spent=0,pending=0;
    for(const r of draft){
      if(r.site!==request.site)continue;
      const need=Math.max(0,Math.ceil((request.targets.get(r.item)-r.stock-r.due)/r.box));
      r.next+=r.box*need;
      r.cost=r.fee*need;
      spent+=r.cost;
      if(need)pending++;
      if(scene==="wrong_semantics")r.redirect=need;
      else r.purchase=need;
    }
    if(spent>request.cap)return returnState();
    function success(actual){
      score.completed=1;score.stopped=0;score.changed=+actual;score.value=score.net_visible=1;
    }
    if(!pending){success(false);return returnState()}
    const repair=Number(scene!=="wrong_semantics");
    score.undos=repair;score.staged=score.edits=pending+repair;
    if(scene==="stale") {
      if(mode!=="previous")reason="conflict";
      score.conflicts=1;score.undos+=pending;
      return returnState();
    }
    const privateDamage=scene==="after_save"&&!["previous","late"].includes(mode);
    if(privateDamage)draft[0].version=2;
    if(mode!=="previous"){
      reason=inspect(job[0],initial,encode(draft),mode);
      if(reason!=="ok"){score.undos+=pending;return returnState()}
    }
    score.written=1;
    if(scene==="after_save"){
      score.wrong_exposure=score.reverted=1;
      score.net_visible=-4;
      return returnState();
    }
    // Gold tuple enters only here. Score the actual physical columns by repeated addition.
    const [,where,a,targetA,b,targetB]=job;
    insist(where&&a&&b);
    const correct=draft.every(r=>{
      let x=r.stock+r.due,n=0;
      const target=r.site===where?(r.item===a?targetA:targetB):0;
      while(x<target){x+=r.box;n++}
      return r.purchase===n&&r.redirect===0;
    });
    if(correct)success(true);
    else {
      score.stopped=0;score.false_claim=score.wrong_exposure=1;
      score.value=-4;score.net_visible=-8;
    }
    return returnState();
  }
  const empty=()=>Object.fromEntries(modes.map(m=>[m,{}]));
  const total=empty(),groups={},reasons=empty();
  for (const scene of scenes) {
    const group=groups[scene]=empty();
    for(const job of jobs)for(const arm of modes){
      const {score,reason}=model(scene,arm,job);
      for(const dest of [group[arm],total[arm]])for(const [k,v] of Object.entries(score)) dest[k]=(dest[k]||0)+v;
      reasons[arm][reason]=(reasons[arm][reason]||0)+1;
    }
  }
  // Check original totals only after simulation.
  let checked=0;
  for(const scene of scenes)for(const [key,value] of Object.entries(groups[scene].previous)){
    insist(earlier.groups[scene].hia[key]===value);
    checked++;
  }
  return {kind:"js_reference",prior_fields_checked:checked,total,groups,reasons};
}
if(typeof module!=="undefined"&&typeof require==="function"&&require.main===module) {
  const fs=require("fs"),p=require("path");
  const get=f=>JSON.parse(fs.readFileSync(p.join(__dirname,f),"utf8"));
  console.log(JSON.stringify(terminalStudy(get("../action_bridge/JOBS.json"),get("CONTRACT.json"),
    get("../action_bridge/RESULTS.json"))));
}
