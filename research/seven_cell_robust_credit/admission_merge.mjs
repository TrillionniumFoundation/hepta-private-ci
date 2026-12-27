// Inputs are one-byte strings. Keep LF and all non-ASCII source bytes intact.
export function assemble(meta,original,branch,p,hash){
  const check=(ok,msg)=>{if(!ok)throw Error(msg)}
  const root="codex-rs/hepta-agentd/src/",state=root+"state.rs"
  function pin(got,expected){
    check(Object.keys(got).length===Object.keys(expected).length,"count")
    for(const [k,d] of Object.entries(expected)){
      check(Object.hasOwn(got,k)&&d===(got[k]===null?null:hash(got[k])),"identity "+k)
    }
  }
  pin(p,meta.pins)
  pin(original,meta.pristine)
  pin(branch,meta.research)
  function apply(diff,input){
    const output={}
    for(const section of diff.split(/^diff --git /m).slice(1)){
      const [header,...parts]=section.split(/^@@ /m)
      const file=header.split(" ")[0].slice(2)
      check(header.startsWith("a/"+file+" b/"+file+"\n")&&Object.hasOwn(input,file)&&!Object.hasOwn(output,file),"file")
      const fresh=input[file]===null
      check(fresh===header.includes("new file mode 100644"),"type")
      const before=(input[file]||"").split("\n")
      check(before.pop()==="","lf")
      let cursor=0
      const result=[]
      for(const chunk of parts){
        const [title,...body]=chunk.split("\n")
        check(body.pop()==="","newline")
        const m=/^-(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(title)
        check(m&&body.every(v=>v&&" +-".includes(v[0])),"diff")
        const head=+m[1]-(m[2]==="0"?0:1)
        check(head>=cursor&&head<=before.length,"range")
        result.push(...before.slice(cursor,head))
        cursor=head
        const start=result.length
        check(start===+m[3]-(m[4]==="0"?0:1),"dest")
        for(const row of body){
          if(row[0]!=="+")check(row.slice(1)===before[cursor++],"context")
          if(row[0]!=="-")result.push(row.slice(1))
        }
        check(cursor-head===Number(m[2]??1)&&result.length-start===Number(m[4]??1),"length")
      }
      output[file]=result.concat(before.slice(cursor)).join("\n")+"\n"
    }
    return output
  }
  const parent=apply(p.pre,original),prepared={...original,...parent}
  const core=apply(p.core,prepared),lock=apply(p.lock,{...prepared,...core})
  const combined=apply(p.v4,prepared),plastic=apply(p.plastic,prepared)
  pin(parent,meta.archives.pre)
  pin(combined,meta.archives.v4)
  pin(plastic,meta.archives.plastic)
  pin({...core,...lock},meta.archives.v4)
  const intersect=Object.keys(combined).filter(f=>Object.hasOwn(plastic,f))
  check(intersect.length===1&&intersect[0]===state,"overlap")
  // Recompute the two affected line maps from unique, exact context.
  // On the research tree the leading context of the first admission change
  // is different. Explicitly substitute the pinned one-lock context only.
  function mapDiff(diff,input,local=false){
    const sections=diff.split(/^diff --git /m).slice(1)
    const offsets=[]
    const result=sections.map(section=>{
      const [head,...chunks]=section.split(/^@@ /m)
      const file=head.split(" ")[0].slice(2)
      if(file!==state)return "diff --git "+section
      let delta=0,last=0
      const hunks=chunks.map((chunk,j)=>{
        const [title,...rows]=chunk.split("\n")
        check(rows.pop()==="","hunk lf")
        if(local&&j===0){
          check(rows[0]==="             && !runtime.fenced)"&&rows[1]==="     }","leading context")
          rows[0]="             .then_some(runtime.current_generation))"
        }
        const before=rows.filter(x=>!x.startsWith("+")).map(x=>x.slice(1))
        const after=rows.filter(x=>!x.startsWith("-")).map(x=>x.slice(1))
        const ref="\n"+input[state],needle="\n"+before.join("\n")+"\n"
        const at=ref.indexOf(needle)
        check(at>=0&&at===ref.lastIndexOf(needle),"unique context "+title)
        const pos=ref.slice(0,at).split("\n").length
        check(pos>=last,"hunk order")
        const header="@@ -"+pos+","+before.length+" +"+(pos+delta)+","+after.length+" @@\n"
        offsets.push([pos,pos+delta,before.length,after.length])
        last=pos+before.length
        delta+=after.length-before.length
        return header+rows.join("\n")+"\n"
      })
      // Never leave old or speculative Git object IDs in a rebased hunk.
      return "diff --git "+head.replace(/^index .*\n/m,"")+hunks.join("")
    }).join("")
    return {patch:result,files:apply(result,input),offsets}
  }
  const left=mapDiff(p.plastic,{...prepared,...combined})
  const right=mapDiff(p.v4,{...prepared,...plastic})
  const local=mapDiff(p.plastic,branch,true)
  const a={...prepared,...combined,...left.files}
  const b={...prepared,...plastic,...right.files}
  for(const f of Object.keys(original))check(Object.hasOwn(a,f)&&a[f]===b[f],"two orders "+f)
  for(const f of Object.keys(plastic))if(f!==state)
    check(a[f]===local.files[f]&&local.files[f]===plastic[f],"test bytes")
  for(const [base,merged] of [[branch,local.files],[{...prepared,...combined},a]]){
    const begin="    pub(crate) fn automation_admission_ready("
    const method=s=>s.slice(s.indexOf(begin),s.indexOf("    /// Plasticity"))
    check(base[state].includes(begin)&&method(base[state])===method(merged[state]),"helper changed")
    check(merged[state].includes("fn plasticity_admission_ready(&self) -> Result<bool, AgentdError> {\n        self.automation_admission_ready()\n    }"),"call")
  }
  const rt=branch[root+"plasticity_runtime.rs"]
  const idx=rt.indexOf("let ready = state.plasticity_admission_ready()?;")
  check(idx>=0&&rt.slice(idx).split("if !ready {").length===3,"queued paths")
  const prior=branch[state],after=local.files[state]
  check(after.includes("Ok(self.admitted_generation()?.is_some())"),"generation call")
  // Match the predicates in these exact source versions, not general Rust.
  function extract(code,start,end){
    const off=code.indexOf("fn "+start+"("),stop=code.indexOf(end,off)
    check(off>=0&&stop>off,"scope")
    const v=code.slice(off,stop)
    check(v.includes("self.refresh_generation()?;")&&v.includes("self.runtime.lock()"),"sample")
    check(v.includes("runtime.lifecycle ==")&&v.includes("!runtime.fenced)"),"terms")
    const body=v.slice(v.indexOf("runtime.lifecycle ==")).split("!runtime.fenced)")[0]+"!runtime.fenced"
    const terms=body.split("&&").map(x=>x.trim())
    check(terms[0]==="runtime.lifecycle == AgentLifecycle::Running","lifecycle")
    return terms
  }
  const old=extract(prior,"plasticity_admission_ready","    }")
  const next=extract(after,"admitted_generation","    }")
  const main=extract(a[state],"automation_admission_ready","    }")
  check(String(next)===String(main)&&old.length===3&&next.length===7&&
    new Set(next).size===7&&old.every(k=>next.includes(k)),"runtime predicates")
  let removed=0,both=0,introduced=0,neither=0
  const minimal=[]
  for(let m=0;m<128;m++){
    const missing=next.filter((_,i)=>m&(1<<i))
    const pass=terms=>terms.every(x=>!missing.includes(x))
    if(pass(old)&&!pass(next)){
      removed++
      if(missing.length===1)minimal.push(missing[0])
    }else if(!pass(old)&&pass(next))introduced++
    else if(pass(next))both++
    else neither++
  }
  check(removed===15&&both===1&&!introduced&&minimal.length===4,"table")
  const identities=tree=>Object.fromEntries(Object.keys(tree).sort().map(f=>[f,hash(tree[f])]))
  const cleanup=apply(p.v5,{...prepared,...combined})
  pin(cleanup,meta.archives.v5)
  check(Object.keys(cleanup).every(k=>!(k in plastic)),"v5 overlap")
  const final={...a,...apply(p.v5,a)}
  const reverse={...prepared,...combined,...cleanup,...apply(left.patch,{...prepared,...combined,...cleanup})}
  for(const f of Object.keys(original))check(final[f]!==null&&final[f]===reverse[f],"v5 two orders "+f)
  const result={core:Object.keys(core).length,lock:Object.keys(lock).length,intersect,
    left:left.offsets,right:right.offsets,local:local.offsets,
    joint:identities(final),research:identities(local.files),old,next,minimal,removed,both,introduced,neither,
    basePatch:hash(left.patch),researchPatch:hash(local.patch)}
  return {result,base:left.patch,research:local.patch}
}
export function negative(meta,original,branch,p,hash){
  let rejected=0
  const file="codex-rs/hepta-agentd/src/state.rs"
  const clone=x=>JSON.parse(JSON.stringify(x))
  for(const edit of [
    v=>{v[1][file]+="\n"},
    v=>{v[2][file]=v[1][file]},
    v=>{v[3].lock=v[3].core},
    v=>{v[3].plastic=v[3].plastic.replace("automation_admission_ready","unknown");v[0].pins.plastic=hash(v[3].plastic)},
    v=>{v[2][file]=v[2][file].replace(".then_some(runtime.current_generation))",".then_some(0))");v[0].research[file]=hash(v[2][file])},
    v=>{v[0].archives.v4[file]=v[0].archives.pre[file]},
    v=>{v[3].v4=v[3].v4.replace("@@ -30,6 +30,12","@@ -30,6 +31,12");v[0].pins.v4=hash(v[3].v4)}
  ]){
    const x=clone([meta,original,branch,p])
    edit(x)
    try{assemble(...x,hash)}catch(e){rejected++;continue}
    throw Error("negative accepted")
  }
  return rejected
}
