// Saved byte-level patch reconstruction only; no Rust execution.
function verifyQueueBundle(bundle,h,sha1){
 const map=new Map(bundle.files.map(f=>[f.filename,f])),checks=[];const ck=(id,pass)=>{checks.push({id,pass:!!pass});if(!pass)throw Error(id);};
 for(const f of bundle.files){const p=h.pin(f.content);ck("member:"+f.filename,p.bytes===f.bytes&&p.sha256===f.sha256);}
 const contract=JSON.parse(map.get("APPLY_CONTRACT.json").content),patch=map.get("APPLY.patch").content.split("\n");
 for(const f of contract.files){
 const old=map.get("before/"+f.path)?.content??"",target=map.get("final/"+f.path).content,op=h.pin(old),tp=h.pin(target);
 if(f.before.state==="MUST_BE_ABSENT")ck("declared-new:"+f.path,!map.has("before/"+f.path));else{ck("before-pin:"+f.path,op.bytes===f.before.bytes&&op.sha256===f.before.sha256);ck("before-git:"+f.path,sha1(h.utf8("blob "+op.bytes+"\0"+old))===f.before.git_blob);}
 ck("after-pin:"+f.path,tp.bytes===f.after.bytes&&tp.sha256===f.after.sha256);
 const start=patch.findIndex(x=>x==="diff --git a/"+f.path+" b/"+f.path);ck("patch-section:"+f.path,start>=0);let end=patch.findIndex((x,i)=>i>start&&x.startsWith("diff --git "));if(end<0)end=patch.length;
 const src=old?old.slice(0,-1).split("\n"):[],out=[];let cursor=0,hunks=0;
 if(old)ck("old-trailing-newline:"+f.path,old.endsWith("\n"));
 for(let i=start+1;i<end;i++){
  if(!patch[i].startsWith("@@"))continue;
  const match=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(patch[i]);ck("hunk-header:"+f.path+":"+hunks,!!match);
  const os=Number(match[1]),oc=Number(match[2]??1),ns=Number(match[3]),nc=Number(match[4]??1),oi=os===0?0:os-1;ck("ordered-hunk:"+f.path+":"+hunks,oi>=cursor);out.push(...src.slice(cursor,oi));cursor=oi;ck("new-position:"+f.path+":"+hunks,(ns===0?0:ns-1)===out.length);let used=0,written=0;
  while(i+1<end&&!patch[i+1].startsWith("@@")){
   const row=patch[i+1];if(row===""&&i+1===patch.length-1){i++;break;}if(![" ","+","-"].includes(row[0]))break;i++;
   if(row[0]!="+"){ck("hunk-old:"+f.path+":"+cursor,src[cursor]===row.slice(1));cursor++;used++;}
   if(row[0]!="-"){out.push(row.slice(1));written++;}
  }
  ck("hunk-counts:"+f.path+":"+hunks,used===oc&&written===nc);hunks++;
 }
 out.push(...src.slice(cursor));ck("complete-after:"+f.path,out.join("\n")+"\n"===target);
 }
 return {schema:"hepta.r371.queue.root-source-review.v1",status:"SAVED_PATCH_BYTES_VERIFIED_NORMAL_GATES_UNRUN",checks:checks.length,failed:0,files:contract.files.length,verification:checks,compiler:0,tests:0,normal_gates:"UNRUN",source_semantic_review:"Root read all production changes, all added test code, relevant actual caller, model and error definitions; unchanged full source bodies were retained and pin-checked, not all reread."};
}
