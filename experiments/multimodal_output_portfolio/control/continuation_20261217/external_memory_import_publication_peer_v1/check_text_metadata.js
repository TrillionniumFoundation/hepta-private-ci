// String-only review metadata. Does not parse/evaluate/execute Rust or access a filesystem.
function check_text(I,H) {
 let checks=0; const need=(c,m)=>{checks++;if(!c)throw Error(m);};
 const lines=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
 const B=Object.fromEntries(I.blobs.map(x=>[x.git_blob,x]));
 for(const b of I.blobs){const p=H(b.content);need(p.git_blob===b.git_blob&&p.bytes===b.bytes&&p.sha256===b.sha256,"blob "+b.name);}
 for(const p of I.delivery.payloads){const b=B[p.git_blob];need(b&&b.bytes===p.bytes&&b.sha256===p.sha256,"payload "+p.name);}
 need(I.delivery.payloads.length===13&&I.delivery.payloads.reduce((n,x)=>n+x.bytes,0)===153174,"manifest");
 const pre={},post={};for(const t of I.targets.targets){post[t.path]=B[t.git_blob].content;const c=I.catalog.find(e=>e.path===t.path);if(t.preimage){need(c&&c.sha===t.preimage.git_blob&&c.size===t.preimage.bytes,"preimage");pre[t.path]=B[t.preimage.git_blob].content;}else need(!c,"new absent");}
 function apply(tree,patch,rev){
  const out={...tree},ls=lines(patch);let i=0,hunks=0,added=0,deleted=0;
  while(i<ls.length){
   need(ls[i++].startsWith("diff --git "),"diff header");while(ls[i]&&!ls[i].startsWith("--- "))i++;
   need(Boolean(ls[i]),"old header");const old=ls[i++].slice(4).trimEnd();need(ls[i].startsWith("+++ "),"new header");const neo=ls[i++].slice(4).trimEnd();
   const path=(neo==="/dev/null"?old:neo).slice(2),from=rev?neo:old,to=rev?old:neo;
   const before=from==="/dev/null"?"":out[path];need(typeof before==="string","source "+path);if(from==="/dev/null")need(!(path in out),"create-only");
   const src=lines(before),made=[];let cur=0;
   while(i<ls.length&&ls[i].startsWith("@@ ")){
    const m=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(ls[i++]);need(m,"hunk");hunks++;
    const a=+m[1],ac=+(m[2]??1),b=+m[3],bc=+(m[4]??1),pos=rev?b:a,at=pos?pos-1:0;need(at>=cur&&at<=src.length,"position");made.push(...src.slice(cur,at));cur=at;let used=0,wrote=0;
    while(i<ls.length&&!ls[i].startsWith("@@ ")&&!ls[i].startsWith("diff --git ")){
     const l=ls[i++],k=l[0],v=l.slice(1);need(" +-".includes(k),"line");if(k==="+")added++;if(k==="-")deleted++;
     if(k===" "||k===(rev?"+":"-")){need(src[cur]===v,"exact source "+path+":"+cur);cur++;used++;}
     if(k===" "||k===(rev?"-":"+")){made.push(v);wrote++;}
    }
    need(used===(rev?bc:ac)&&wrote===(rev?ac:bc),"counts");
   }
   made.push(...src.slice(cur));const text=made.join("");if(to==="/dev/null"){need(text==="","remove");delete out[path];}else out[path]=text;
  }return{tree:out,hunks,added,deleted};
 }
 const equal=(a,b,label)=>{need(JSON.stringify(Object.keys(a).sort())===JSON.stringify(Object.keys(b).sort()),label+" paths");for(const p of Object.keys(a))need(a[p]===b[p],label+" bytes "+p);};
 const full=B["72aceadcb05e352926f61fe3644c6aa6afde264f"].content,prod=B["f98427b490d80f2abbd1567d2ce6ccaff817a7ee"].content,test=B["3bea458f0e3bf2fc87e02e357bf6023819715f96"].content;
 const f=apply(pre,full,false),p=apply(pre,prod,false),t=apply(p.tree,test,false);
 equal(f.tree,post,"full");equal(apply(post,full,true).tree,pre,"reverse");equal(t.tree,post,"staged");equal(apply(apply(post,test,true).tree,prod,true).tree,pre,"staged reverse");
 need(f.hunks===10&&f.added===817&&f.deleted===46,"full stats");need(p.hunks===8&&p.added===354&&p.deleted===46,"production stats");need(t.hunks===2&&t.added===463&&t.deleted===0,"test stats");
 const path="codex-rs/external-agent-migration/src/memory_import.rs",old=pre[path],neo=post[path];
 function section(s,a,b){const x=s.indexOf(a),y=s.indexOf(b,x+1);need(x>=0&&y>x,"section");return s.slice(x,y);}
 const unchanged=[["const EXTENSION_NAME:","#[derive(Debug"],["pub(super) async fn import(","pub(crate) fn projects_needing_import("],["pub(crate) fn projects_needing_import(","fn copy_resources("],["fn group_memory_files(","fn replace_project_resources("],["fn collect_relative_paths(","#[cfg(test)]"]];
 for(const [a,b]of unchanged)need(section(old,a,b)===section(neo,a,b),"unchanged "+a);
 need((B["9bf57f3ae1161ffeae9718afbd0009ccb5bd2f09"].content.match(/#\[test\]/g)||[]).length===8,"old tests");
 need((B["1e5329fb4708ab4adb6569bf09f4a4a3c2992e4f"].content.match(/#\[test\]/g)||[]).length===11,"new tests");
 need(I.reads.every(r=>r.display_complete&&!r.complete_display_pending&&r.additional_coverage_credit===0),"peer range credit");
 return {schema:"f57-independent-text-metadata-v1",status:"NORMAL",checks,author_payloads:13,author_payload_bytes:153174,targets:4,full_hunks:f.hunks,added:f.added,deleted:f.deleted,forward_reverse_exact:true,staged_final_four_files_equal:true,patch_strings_not_concatenation_equal:prod+test!==full,unchanged_regions:unchanged.length,old_test_declarations:8,new_test_declarations:11,peer_ranges:I.reads.length,additional_coverage:0,project_execution:0,rust_tests:0,H_calls:0,ref_writes:0};
}
