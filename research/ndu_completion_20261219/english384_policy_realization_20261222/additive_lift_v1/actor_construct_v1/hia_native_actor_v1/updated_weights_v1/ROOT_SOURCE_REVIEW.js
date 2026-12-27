"use strict";
function reviewUpdatedActorSource(H,source,parent,candidate) {
  let checks=0;
  function need(value,message){checks++;if(!value)throw Error(message);}
  const pin=s=>({bytes:H.utf8(s).length,sha256:H.sha256(H.utf8(s))});
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const members={},old=parent,files={};
  for(const m of source.members) {
    need(m.encoding==="utf-8","frozen source UTF8 member");
    need(!Object.hasOwn(members,m.name),"unique source member");
    need(same(pin(m.content),{bytes:m.bytes,sha256:m.sha256}),"source member pin");
    members[m.name]=m.content;
  }
  for(const f of candidate.files) {
    need(!Object.hasOwn(files,f.name),"unique original candidate output");
    need(same(pin(f.content),{bytes:f.bytes,sha256:f.sha256}),"candidate member pin");
    files[f.name]=f.content;
  }
  need(Object.keys(members).length===121&&Object.keys(files).length===46,"complete member counts");
  function apply(input,patch,reverse) {
    const lines=input.split("\n");need(lines.pop()==="","source final newline");
    const p=patch.split("\n"),out=[];let cursor=0,hunks=0,adds=0,removes=0;
    for(let i=0;i<p.length;i++){
      const match=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(p[i]);
      if(!match)continue;
      hunks++;
      const start=Number(match[reverse?3:1])-1;
      need(start>=cursor&&start<=lines.length,"hunk original position");
      out.push(...lines.slice(cursor,start));cursor=start;
      let read=0,wrote=0;
      for(i++;i<p.length&&!p[i].startsWith("@@ ");i++){
        const line=p[i];
        if(line===""&&i===p.length-1)break;
        const sign=line[0],value=line.slice(1);
        need(sign===" "||sign==="+"||sign==="-","unified hunk sign");
        const from=sign===" "||sign===(reverse?"+":"-");
        const to=sign===" "||sign===(reverse?"-":"+");
        if(from){need(lines[cursor]===value,"exact hunk consumed line");cursor++;read++;}
        if(to){out.push(value);wrote++;}
        if(sign==="+")adds++;if(sign==="-")removes++;
      }
      need(read===Number(match[reverse?4:2]??1),"hunk consumed count");
      need(wrote===Number(match[reverse?2:4]??1),"hunk produced count");i--;
    }
    out.push(...lines.slice(cursor));return{content:out.join("\n")+"\n",hunks,adds,removes};
  }
  const deltas=JSON.parse(members["PARENT_DELTA.json"]),changed=new Set(deltas.map(d=>d.path));
  need(changed.size===4,"exact four source deltas");
  let inherited=0,totalHunks=0,totalAdd=0,totalRemove=0;
  for(const [name,current] of Object.entries(members)){
    if(!name.startsWith("source_v1/"))continue;
    need(Object.hasOwn(old,name),"parent source present");
    const path=name.slice("source_v1/".length);
    if(!changed.has(path)){need(current===old[name],"inherited source bytes");inherited++;continue;}
    const delta=deltas.find(d=>d.path===path);
    need(same(pin(old[name]),delta.parent)&&same(pin(current),delta.successor),"source delta endpoint pins");
    const forward=apply(old[name],delta.patch,false),reverse=apply(current,delta.patch,true);
    need(forward.content===current&&reverse.content===old[name],"two-way exact delta");
    need(forward.hunks===delta.hunks&&forward.adds===delta.add&&forward.removes===delta.remove,"delta counts");
    totalHunks+=forward.hunks;totalAdd+=forward.adds;totalRemove+=forward.removes;
  }
  need(inherited===92&&totalHunks===22&&totalAdd===178&&totalRemove===88,"fixed source change totals");
  const names=Object.keys(members).filter(n=>n.startsWith("inputs_v1/"));
  need(names.length===11,"eleven fixed successor inputs");
  for(const name of names){
    const short=name.slice("inputs_v1/".length);
    if(short!=="PUBLIC_240.json")need(members[name]===files[short],"candidate original bytes "+short);
  }
  const before=JSON.parse(old["inputs_v1/PUBLIC_240.json"]),after=JSON.parse(members["inputs_v1/PUBLIC_240.json"]);
  const readout=JSON.parse(files["READOUT_240.json"]);
  need(before.rows.length===240&&after.rows.length===240&&readout.rows.length===240,"whole fixed240");
  need(readout.complete&&readout.matches===240&&readout.mismatches===0&&readout.same_selected_full_table,"accepted original Reader output");
  let changedScores=0;
  for(let i=0;i<240;i++){
    const a=before.rows[i],b=after.rows[i],r=readout.rows[i];
    for(const k of ["index","x_q24","legal","target","public_key_sha256"])need(same(a[k],b[k]),"invariant public field "+k);
    need(r.index===b.index&&r.public_key_sha256===b.public_key_sha256,"new readout row join");
    need(r.selected===r.target&&r.target===b.target&&same(r.legal,b.legal)&&r.matches,"same original choice");
    need(same(r.baseline_scores_q32,a.expected_scores_q32),"readout original baseline evidence");
    need(same(r.scores_q32,b.expected_scores_q32)&&same(r.projection_q24,b.expected_projection_q24),"updated comparison evidence");
    if(!same(a.expected_scores_q32,b.expected_scores_q32))changedScores++;
  }
  const policy=JSON.parse(members["transport_v1/POLICY.json"]),freeze=JSON.parse(members["transport_v1/EXECUTION_FREEZE.json"]);
  need(policy.source_count===96&&freeze.files.length===96,"source freeze count");
  for(const file of freeze.files)need(same(pin(members["source_v1/"+file.path]),{bytes:file.bytes,sha256:file.sha256}),"individual freeze source");
  need(same(pin(members["source_v1/actor/ACTOR_CORE.json"]),{bytes:184450,sha256:"e313d63637ce99dd3ebcc7b058e5dfe4de20dc0fed163fad50e22b21fc0a9212"}),"same whole Core");
  need(policy.parent.elf.bytes===30152&&policy.parent.elf.sha256==="5f8e536ab3fdf602b8f7c141afe44461e6702140ffe6cba2c5799cb73d545124","same retained original ELF");
  return {schema:"hepta.root.updated-HIA-source-review.v1",complete:true,checks,source_members:121,candidate_members:46,
    inherited_sources:inherited,changed_sources:4,source_delta:{hunks:totalHunks,add:totalAdd,remove:totalRemove},
    exact_original_candidate_inputs:10,public_rows_joined:240,rows_with_changed_scores:changedScores,
    same_Core:true,same_ELF_required:true,root_new_H_calls:0,root_training_calls:0,actual_new_native_acceptance:null};
}
return {reviewUpdatedActorSource};
