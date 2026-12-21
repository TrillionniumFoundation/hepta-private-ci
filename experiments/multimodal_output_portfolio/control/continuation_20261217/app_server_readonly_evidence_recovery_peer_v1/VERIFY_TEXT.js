"use strict";
function verifyF47Text(s, tree, pinText) {
  let checks=0;const need=(x,label)=>{checks++;if(!x)throw Error("F47 text "+checks+": "+label);};
  const lines=x=>x.match(/[^\n]*\n|[^\n]+$/g)||[];
  for(const [role,x]of Object.entries(s)){const p=pinText(x.content);need(p.git_blob===x.git_blob&&p.bytes===x.bytes&&p.sha256===x.sha256,"full raw identity "+role);}
  const original="codex-rs/app-server/src/hepta_evidence_processor.rs";
  const added="codex-rs/app-server/src/hepta_evidence_processor_recovery_tests.rs";
  const fixed=tree.filter(x=>x.type==="blob");
  const old=fixed.find(x=>x.path===original);
  need(old&&old.sha===s.preimage.git_blob&&old.size===s.preimage.bytes,"exact fixed preimage");
  need(!fixed.some(x=>x.path===added),"new fixed-tree test path");
  const p=lines(s.patch.content),files=[];let i=0;
  while(i<p.length){
    const head=p[i].match(/^diff --git a\/(.+) b\/(.+)\n?$/);need(!!head,"file header");need(head[1]===head[2],"same target path");
    const file={path:head[1],hunks:[]};i++;
    while(i<p.length&&!p[i].startsWith("@@")&&!p[i].startsWith("diff --git "))i++;
    while(i<p.length&&p[i].startsWith("@@")){
      const m=p[i++].match(/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/);need(!!m,"hunk header");
      const h={a:Number(m[1]),ac:m[2]===undefined?1:Number(m[2]),b:Number(m[3]),bc:m[4]===undefined?1:Number(m[4]),rows:[]};
      while(i<p.length&&!p[i].startsWith("@@")&&!p[i].startsWith("diff --git ")){
        need([" ","+","-"].includes(p[i][0]),"ordinary newline-preserving diff row");
        h.rows.push([p[i][0],p[i].slice(1)]);i++;
      }
      need(h.rows.filter(x=>x[0]!=="+").length===h.ac&&h.rows.filter(x=>x[0]!=="-").length===h.bc,"hunk exact lengths");file.hunks.push(h);
    }
    files.push(file);
  }
  need(files.length===2&&files[0].path===original&&files[1].path===added,"exact two-target scope");
  function apply(file,text,reverse){
    const src=lines(text),out=[];let at=0;
    for(const h of file.hunks){
      const start=reverse?h.b:h.a,count=reverse?h.bc:h.ac,target=reverse?h.a:h.b,targetCount=reverse?h.ac:h.bc;
      const pos=count===0?start:Math.max(0,start-1);
      need(pos>=at&&pos<=src.length,"ordered hunk old range");out.push(...src.slice(at,pos));at=pos;
      need(out.length===(targetCount===0?target:Math.max(0,target-1)),"ordered hunk new range");
      for(const [raw,line]of h.rows){const op=reverse?(raw==="+"?"-":raw==="-"?"+":" "):raw;
        if(op!="+"){need(src[at]===line,"full exact context/deletion");at++;}
        if(op!=="-")out.push(line);
      }
    }
    out.push(...src.slice(at));return out.join("");
  }
  need(apply(files[0],s.preimage.content,false)===s.postimage.content,"production full forward postimage");
  need(apply(files[1],"",false)===s.test.content,"new test full forward postimage");
  need(apply(files[0],s.postimage.content,true)===s.preimage.content,"production exact reverse preimage");
  need(apply(files[1],s.test.content,true)==="","new test exact reverse removal");
  let exact=s.preimage.content;
  const edits=[
    ["evidence: tokio::sync::OnceCell<Result<Arc<HeptaEvidenceStore>, Arc<str>>>","evidence: tokio::sync::OnceCell<Arc<HeptaEvidenceStore>>"],
    [".get_or_init(|| async {",".get_or_try_init(|| async {"],
    ["evidence.clone().map_err(|detail| {","evidence.map(Arc::clone).map_err(|detail| {"],
    ["#[cfg(test)]\nmod tests {","#[cfg(test)]\n#[path = \"hepta_evidence_processor_recovery_tests.rs\"]\nmod recovery_tests;\n\n#[cfg(test)]\nmod tests {"]
  ];
  for(const [a,b]of edits){need(exact.split(a).length===2,"one exact intended edit");exact=exact.replace(a,b);}
  need(exact===s.postimage.content,"only three logic edits plus module declaration");
  const marker="#[cfg(test)]\nmod tests {";
  const originalTests=s.preimage.content.slice(s.preimage.content.indexOf(marker));
  const newTests=s.postimage.content.slice(s.postimage.content.indexOf(marker));
  need(originalTests===newTests,"all original inline tests byte-equal");
  const oldCount=(originalTests.match(/#\[(?:tokio::)?test\]/g)||[]).length;
  need(oldCount===10&&lines(s.test.content).length===96&&lines(s.postimage.content).length===436,"fixed old/new test and source counts");
  const additions=files.flatMap(x=>x.hunks.flatMap(h=>h.rows)).filter(x=>x[0]==="+").length;
  const deletions=files.flatMap(x=>x.hunks.flatMap(h=>h.rows)).filter(x=>x[0]==="-").length;
  need(additions===103&&deletions===3,"103 additions and3 deletions");
  return {schema:"f47-independent-text-result-v1",normal:true,checks,targets:2,production_logic_edits:3,test_module_insertions:1,new_test_lines:96,unchanged_old_inline_tests:10,additions,deletions,forward_reverse_exact:true,project_execution:false,test_execution:false,H_calls:0,ref_mutations:0,whole_repo_coverage_credit:0};
}
