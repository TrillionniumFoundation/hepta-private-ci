function verifyHeadFormatterApplicability(input,I){
"use strict";let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("PR8785 formatter binding: "+m);},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const bind=(s,sha)=>{need(typeof s==="string"&&I.pinText(s).git_blob===sha,"whole "+sha);};
bind(input.headContext,"6c9637b4cf4f94f4ea1a16be6a3a55099967bcb5");
bind(input.request,"6c9ff27efdcf59c27ee04d22c77b90de77d05159");
bind(input.input,"b2bf010059b5d5c6fbd09969e6174bf37c4fb5ad");
bind(input.oldContext,"7ffb2c46cfc52e4172df1d69f13b3f60c51e2c90");
const h=JSON.parse(input.headContext),q=JSON.parse(input.request),cfg=JSON.parse(input.input),old=JSON.parse(input.oldContext),c=JSON.parse(h.raw_commit);
need(h.head==="1df111c767a2a8138b281398391feac36ae8e1c6"&&h.tree==="67706a3177554564bc6eb9841065ecfccc3b5793"&&h.parent==="f3f73e2a24371ddea2d72e50733649bb4c50d298","fixed actual candidate head");
need(c.sha===h.head&&c.tree.sha===h.tree&&c.parents.length===1&&c.parents[0].sha===h.parent,"whole commit relationship");
need(q.stdin===input.input&&q.args[4]===I.pinText(input.input).sha256&&I.pinText(q.args[3]).git_blob===cfg.carrier_source.git_blob,"original exact carrier/stdin");
need(cfg.context_evidence.git_blob===I.pinText(input.oldContext).git_blob&&h.literal_old_context_commit===old.publication_parent&&old.publication_parent==="8f5dcbfa2272c4c9fbd2392846836d71d2c856ad","historical literal context preserved");
need(eq(h.request_pin,I.pinText(input.request))&&eq(h.input_pin,I.pinText(input.input))&&eq(h.original_context_pin,I.pinText(input.oldContext)),"complete original pins");
const dirs=["","codex-rs","codex-rs/core","codex-rs/core/src","codex-rs/core/src/tools","codex-rs/core/src/tools/handlers","codex-rs/core/src/tools/handlers/unified_exec","scripts"];
need(eq(Object.keys(h.raw_trees),dirs),"exact whole ancestor order");
const trees={},treePins=[];
function cat(ps){let n=0;for(const x of ps)n+=x.length;const out=new Uint8Array(n);let k=0;for(const x of ps){out.set(x,k);k+=x.length;}return out;}
for(const dir of dirs){
 const t=JSON.parse(h.raw_trees[dir]);need(t.truncated===false&&Array.isArray(t.tree),"complete shallow tree");
 const seen=new Set(),parts=[],rows=t.tree.slice().sort((a,b)=>{const x=I.utf8(a.path+(a.type==="tree"?"/":"")),y=I.utf8(b.path+(b.type==="tree"?"/":""));for(let k=0;k<Math.min(x.length,y.length);k++)if(x[k]!==y[k])return x[k]-y[k];return x.length-y.length;});
 for(const r of rows){
  need(typeof r.path==="string"&&r.path.length>0&&!r.path.includes("/")&&!r.path.includes("\0")&&!seen.has(r.path),"unique direct name");seen.add(r.path);
  need(/^[0-9a-f]{40}$/.test(r.sha)&&((r.type==="tree"&&r.mode==="040000")||(r.type==="blob"&&["100644","100755","120000"].includes(r.mode))||(r.type==="commit"&&r.mode==="160000")),"actual member");
  parts.push(I.utf8((r.type==="tree"?"40000":r.mode)+" "+r.path+"\0"),new Uint8Array(r.sha.match(/../g).map(x=>parseInt(x,16))));
 }
 const body=cat(parts);need(I.sha1(cat([I.utf8("tree "+body.length+"\0"),body]))===t.sha,"complete Git tree identity");
 if(dir==="")need(t.sha===h.tree,"head root");else{const k=dir.lastIndexOf("/"),par=k<0?"":dir.slice(0,k),name=dir.slice(k+1);need(trees[par].tree.some(x=>x.type==="tree"&&x.path===name&&x.sha===t.sha),"ancestor recursion");}
 trees[dir]=t;treePins.push({path:dir,tree:t.sha});
}
const all=[...cfg.files,...cfg.support];need(cfg.files.length===3&&cfg.support.length===8&&h.whole_file_pins.length===11,"3 candidate plus8 support");
let bytes=0;
for(let j=0;j<all.length;j++){
 const f=all[j],k=f.path.lastIndexOf("/"),dir=k<0?"":f.path.slice(0,k),leaf=f.path.slice(k+1),r=trees[dir].tree.find(x=>x.path===leaf),p=I.pinText(f.content),actual=h.whole_file_pins[j];
 need(p.git_blob===f.git_blob&&p.bytes===f.bytes&&p.sha256===f.sha256,"original whole input body");
 need(r&&r.type==="blob"&&r.mode==="100644"&&r.sha===p.git_blob&&r.size===p.bytes,"exact current head body");
 need(actual.path===f.path&&eq(actual.pin,p)&&actual.expected===p.git_blob&&actual.full_bytes_equal===true,"observed full-fetch identity");bytes+=p.bytes;
}
const names=["AGENTS.md","Cargo.toml","rustfmt.toml",".rustfmt.toml","rust-toolchain.toml","rust-toolchain"],configuration=[];
for(const dir of dirs)for(const name of names){const r=trees[dir].tree.find(x=>x.path===name);if(r)configuration.push([dir?dir+"/"+name:name,r.sha]);}
configuration.sort();need(eq(configuration,h.ancestor_configuration)&&eq(configuration,old.ancestor_configuration.slice().sort()),"no closer instruction/edition/rustfmt override");
need(q.host==="rog"&&q.cpu_quota_percent===100&&q.memory_max_bytes===536870912&&q.nice===15&&q.timeout_seconds===100&&I.pinText(input.input).bytes<=1048576,"original bounded request");
return {schema:"hepta.pr8785.frozen-formatter-applicability.result.v1",checks,head:h.head,tree:h.tree,request:I.pinText(input.request),original_input:I.pinText(input.input),supplemental_head_context:I.pinText(input.headContext),literal_request_context_commit:old.publication_parent,exact_candidate_files:cfg.files.map(({content,role,...r})=>r),whole_support_count:8,whole_candidate_and_support_bytes:bytes,treePins,configuration,frozen_request_applicable_to_exact_head_bytes:true,literal_context_rewritten:false,new_formatter_run:false,new_tests:false,postformat_retest:false,scope:"Ready for ROOT's single original formatter request; actual postimages and complete differences require separate receipt. Prior exact CI candidate source was tested; no inference that formatting preserved bytes."};
}
return verifyHeadFormatterApplicability;