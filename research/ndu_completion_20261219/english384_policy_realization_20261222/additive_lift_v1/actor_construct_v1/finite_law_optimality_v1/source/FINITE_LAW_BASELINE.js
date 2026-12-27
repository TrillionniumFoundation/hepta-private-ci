"use strict";
function auditActualBaseline(A,G,H,g,teacher,policy,selected,lifecycle,ndu,result,original) {
  const {need,read,pack,cmp,zero,equal,integer,add,mul}=A;
  const {same,setSame,response,packed,checkResponse,serviceResponse}=G;
  need(lifecycle.complete&&ndu.complete&&result.complete&&result.first_error===null&&result.late_errors.length===0,"actual baseline complete");
  need(result.original_inputs_unchanged&&result.frozen_sources_unchanged&&result.same_runtime_before_after,"actual identity gates");
  need(lifecycle.parameter_updates===0&&lifecycle.encoder_forwards===0&&lifecycle.oracle_selection_calls===0,"actual fixed actor lifecycle");
  need(ndu.oracle_calls===0&&ndu.policy_optimization_calls===0&&!ndu.foreign_PhaseGraph_created,"actual NDU evaluation scope");
  need(Object.keys(lifecycle.nodes).length===400&&Object.keys(ndu.nodes).length===400,"actual reached closure size");
  same(lifecycle.roots,g.roots.queried,"actual roots under original law");
  same(Object.keys(lifecycle.nodes).sort(),Object.keys(ndu.nodes).sort(),"actual value node coverage");
  same(Object.keys(lifecycle.nodes).sort(),Object.keys(selected.nodes).sort(),"saved selected policy closure");
  const pins=Object.fromEntries(original.logical_inventory.rows.map(x=>[x.name,{bytes:x.bytes,sha256:x.sha256}]));
  for(const [name,pin] of Object.entries(result.logical_reads))same(pin,pins[name],"actual original logical input "+name);
  const inputs=original.baseline_input_observations;
  same(inputs["physical/science.frames"].pin,original.frame_pin,"same physical frozen law");
  const status=H.unwrap(original.baseline_H.status),start=H.unwrap(original.baseline_H.start),log=H.unwrap(original.baseline_H.read);
  need(status.state==="succeeded"&&status.exit_code===0&&status.output_complete&&status.output_durable&&
    status.terminal_publication_confirmed&&!status.timed_out&&!status.cancelled,"original actual H success");
  need(log.stdout.eof&&log.stderr.eof&&log.stderr.size===0&&status.log_bytes.stdout.stored===log.stdout.size,"actual H complete logs");
  same(status.job_id,start.job.id,"actual H identity");same(log.job_id,start.job.id,"actual H log identity");
  const stdout=JSON.parse(log.stdout.text);
  need(stdout.complete&&stdout.first_error===null&&stdout.output_members===8,"actual stdout completion");
  need(lifecycle.worlds.length===64&&new Set(lifecycle.worlds.map(x=>x.world)).size===64,"64 actual world records");
  const visited={},terminalWorlds=new Set(),terminalRisks=[0,0],counts={service:0,choice:0,terminal:0};
  const serviceByKind={},chosenSlots={},worldCosts=[];
  for(const world of lifecycle.worlds){
    need(Array.isArray(world.path)&&world.path.length>=1&&world.path.length<=32,"bounded actual path");
    need(lifecycle.roots.some(([id])=>id===world.path[0]&&g.nodes[id].support.includes(world.world)),"actual world root");
    let serviceClock=0;
    for(let i=0;i<world.path.length;i++){
      const id=world.path[i],n=lifecycle.nodes[id];need(n!==undefined&&n.support.includes(world.world),"actual path information cell");
      if(!visited[id])visited[id]=[];visited[id].push(world.world);
      if(n.kind==="service")serviceClock+=n.duration;
      if(i+1<world.path.length)need(Object.hasOwn(n.transitions,world.path[i+1]),"actual path transition");
      else need(n.kind==="terminal"&&id===world.terminal_gid,"actual terminal end");
    }
    const last=lifecycle.nodes[world.terminal_gid];
    need(serviceClock===world.clock&&serviceClock===last.state.t&&world.clock<=9,"actual clock from services");
    same(world.counts,last.state.counts,"actual final counters");same(world.outputs,last.state.outputs,"actual output slots");
    same(world.held,[0,0,0,0,0],"actual settled terminal");
    const assessment=last.terminal_assessments.find(x=>x.world===world.world);
    need(assessment!==undefined&&!terminalWorlds.has(world.world),"actual world assessment once");terminalWorlds.add(world.world);
    same(world.risk,assessment.risk,"world risk matches original assessment");
    world.risk.forEach((e,j)=>{need(e===0||e===1,"binary actual error");terminalRisks[j]+=e;});
    worldCosts.push({world:world.world,terminal_gid:world.terminal_gid,cost:assessment.cost,risk:world.risk});
  }
  setSame(Object.keys(visited),Object.keys(lifecycle.nodes),"actual paths cover closure");
  const values={},visiting=new Set(),teacherValueDifferences=[];
  function visit(id,depth=0){
    need(depth<=32&&!visiting.has(id),"bounded acyclic actual closure");
    if(values[id])return values[id];visiting.add(id);
    const n=lifecycle.nodes[id],originalNode=g.nodes[id];
    need(originalNode!==undefined&&n.id===id&&n.kind===originalNode.kind,"actual graph node identity");
    same(n.state,originalNode.state,"actual operational state");
    same(n.events,originalNode.events,"actual public event sequence");
    same(n.support,originalNode.support,"actual same support");
    setSame(visited[id],n.support,"world incidence equals conditional support");
    counts[n.kind]++;let r;
    if(n.kind==="terminal"){
      need(Object.keys(n.transitions).length===0&&n.terminal_assessments.length===n.support.length,"actual assessment coverage");
      setSame(n.terminal_assessments.map(x=>x.world),n.support,"actual terminal law");
      const risk=[0,1].map(j=>A.meanScalar(n.terminal_assessments.map(x=>[1,integer(x.risk[j])])));
      const utility=A.meanScalar(n.terminal_assessments.map(x=>[1,read(x.utility)]));
      const cost=read(originalNode.terminal_cost);
      for(const item of n.terminal_assessments){
        need(equal(read(item.cost),cost),"actual terminal cost");
        need(equal(read(item.utility),A.sub(A.sub(A.neg(cost),integer(item.risk[0])),integer(item.risk[1]))),"actual per-world payoff");
      }
      r=response([utility,utility],risk,utility);
      checkResponse(r,{value:originalNode.value,risk:originalNode.risk,mean_terminal_utility:originalNode.mean_terminal_utility},"actual terminal assessment law");
    }else if(n.kind==="service"){
      same(n.started_state,originalNode.started_state,"actual reservation state");
      same(n.held_p,originalNode.held_p,"actual held P");
      need(n.duration===originalNode.duration&&n.service===originalNode.service&&n.side===originalNode.side,"actual physical service");
      same(n.transitions,Object.fromEntries(originalNode.edges),"actual returned partition");
      serviceByKind[n.service]=(serviceByKind[n.service]||0)+1;
      if(n.service==="router"||n.service==="critic"){
        need(originalNode.edges.length===1,"single fixed input query outcome cell");
        const child=g.nodes[originalNode.edges[0][0]];
        need(child.kind==="choice","query returns to explicit choice");
        const key=JSON.stringify([child.query_input_q24,child.legal]);
        need(H.sha256(H.utf8(key))===n.query_public_key_sha256,"actual public-only input identity");
        same(n.scores_q32,lifecycle.nodes[child.id].scores_q32,"actual scores forwarded to owner choice");
      }
      r=serviceResponse(n.held_p,n.duration,originalNode.edges.map(([c,m])=>[m,visit(c,depth+1)]));
    }else{
      const selectedSlot=n.selected;
      need(originalNode.legal[selectedSlot]===true,"actual legal selected slot");
      same(selectedSlot,policy.by_gid[id],"actual shared table action");
      same(selectedSlot,selected.nodes[id].selected,"saved selected action");
      const available=originalNode.legal.map((v,i)=>v?i:null).filter(x=>x!==null);
      need(n.scores_q32.length===4&&n.scores_q32.every(x=>Number.isSafeInteger(x)&&Math.abs(x)<=4*4294967296),"actual score words");
      const highest=Math.max(...available.map(a=>n.scores_q32[a]));
      const ties=available.filter(a=>n.scores_q32[a]===highest);
      need(selectedSlot===(ties.length===1?ties[0]:3),"original unique-max/tie-to-Abstain selector");
      const child=originalNode.actions[String(selectedSlot)];
      same(n.transitions,{[child]:n.support.length},"actual committed transition");
      chosenSlots[selectedSlot]=(chosenSlots[selectedSlot]||0)+1;
      r=visit(child,depth+1);
    }
    values[id]=r;visiting.delete(id);checkResponse(r,ndu.nodes[id],"actual recursive value "+id);
    checkResponse(r,selected.nodes[id],"saved selected recursive value "+id);
    const scalar=A.readInterval(teacher.nodes[id].value);
    if(!equal(r.value[0],scalar[0])||!equal(r.value[1],scalar[1]))teacherValueDifferences.push({gid:id,actual:A.packInterval(r.value),scalar:A.packInterval(scalar)});
    return r;
  }
  for(const [id] of lifecycle.roots)visit(id);
  need(Object.keys(values).length===400,"entire actual value closure");
  const prefix=G.prefixes(g,"queried",values,{prefix_L:ndu.prefix_L,prefix_R:ndu.prefix_R},ndu.postprefix,ndu.episode);
  checkResponse(prefix.episode,result.episode,"actual RESULT episode");
  checkResponse(prefix.episode,selected.episode.queried,"selected episode");
  same(prefix.episode.risk.map(pack),[["0","1"],["0","1"]],"zero physical-law risk");
  need(terminalRisks[0]===0&&terminalRisks[1]===0,"all 64 actual assessments zero");
  return {values,prefix,counts,serviceByKind,chosenSlots,terminalRisks,worldCosts,teacherValueDifferences,
    actual_H:{job_id:status.job_id,request_digest:start.job.request_digest,exit_code:status.exit_code,
      output_complete:status.output_complete,output_durable:status.output_durable},
    no_new_Reader_calls:true,no_new_H_calls:true};
}
return {auditActualBaseline};
