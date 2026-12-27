// Rebuild unified diffs from pinned byte strings, preserving line endings.
export function checkChain(base,previous,patches,archive,manifest,original,observed,capture,hash) {
  const check=(b,msg)=>{if(!b)throw Error(msg)}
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
  const [a,b,c,d]=patches.map(hash)
  check(a===original.candidate_patch_sha256&&b===observed.candidate_patch_sha256&&c===manifest.candidate_patch_sha256,"chain")
  const A=apply(patches[0],base),B=apply(patches[1],base),C=apply(patches[2],base),D=apply(patches[3],B)
  check(Object.keys(base).length===17&&Object.keys(D).length===1&&Object.keys(archive).length===17,"files")
  const changed=[],diff=[]
  for(const f of Object.keys(base)){
    check(hash(A[f])===original.final_candidate_files[f].sha256,"first")
    check(hash(B[f])===previous.compatibility.expectedFiles[f],"prediction")
    check(C[f]===archive[f]&&hash(C[f])===manifest.candidate_source_files[f].sha256,"archive")
    check((D[f]??B[f])===C[f],"fixture")
    if(A[f]!==B[f])changed.push(f)
    if(B[f]!==C[f])diff.push(f)
  }
  check(changed.length===2&&diff.length===1&&diff[0].endsWith("/state_isolation_tests.rs"),"difference")
  check(capture.testcases===observed.selected_tests&&capture.passed===observed.passed&&capture.failed===observed.failed,"counts")
  const issues={socketLength:capture.sun_len_failure_count,missingCli:0,admission:0,emptyMock:0}
  for(const row of capture.other_failures){
    if(row.text.includes("Cargo binary was not found"))issues.missingCli++
    else if(row.text.includes("append expired durable record")&&row.text.includes("InvalidSnapshot"))issues.admission++
    else if(row.text.includes("The server did not receive any request"))issues.emptyMock++
    else throw Error("unclassified")
  }
  check(Object.values(issues).reduce((x,y)=>x+y,0)===capture.failed,"summary")
  return {patches:[a,b,c,d],changed,diff,predictedThird:Object.keys(B).length,verifiedLast:Object.keys(C).length,
    observed:{passed:capture.passed,failed:capture.failed,issues},fourthRun:manifest.new_fixture_Rust_gate_runs}
}
