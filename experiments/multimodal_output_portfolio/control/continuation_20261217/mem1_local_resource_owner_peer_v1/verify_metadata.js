
function checkF55(O,catalog,pinText){
 let checks=0;const records=[];
 function need(v,label){checks++;if(!v)throw Error(label);}
 function eq(a,b,label){need(a===b,label);}
 const split=x=>x.match(/[^\n]*\n|[^\n]+$/g)||[];
 const D=JSON.parse(O["DELIVERY.json"].content),T=JSON.parse(O["TARGETS.json"].content);
 let payloadBytes=0;
 for(const d of D.payloads){const x=O[d.path];need(x&&x.normal_fullfetch,"full object "+d.path);const p=pinText(x.content);for(const k of ["bytes","sha256","git_blob"])eq(p[k],d[k],"payload "+d.path+" "+k);payloadBytes+=p.bytes;}
 eq(D.payload_count,14,"fourteen payloads");eq(payloadBytes,178864,"payload total");eq(D.target_count,3,"three targets");eq(D.actual_tests,0,"author no tests");
 const cats=new Map(catalog.entries.filter(x=>x.type==="blob").map(x=>[x.path,x]));
 eq(catalog.commit,T.source_commit,"fixed commit");eq(catalog.root_tree,T.source_tree,"fixed tree");
 const blocks=O["PATCH.diff"].content.split(/(?=^diff --git )/m).filter(Boolean);
 eq(blocks.length,3,"three patch files");
 function apply(block,input,reverse){
   const ls=split(block),src=split(input),out=[];let cursor=0,number=0,added=0,deleted=0;
   for(let i=0;i<ls.length;i++){
     const h=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(ls[i]);if(!h)continue;
     number++;const oldStart=Number(h[reverse?3:1]),oldCount=Number(h[reverse?4:2]??1),newStart=Number(h[reverse?1:3]),newCount=Number(h[reverse?2:4]??1);
     const target=oldCount===0?oldStart:oldStart-1;
     need(target>=cursor,"ordered hunk");out.push(...src.slice(cursor,target));cursor=target;
     eq(out.length,newCount===0?newStart:newStart-1,"new hunk location");
     let consumed=0,produced=0;
     for(i=i+1;i<ls.length&&!ls[i].startsWith("@@ ");i++){
       if(ls[i].startsWith("\\ No newline"))throw Error("unexpected missing newline");
       let sign=ls[i][0],line=ls[i].slice(1);
       need(sign===" "||sign==="+"||sign==="-","recognized hunk line");
       if(reverse)sign=sign==="+"?"-":sign==="-"?"+":sign;
       if(sign!=="+" ){eq(src[cursor],line,"exact old hunk line");cursor++;consumed++;}
       if(sign!=="-"){out.push(line);produced++;}
       if(sign==="+")added++;if(sign==="-")deleted++;
     }
     i--;eq(consumed,oldCount,"old hunk count");eq(produced,newCount,"new hunk count");
   }
   out.push(...src.slice(cursor));need(number>0,"has hunks");return{text:out.join(""),hunks:number,added,deleted};
 }
 for(const t of T.targets){
   const before=t.preimage?O["preimages/"+t.path].content:"",after=O["proposed/"+t.path].content;
   const c=cats.get(t.path);if(t.preimage){need(c,"fixed target exists");eq(c.sha,t.preimage.git_blob,"fixed preimage");eq(c.size,t.preimage.bytes,"fixed preimage size");}else eq(c,undefined,"new path absent");
   const block=blocks.find(x=>x.startsWith("diff --git a/"+t.path+" b/"+t.path+"\n"));need(block,"target patch block");
   const forward=apply(block,before,false),reverse=apply(block,after,true);
   eq(forward.text,after,"forward full exact");eq(reverse.text,before,"reverse full exact");
   eq(pinText(after).git_blob,t.postimage.git_blob,"postimage identity");need(!after.includes("from __future__"),"no future import added");need(!after.includes("ExceptionGroup")&&!after.includes(".add_note("),"Python3.10 compatible error API");
   records.push({path:t.path,hunks:forward.hunks,added:forward.added,deleted:forward.deleted,forward_and_reverse_exact:true});
 }
 function method(raw,name){
   const ls=split(raw),start=ls.findIndex(x=>x.startsWith("    def "+name+"("));need(start>=0,"method present "+name);
   let end=start+1;while(end<ls.length&&!/^    def |^def |^class /.test(ls[end]))end++;return ls.slice(start,end).join("");
 }
 function top(raw,name){
   const ls=split(raw),start=ls.findIndex(x=>x.startsWith("def "+name+"("));need(start>=0,"top present "+name);let end=start+1;while(end<ls.length&&!/^def |^class /.test(ls[end]))end++;return ls.slice(start,end).join("");
 }
 const bn=O["preimages/scripts/memory_cell_mem1/native.py"].content,an=O["proposed/scripts/memory_cell_mem1/native.py"].content;
 for(const n of ["read_replies","command","predict","update","checkpoint","restore","reset"])eq(method(bn,n),method(an,n),"native unchanged "+n);
 eq(top(bn,"argmax"),top(an,"argmax"),"argmax unchanged");
 const br=O["preimages/scripts/memory_cell_mem1/run.py"].content,ar=O["proposed/scripts/memory_cell_mem1/run.py"].content;
 for(const n of ["log","check_budget","retire","features","answer","evaluate","learn","sleep","change_owner","recover"])eq(method(br,n),method(ar,n),"Trial unchanged "+n);
 for(const n of ["dump","child_cpu_ns","main"])eq(top(br,n),top(ar,n),"top unchanged "+n);
 eq(method(br,"run").split("        finally:")[0],method(ar,"run").split("        finally:")[0],"run before finally unchanged");
 eq(br.slice(br.indexOf("ARMS = ("),br.indexOf("\n\ndef dump")),ar.slice(ar.indexOf("ARMS = ("),ar.indexOf("\n\ndef dump")),"arm/caps unchanged");
 const test=O["proposed/scripts/memory_cell_mem1/test_lifecycle.py"].content,names=[...test.matchAll(/^    def (test_\w+)\(/gm)].map(x=>x[1]);
 eq(names.length,13,"thirteen test definitions");eq(new Set(names).size,13,"unique tests");
 need(test.includes('patch.object(native.subprocess, "Popen"'),"Popen patched");need(test.includes('patch.object(native.threading, "Thread"'),"thread patched");
 need(test.includes('patch.object(run, "schedule", side_effect=body)')&&test.includes('patch.object(run, "schedule", side_effect=interruption)'),"run cases terminate at setup");
 const G=JSON.parse(O["GATE.json"].content);eq(G.root_only_actual_dispatch,true,"ROOT only");eq(G.ordered_commands[1].expected_declared_tests,13,"gate13");
 eq(JSON.stringify(G.ordered_commands[1].argv),JSON.stringify(["python3","-B","-m","unittest","discover","-s","scripts/memory_cell_mem1","-p","test_lifecycle.py","-v"]),"exact ordinary test argv");
 eq(G.root_test_envelope.wall_timeout_seconds,60,"gatewall");eq(G.root_test_envelope.memory_max_bytes,536870912,"gatememory");eq(G.root_test_envelope.cpu_quota_percent,100,"gatecpu");
 return{schema:"f55-independent-peer-metadata-v1",status:"NORMAL",checks,source_fixed:true,payload_count:14,payload_bytes:payloadBytes,patch:records,test_names:names,project_execution:0,tests:0,H:0,AST_import:0,science:0,refs:0,scope:"Independent ordinary text identity, patch roundtrip and unchanged-source relations; not runtime test evidence."};
}
