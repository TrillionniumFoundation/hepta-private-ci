"use strict";
/* Pure text identities and patch reconstruction, not Node/project execution. */
function checkPeer(blobs, delivery, reads, pinText) {
 let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error("F53 peer metadata "+checks+": "+m);};
 const split=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
 for(const [key,b]of Object.entries(blobs)){const p=pinText(b.content);need(p.git_blob===b.git_blob&&p.bytes===b.bytes&&p.sha256===b.sha256,"complete bytes "+key);}
 const fullKeys=["post_service","post_tests","service_main","runtime","host","contract","boundary","journal","package","PATCH","author_REVIEW"];
 let visible=0;
 for(const key of fullKeys){const b=blobs[key],ls=split(b.content),rr=reads.filter(x=>x.key===key).sort((a,b)=>a.start_line-b.start_line);let at=1;
  for(const r of rr){need(r.display_complete&&!r.pending&&r.credit===1&&r.start_line===at,"visible contiguous "+key);
   const p=pinText(ls.slice(r.start_line-1,r.end_line).join(""));need(p.bytes===r.range_bytes&&p.sha256===r.range_sha256,"visible bytes");at=r.end_line+1;visible+=r.end_line-r.start_line+1;}
  need(at===ls.length+1,"full EOF "+key);}
 const pairs={"apps/hepta-browser/src/agentd-service.js":["pre_service","post_service"],"apps/hepta-browser/test/agentd-service.test.js":["pre_tests","post_tests"]};
 for(const t of delivery.targets){const pair=pairs[t.path];need(!!pair,"fixed target");for(const [j,kind]of ["preimage","postimage"].entries()){const b=blobs[pair[j]],p=t[kind];need(b.git_blob===p.git_blob&&b.sha256===p.sha256&&b.bytes===p.bytes,"author exact target");}}
 const parsed=[];let current=null,hunk=null;
 for(const line of split(blobs.PATCH.content).map(x=>x.replace(/\n$/,""))){
  const d=/^diff --git a\/(.+) b\/(.+)$/.exec(line);if(d){need(d[1]===d[2]&&pairs[d[1]],"patch target");current={path:d[1],hunks:[]};parsed.push(current);hunk=null;continue;}
  if(line.startsWith("--- ")||line.startsWith("+++ "))continue;
  const h=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(line);
  if(h){need(!!current,"hunk target");hunk={oldStart:+h[1],oldCount:h[2]===undefined?1:+h[2],newStart:+h[3],newCount:h[4]===undefined?1:+h[4],lines:[]};current.hunks.push(hunk);continue;}
  need(hunk&&[" ","+","-"].includes(line[0]),"patch line");hunk.lines.push({kind:line[0],body:line.slice(1)+"\n"});
 }
 need(parsed.length===2&&new Set(parsed.map(x=>x.path)).size===2,"two target patch");
 const details=[];
 for(const d of parsed){const pair=pairs[d.path];let plus=0,minus=0;for(const h of d.hunks){let a=0,b=0;for(const l of h.lines){if(l.kind!=="+")a++;if(l.kind!=="-")b++;if(l.kind==="+")plus++;if(l.kind==="-")minus++;}
  need(a===h.oldCount&&b===h.newCount,"hunk declared counts");}
  function apply(reverse){const src=split(blobs[pair[reverse?1:0]].content),out=[];let cursor=0;
   for(const h of d.hunks){const start=(reverse?h.newStart:h.oldStart)-1;need(start>=cursor&&start<=src.length,"hunk position");out.push(...src.slice(cursor,start));cursor=start;
    for(const l of h.lines){const remove=reverse?"+":"-",insert=reverse?"-":"+";
      if(l.kind===" "||l.kind===remove){need(src[cursor]===l.body,"exact patch context");cursor++;}
      if(l.kind===" "||l.kind===insert)out.push(l.body);
    }}
   out.push(...src.slice(cursor));return out.join("");
  }
  need(apply(false)===blobs[pair[1]].content,"full forward postimage");need(apply(true)===blobs[pair[0]].content,"full inverse preimage");
  details.push({path:d.path,hunks:d.hunks.length,added:plus,deleted:minus});
 }
 need(details[0].hunks===1&&details[0].added===4&&details[0].deleted===1,"one narrow production hunk");
 need(details[1].hunks===2&&details[1].added===303&&details[1].deleted===0,"old tests unchanged");
 const before='    requireRecord(host, "browser host");\n';
 const after='    // The local host port may be a class instance, unlike wire records.\n    if (host === null || typeof host !== "object" || Array.isArray(host)) {\n      throw new TypeError("browser host must be an object");\n    }\n';
 need(blobs.pre_service.content.split(before).length===2,"unique old host check");
 need(blobs.pre_service.content.replace(before,after)===blobs.post_service.content,"only constructor admission changed");
 need((blobs.pre_tests.content.match(/^test\(/gm)||[]).length===3&&(blobs.post_tests.content.match(/^test\(/gm)||[]).length===5,"three original plus two tests");
 need(JSON.parse(blobs.package.content).scripts.test==="node --test","original package test gate");
 return {schema:"f53-independent-peer-metadata-result-v1",status:"NORMAL",checks,complete_full_displays:reads.length,visible_lines:visible,targets:details,new_source_coverage:0,project_executions:0,Node_import_or_AST:0,H_calls:0,ref_writes:0};
}
