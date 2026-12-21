function f52Check(get) {
 const old=get("f52_blob_23573cbdd50d4357d709764de458d3e18060a1f4"),post=get("f52_blob_bb5d0b7b54ff3c3940ac4f99075ca3fd5926dd52"),tests=get("f52_blob_0c4c91396fe7b5c8fd5ef2f64772f1f39b1e73e0");
 const H=new Function(get("roundcontext_meta_hash_source")+"\nreturn {pinText};")();
 let checks=0;function need(ok,label){checks++;if(!ok)throw Error(label);}
 const D=JSON.parse(get("f52_delivery_text"));
 for(const p of D.payloads){const q=H.pinText(get("f52_blob_"+p.git_blob));need(q.bytes===p.bytes,"bytes "+p.filename);need(q.sha256===p.sha256,"SHA "+p.filename);need(q.git_blob===p.git_blob,"Git "+p.filename);}
 need(D.payloads.length===33,"33 author payloads");need(D.payloads.reduce((n,p)=>n+p.bytes,0)===355869,"author total");
 const E=JSON.parse(get("f52_blob_df04499240213913932ef8e94165442c8b1506e2"));
 let built=old;for(const e of E.edits){need(built.split(e.before).length-1===e.occurrences,"replacement occurrences "+e.label);built=built.split(e.before).join(e.after);}
 need(built===post,"complete replacements forward");
 for(const e of [...E.edits].reverse()){need(built.split(e.after).length-1===e.occurrences,"reverse occurrences "+e.label);built=built.split(e.after).join(e.before);}
 need(built===old,"complete replacements reverse");
 const P=get("f52_patch_text").split("\n");if(P.at(-1)==="")P.pop();
 const files=[];let at=0,adds=0,dels=0;
 while(at<P.length){
  const m=/^diff --git a\/(.+) b\/(.+)$/.exec(P[at++]);need(!!m&&m[1]===m[2],"patch file header");
  const f={path:m[1],isNew:false,hunks:[]};
  if(P[at]==="new file mode 100644"){need(files.length===1&&f.path==="qualification/hnmf-reference/src/generation_delta_tests.rs","exact single new regular file");f.isNew=true;at++;}
  need(P[at++]===(f.isNew?"--- /dev/null":"--- a/"+f.path),"exact old path header");need(P[at++]==="+++ b/"+f.path,"exact new path header");
  while(at<P.length&&!P[at].startsWith("diff --git ")){
   const h=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(P[at++]);need(!!h,"hunk header");const z={oldStart:+h[1],oldCount:h[2]===undefined?1:+h[2],newStart:+h[3],newCount:h[4]===undefined?1:+h[4],old:[],next:[]};
   while(at<P.length&&!P[at].startsWith("@@ ")&&!P[at].startsWith("diff --git ")){
    const l=P[at++];need(" +-".includes(l[0])&&l.length>0,"hunk data prefix");
    if(l[0]!="+")z.old.push(l.slice(1));if(l[0]!="-")z.next.push(l.slice(1));if(l[0]==="+")adds++;if(l[0]==="-")dels++;
   }need(z.old.length===z.oldCount&&z.next.length===z.newCount,"hunk counts");f.hunks.push(z);
  }files.push(f);
 }
 need(files.length===2&&files[0].path==="qualification/hnmf-reference/src/lib.rs"&&files[1].path==="qualification/hnmf-reference/src/generation_delta_tests.rs","two exact targets");
 for(const [f,before,after] of [[files[0],old,post],[files[1],"",tests]]){
  for(const reverse of [false,true]){
   const input=(reverse?after:before),lines=input===""?[]:input.slice(0,-1).split("\n");need(input===""||input.endsWith("\n"),"input LF");let out=[],cursor=0;
   for(const h of f.hunks){const start=reverse?h.newStart:h.oldStart,count=reverse?h.newCount:h.oldCount,from=reverse?h.next:h.old,to=reverse?h.old:h.next,offset=count===0?start:start-1;need(offset>=cursor,"hunks ordered");out.push(...lines.slice(cursor,offset));need(JSON.stringify(lines.slice(offset,offset+count))===JSON.stringify(from),"full hunk context");out.push(...to);cursor=offset+count;}
   out.push(...lines.slice(cursor));const result=out.length?out.join("\n")+"\n":"";need(result===(reverse?before:after),"complete patch "+f.path+" reverse="+reverse);
  }
 }
 need(files.reduce((n,f)=>n+f.hunks.length,0)===10&&adds===393&&dels===7,"diff stats");
 const marker="#[cfg(test)]\nmod tests {";
 need(old.slice(old.indexOf(marker))===post.slice(post.indexOf(marker)),"old inline module exact");
 const names=t=>[...t.matchAll(/#\[test\]\s+fn ([A-Za-z0-9_]+)/g)].map(m=>m[1]);
 need(names(old).length===14&&JSON.stringify(names(old))===JSON.stringify(names(post)),"14 old tests");
 need(names(tests).length===5&&new Set(names(tests)).size===5,"five new tests");
 need(!tests.includes("#[ignore")&&!tests.includes("#[cfg("),"no new per-test skip");
 need(post.includes('#[cfg(test)]\n#[path = "generation_delta_tests.rs"]\nmod generation_delta_tests;'),"sibling wiring");
 const pubs=t=>t.split("\n").filter(l=>/^\s*pub(?:\s|\()/.test(l));
 need(JSON.stringify(pubs(old))===JSON.stringify(pubs(post)),"public declaration lines unchanged");
 need((post.match(/checked_next_generation\(/g)||[]).length===6,"five calls one definition");
 need(!/self\.(?:predecessor_generation|generation)\s*\+\s*1/.test(post),"no old successor expressions");
 need(post.includes('if eligibility != i64::from(synapse.eligibility_ppm) || delta != 0 {'),"raw-delta row predicate");
 for(const fn of ["apply_plasticity","apply_forget"]){const idx=post.indexOf("pub fn "+fn+"(");need(post.indexOf("checked_next_generation(self.generation)?",idx)<post.indexOf("let mut next = self.clone();",idx),fn+" successor before clone");}
 need(get("f52_fixed_text_qualification/hnmf-reference/src/lib.rs")===old,"fixed commit preimage");
 return {schema:"f52-independent-static-text-check.v2",normal:true,checks,payload_count:33,payload_bytes:355869,patch:{files:2,hunks:10,added:393,removed:7,forward_full_equal:true,reverse_full_equal:true},old_tests:names(old),new_tests:names(tests),new_public_declaration_lines:0,original_inline_tests_byte_equal:true,source_blobs:{before:H.pinText(old),after:H.pinText(post),tests:H.pinText(tests)},prior_checker_failure_preserved:true,correction:"Only recognize the legitimate exact new file mode 100644 header for the one added test file, before the exact --- /dev/null and +++ path headers; candidate source/patch unchanged.",actual_execution:{H:0,Rust:0,tests:0,imports_AST:0,worktree:0,refs:0},note:"Only saved text and bytes compared. No author checker, Rust source, tests, registry or project execution."};
}
