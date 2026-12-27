// Pure patch and compatibility review. Treat GitHub text and archive blobs as byte strings.
export function compatibility(first,second,base,branch,hash) {
  function check(x){if(!x) throw Error("inconsistent input")}
  function reconstruct(bundle) {
    const patch=bundle["FINAL.patch"], record=JSON.parse(bundle["RESULT.json"])
    check(hash(patch)===record.final_patch_sha256)
    check(bundle["DEPENDENCIES_BEFORE.json"]===bundle["DEPENDENCIES_AFTER.json"])
    const result={}, rows=[]
    let total=0,blocked=0
    for(const section of patch.split("diff --git ").slice(1)) {
      const [header,...parts]=section.split(/^@@ /m)
      const file=header.split(" ")[0].slice(2)
      const fresh=header.includes("new file mode 100644")
      check(!Object.hasOwn(result,file)&&file.startsWith("codex-rs/hepta-agentd/src/"))
      check(header.startsWith("a/"+file+" b/"+file+"\n"))
      check(fresh===(base[file]===null)&&fresh===(branch[file]===null))
      const original=base[file]??"", lines=original.split("\n"), other=branch[file]??""
      let cursor=0, out=[],unique=0,missed=0,ambiguous=0
      for(const part of parts) {
        const [title,...body]=part.replace(/\n$/,"").split("\n")
        const match=/^-(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(title)
        check(match)
        const pos=Number(match[1])-(match[2]==="0"?0:1)
        const old=body.filter(x=>x[0]!=="+").map(x=>x.slice(1))
        const add=body.filter(x=>x[0]!=="-").map(x=>x.slice(1))
        check(body.every(x=>" +-".includes(x[0])))
        check(old.length===Number(match[2]??1)&&add.length===Number(match[4]??1))
        check(pos>=cursor&&old.every((x,i)=>x===lines[pos+i]))
        out.push(...lines.slice(cursor,pos),...add)
        cursor=pos+old.length
        if(!fresh){
          const full=other.split("\n")
          const hits=full.filter((x,i)=>x===old[0]&&old.every((line,k)=>full[i+k]===line)).length
          if(hits===0)missed++
          else if(hits===1)unique++
          else ambiguous++
          total++
          if(hits!==1)blocked++
        }
      }
      out.push(...lines.slice(cursor))
      const raw=out.join("\n")
      check(hash(raw)===record.final_candidate_files[file].sha256&&raw.length===record.final_candidate_files[file].bytes)
      result[file]=raw
      rows.push({file,fresh,changed:!fresh&&branch[file]!==original,unique,missed,ambiguous})
    }
    check(rows.length===17)
    return {result,rows,total,blocked}
  }
  const a=reconstruct(first),b=reconstruct(second)
  const differing=[],expectedFiles={}
  for(const [file,raw] of Object.entries(a.result)) {
    const next=b.result[file]
    const corrected=raw.replace("use pretty_assertions::assert_eq;\n","")
    expectedFiles[file]=hash(corrected)
    if(next===raw)continue
    const authority=file.endsWith("/prompt_runtime_registry_tests.rs")
    let expected=raw.replace("use pretty_assertions::assert_eq;\n","")
    if(authority)expected=expected.replace("use codex_hepta_types::AuthorityPosture;\n","")
    check(expected===next&&expected!==raw)
    differing.push(file)
  }
  check(differing.length===2)
  return {differing,expectedFiles,total:b.total,blocked:b.blocked,rows:b.rows}
}
