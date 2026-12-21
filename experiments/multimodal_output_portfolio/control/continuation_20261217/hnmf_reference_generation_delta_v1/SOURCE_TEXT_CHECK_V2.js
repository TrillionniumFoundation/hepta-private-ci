function checkF52(input, textByName, pinText) {
  let checks=0;
  function need(value,message){checks++;if(!value)throw Error(message);}
  need(input.schema==="hnmf-reference-generation-delta-metadata-v1","schema");
  for(const p of input.inputs){
    need(typeof textByName[p.name]==="string","input present "+p.name);
    const h=pinText(textByName[p.name]);
    need(h.bytes===p.bytes,"bytes "+p.name);
    need(h.sha256===p.sha256,"sha256 "+p.name);
    need(h.git_blob===p.git_blob,"git blob "+p.name);
  }
  const before=textByName["original/lib.rs"],after=textByName["proposed/lib.rs"];
  const test=textByName["proposed/generation_delta_tests.rs"], patch=textByName["PATCH.diff"];
  const edits=JSON.parse(textByName["EXACT_REPLACEMENTS.json"]).edits;
  let forward=before;
  for(const e of edits){
    need(forward.split(e.before).length-1===e.occurrences,"forward occurrence "+e.label);
    forward=forward.split(e.before).join(e.after);
  }
  need(forward===after,"exact forward replacements");
  let reverse=after;
  for(const e of [...edits].reverse()){
    need(reverse.split(e.after).length-1===e.occurrences,"reverse occurrence "+e.label);
    reverse=reverse.split(e.after).join(e.before);
  }
  need(reverse===before,"exact reverse replacements");
  const a=before.split("\n"),b=after.split("\n");
  need(a.filter(x=>x.startsWith("pub ")||x.startsWith("    pub ")).join("\n")===b.filter(x=>x.startsWith("pub ")||x.startsWith("    pub ")).join("\n"),"public API declarations unchanged");
  for(const name of ["CURRENT_RUN_MUTATION_ALLOWED","ONLINE_TOPOLOGY_ACTIVATION_ALLOWED","PRODUCTION_AUTHORITY","EXTERNAL_EFFECTS_ALLOWED"]){
    const line="pub const "+name+": bool = false;";
    need(before.includes(line)&&after.includes(line),"authority "+name);
  }
  need(before.slice(before.indexOf("#[cfg(test)]\nmod tests {"))===after.slice(after.indexOf("#[cfg(test)]\nmod tests {")),"all existing inline tests unchanged");
  need((after.match(/checked_next_generation\([^;\n]*\)\?/g)||[]).length===5,"five checked successor calls");
  need(!after.includes("self.generation + 1")&&!after.includes("self.predecessor_generation + 1"),"raw generation expressions replaced");
  need(after.includes("if eligibility != i64::from(synapse.eligibility_ppm) || delta != 0 {"),"eligibility and raw desired-delta row admission unchanged");
  need((after.match(/delta_ppm: effective_delta as i32,/g)||[]).length===2,"two effective-delta fields");
  need(after.includes('#[path = "generation_delta_tests.rs"]\nmod generation_delta_tests;'),"sibling module wired");
  const expectedTests=input.regression_functions;
  for(const name of expectedTests)need(test.includes("fn "+name+"("),"declared regression "+name);
  need((test.match(/#\[test\]/g)||[]).length===expectedTests.length,"new declared test count");
  const segments=patch.split(/(?=^diff --git )/m).filter(Boolean);
  need(segments.length===2,"two patch targets");
  const targets=[
    {path:input.original_path,before,after},
    {path:input.new_test_path,before:"",after:test},
  ];
  let hunkCount=0,plus=0,minus=0;
  for(let k=0;k<segments.length;k++){
    const segment=segments[k],target=targets[k],lines=segment.slice(0, -1).split("\n");
    need(lines[0]==="diff --git a/"+target.path+" b/"+target.path,"target "+k);
    const hunks=[];for(let i=0;i<lines.length;i++){
      const m=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(lines[i]);if(!m)continue;
      const records=[];i++;while(i<lines.length&&!lines[i].startsWith("@@ ")){need(/^[ +\-]/.test(lines[i]),"hunk line prefix");records.push([lines[i][0],lines[i].slice(1)]);i++;}i--;
      const h={oldStart:Number(m[1]),oldCount:Number(m[2]),newStart:Number(m[3]),newCount:Number(m[4]),records};hunks.push(h);hunkCount++;
      need(records.filter(x=>x[0]!=="+").length===h.oldCount,"old hunk count");
      need(records.filter(x=>x[0]!=="-").length===h.newCount,"new hunk count");
      plus+=records.filter(x=>x[0]==="+").length;minus+=records.filter(x=>x[0]==="-").length;
    }
    function apply(source,reversed){
      const original=source===""?[]:source.slice(0,-1).split("\n"),out=[];let cursor=0;
      for(const h of hunks){
        const start=reversed?h.newStart:h.oldStart,count=reversed?h.newCount:h.oldCount;
        const offset=count===0?start:start-1;
        need(offset>=cursor&&offset<=original.length,"hunk cursor");
        out.push(...original.slice(cursor,offset));
        const oldRows=h.records.filter(x=>x[0]!== (reversed?"-":"+")).map(x=>x[1]);
        const newRows=h.records.filter(x=>x[0]!== (reversed?"+":"-")).map(x=>x[1]);
        need(original.slice(offset,offset+count).join("\n")===oldRows.join("\n"),"hunk preimage");
        out.push(...newRows);cursor=offset+count;
      }
      out.push(...original.slice(cursor));return out.length?out.join("\n")+"\n":"";
    }
    need(apply(target.before,false)===target.after,"patch forward "+target.path);
    need(apply(target.after,true)===target.before,"patch reverse "+target.path);
  }
  need(hunkCount===10&&plus===393&&minus===7,"minimal patch counts");
  need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e","fixed source identity");
  need(input.new_path_absent_in_fixed_catalog===true,"new path absence metadata");
  need(input.source_or_tests_executed===false&&input.local_files_written===false,"static scope");
  return {schema:"hnmf-reference-generation-delta-metadata-result-v1",status:"NORMAL_TEXT_METADATA_ONLY",checks,targets:2,hunks:hunkCount,added_lines:plus,removed_lines:minus,new_regression_functions:expectedTests.length,source_or_tests_executed:false,h_calls:0,project_processes:0,ast_or_imports:0,ref_mutations:0,additional_audit_credit:0,limitations:["No Rust compilation, formatting, Clippy or test execution.","The declared tests and reference consumer contract require ROOT's actual original gates.","This result verifies text identities and exact patch reconstruction; it is not a scientific or production pass."]};
}
