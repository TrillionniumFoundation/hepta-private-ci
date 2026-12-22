function checkReferenceHeadFormatDelta(input, I) {
  let checks=0;
  const need=(ok,label)=>{checks++;if(!ok)throw new Error(label);};
  const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const ids={
    before_production:"9130f005a04c4a9310514c0ed3fd37c7aa79f686",
    before_tests:"2a88102fa2e1e760dfd8c4a2019633d4ce163a28",
    after_production:"682a59af0c197b1ddde85eb6d3d6ddd97f6cbf93",
    after_tests:"68540c5d090db71054ed23ad0b9d775d9d43db38",
    diff_production:"80d382fa324c72cb49bb2cd922c57cc5a05fa528",
    diff_tests:"1468f0a52eff0a4f5a54691c1baf750b0e0c99ae",
    result:"a3f79aa8c81fec286e79942b0e76440ad93fdf65",
    manifest:"b6d20acf811d18c5f4c95b9679cc356e609400ce"
  };
  const pins={};
  need(eq(Object.keys(input).sort(),Object.keys(ids).sort()),"exact input closure");
  for(const [key,id] of Object.entries(ids)){
    need(typeof input[key]==="string","whole text "+key);
    pins[key]=I.pinText(input[key]);
    need(pins[key].git_blob===id,"source identity "+key);
  }
  function lines(text,label){
    need(text.endsWith("\n")&&!text.includes("\r")&&!text.includes("\0"),"LF full source "+label);
    return text.slice(0,-1).split("\n");
  }
  function parse(diff,name,before,after){
    const ls=lines(diff,name),root="home/qian-qi/HeptaRuntimeTasks/ndu-reference-head-rne-native-v1/";
    const path="tools/research/reference_head_rne_v1/"+name;
    need(ls[0]==="diff --git tested/"+root+"tested/"+path+" formatted/"+root+"formatted/"+path,"git header "+name);
    need(ls[1]==="index "+before.slice(0,7)+".."+after.slice(0,7)+" 100644","index header "+name);
    need(ls[2]==="--- tested/"+root+"tested/"+path,"old header "+name);
    need(ls[3]==="+++ formatted/"+root+"formatted/"+path,"new header "+name);
    const hunks=[];
    let i=4;
    while(i<ls.length){
      const m=/^@@ -([1-9][0-9]*)(?:,([0-9]+))? \+([1-9][0-9]*)(?:,([0-9]+))? @@(?: .*)?$/.exec(ls[i++]);
      need(!!m,"hunk header "+name);
      const h={a:Number(m[1]),ac:m[2]===undefined?1:Number(m[2]),b:Number(m[3]),bc:m[4]===undefined?1:Number(m[4]),lines:[]};
      while(i<ls.length&&!ls[i].startsWith("@@ ")){
        need(/^[ +\-]/.test(ls[i]),"hunk line kind "+name);
        h.lines.push(ls[i++]);
      }
      need(h.lines.filter(s=>s[0]!=="+").length===h.ac,"old count "+name);
      need(h.lines.filter(s=>s[0]!=="-").length===h.bc,"new count "+name);
      hunks.push(h);
    }
    need(hunks.length>0,"nonempty actual delta "+name);
    return hunks;
  }
  function apply(source,hunks,reverse,label){
    const src=lines(source,label),out=[];let p=0;
    for(const h of hunks){
      const a=(reverse?h.b:h.a)-1,b=(reverse?h.a:h.b)-1;
      need(a>=p&&a<=src.length,"monotone source hunk "+label);
      out.push(...src.slice(p,a));p=a;
      need(out.length===b,"destination hunk coordinate "+label);
      for(const raw of h.lines){
        const mark=reverse?(raw[0]==="+"?"-":raw[0]==="-"?"+":" "):raw[0],text=raw.slice(1);
        if(mark!="+"){need(p<src.length&&src[p]===text,"complete context/deletion "+label);p++;}
        if(mark!=="-")out.push(text);
      }
    }
    out.push(...src.slice(p));
    return out.join("\n")+"\n";
  }
  function tokens(source){
    const out=[];let i=0;
    const ops=["<<=",">>=","..=","...","->","=>","::","==","!=","<=",">=","&&","||","<<",">>","+=","-=","*=","/=","%=","^=","&=","|=",".."];
    while(i<source.length){
      if(/\s/.test(source[i])){i++;continue;}
      const start=i;
      if(source.startsWith("//",i)){
        i=source.indexOf("\n",i);if(i<0)i=source.length;
        out.push(source.slice(start,i));continue;
      }
      if(source.startsWith("/*",i)){
        let depth=1;i+=2;
        while(depth&&i<source.length){
          if(source.startsWith("/*",i)){depth++;i+=2;}
          else if(source.startsWith("*/",i)){depth--;i+=2;}
          else i++;
        }
        need(depth===0,"closed block comment");out.push(source.slice(start,i));continue;
      }
      if(source[i]==='"'||source[i]==="'"){
        const quote=source[i++];let closed=false;
        while(i<source.length){
          if(source[i]==="\\"){i+=2;continue;}
          if(source[i++]===quote){closed=true;break;}
        }
        need(closed,"closed fixed string/char literal");out.push(source.slice(start,i));continue;
      }
      if(/[A-Za-z_]/.test(source[i])){
        i++;while(i<source.length&&/[A-Za-z0-9_]/.test(source[i]))i++;
        out.push(source.slice(start,i));continue;
      }
      if(/[0-9]/.test(source[i])){
        i++;while(i<source.length&&/[A-Za-z0-9_]/.test(source[i]))i++;
        out.push(source.slice(start,i));continue;
      }
      const op=ops.find(s=>source.startsWith(s,i));
      if(op){out.push(op);i+=op.length;continue;}
      need(/^[{}()[\],;:.!?~+\-*/%&|^<>=#@$]$/.test(source[i]),"supported fixed Rust token "+source[i]);
      out.push(source[i++]);
    }
    return out;
  }
  function replaceUnique(all,from,to,label){
    const f=tokens(from),t=tokens(to),hits=[];
    for(let i=0;i+f.length<=all.length;i++)if(f.every((v,k)=>all[i+k]===v))hits.push(i);
    need(hits.length===1,"unique permitted edit "+label);
    const p=hits[0];return all.slice(0,p).concat(t,all.slice(p+f.length));
  }
  const pairs=[
    ["production","reference_head.rs"],
    ["tests","reference_head_tests.rs"]
  ];
  const counts={};
  for(const [key,name] of pairs){
    const hs=parse(input["diff_"+key],name,ids["before_"+key],ids["after_"+key]);
    need(apply(input["before_"+key],hs,false,key+" forward")===input["after_"+key],"full forward byte reconstruction "+key);
    need(apply(input["after_"+key],hs,true,key+" reverse")===input["before_"+key],"full reverse byte reconstruction "+key);
    counts[key]={hunks:hs.length,removed:hs.reduce((n,h)=>n+h.lines.filter(s=>s[0]==="-").length,0),added:hs.reduce((n,h)=>n+h.lines.filter(s=>s[0]==="+").length,0)};
  }
  let p=tokens(input.after_production);
  p=replaceUnique(p,
    "pub fn affine16_bits(weights: &[u32; WIDTH], inputs: &[u32; WIDTH], bias: u32,) -> Result<u32, Error> {",
    "pub fn affine16_bits(weights: &[u32; WIDTH], inputs: &[u32; WIDTH], bias: u32) -> Result<u32, Error> {","affine parameter trailing comma");
  p=replaceUnique(p,
    "u32::from_le_bytes([bytes[offset], bytes[offset + 1], bytes[offset + 2], bytes[offset + 3],])",
    "u32::from_le_bytes([bytes[offset], bytes[offset + 1], bytes[offset + 2], bytes[offset + 3]])","read_word array trailing comma");
  p=replaceUnique(p,
    "pub fn image_head_bits(parameters: &[u8], h: &[u32; WIDTH], sigma: i32,) -> Result<[u32; OUTPUTS], Error> {",
    "pub fn image_head_bits(parameters: &[u8], h: &[u32; WIDTH], sigma: i32) -> Result<[u32; OUTPUTS], Error> {","image parameter trailing comma");
  const oldp=tokens(input.before_production);
  need(eq(p,oldp),"all production tokens/comments/literals equal after exactly three commas");
  let t=replaceUnique(tokens(input.after_tests),
    "use head::Error; use head::OUTPUTS; use head::PARAMETER_BYTES; use head::REQUEST_BYTES; use head::RESPONSE_BYTES; use head::WIDTH;",
    "use head::{Error, OUTPUTS, PARAMETER_BYTES, REQUEST_BYTES, RESPONSE_BYTES, WIDTH};","six equivalent Item imports");
  const oldt=tokens(input.before_tests);
  need(eq(t,oldt),"all test tokens/comments/literals equal after import grouping");
  const r=JSON.parse(input.result),m=JSON.parse(input.manifest);
  const simple=(x)=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
  function boundText(path,pin){
    const entries=m.files.filter(x=>x.path===path);
    need(entries.length===1&&eq(simple(entries[0]),pin),"whole manifest binding "+path);
  }
  need(new Set(m.files.map(x=>x.path)).size===m.files.length,"manifest unique paths");
  boundText("RESULT.json",pins.result);
  for(const [key,name] of pairs){
    const path="tools/research/reference_head_rne_v1/"+name;
    for(const [prefix,side] of [["original/","before"],["tested/","before"],["after/","after"],["formatted/","after"]])
      boundText(prefix+path,pins[side+"_"+key]);
    const k=key==="production"?0:1;
    boundText("format_diff_"+k+".stdout",pins["diff_"+key]);
    const before=r.source_before.filter(x=>x.path===path),tested=r.source_after_tests.filter(x=>x.path===path),formatted=r.source_after_fmt.filter(x=>x.path===path);
    need(before.length===1&&eq(simple(before[0]),pins["before_"+key]),"result before "+key);
    need(tested.length===1&&eq(simple(tested[0]),pins["before_"+key]),"result tested "+key);
    need(formatted.length===1&&eq(simple(formatted[0]),pins["after_"+key]),"result formatted "+key);
    const fd=r.format_differences.filter(x=>x.path===path);
    need(fd.length===1&&!fd[0].equal&&eq(simple(fd[0].tested),pins["before_"+key])&&eq(simple(fd[0].formatted),pins["after_"+key])&&eq(simple(fd[0].full_diff),pins["diff_"+key]),"complete delta identity in result "+key);
  }
  need(r.source_before.length===9&&eq(r.source_before,r.source_after_tests),"nine unchanged tested source/data identities");
  need(r.source_after_fmt.length===9&&r.source_after_fmt.slice(2).every((x,k)=>eq(x,r.source_before[k+2])),"seven fixture data identities unchanged by fmt");
  need(r.exit_code===0&&r.native_execution_complete===true&&r.five_methods_confirmed===true&&r.four_complete_responses_confirmed===true&&r.required_fmt_confirmed===true&&r.format_exit_code===0,"reported completed native phases");
  need(r.formatted_equal_tested===false&&r.formatted_sources_qualified===false&&m.formatted_sources_qualified===false,"preserve original unqualified-format status");
  need(r.formatted_source_status==="CHANGED_PENDING_COMPLETE_DELTA_REVIEW_AND_NEW_PIN_BINDING","actual source status unchanged");
  need(r.full_model_calls===0&&r.training_calls===0&&r.package_installs===0&&r.old_mkl_uniform_bridge_closed===false,"scope boundary");
  need(r.input.git_blob==="de8cfa2dd3ee155cbac108f1ba9273ef3cdc9132","original tested input identity");
  const wanted=["exact_primitive_oracle_fixtures","exact_activation_oracle_and_domain_fixtures","operation_order_and_fma_are_observable","actual_fixed_head_matches_all_four_complete_oracles","validation_and_late_failure_leave_response_unchanged"];
  need(r.rust_tests.length===5,"five records");
  r.rust_tests.forEach((x,k)=>need(x.id===wanted[k]&&x.ordinal===k&&x.actual_exit_code===0&&eq(x.summary,["ok","1","0","0","0","4"]),"exact native method record "+k));
  const ci=r.commands.findIndex(x=>x.label==="compile_reference_head"),fi=r.commands.findIndex(x=>x.label==="required_fmt");
  need(ci===15&&fi===24&&r.commands.length===29,"actual fixed command positions");
  need(r.commands[ci].argv.includes("--edition=2021")&&r.commands[ci].argv.includes("--test"),"same standalone module compile");
  need(eq(r.commands[fi].argv,["/home/qian-qi/.cargo/bin/just","fmt"]),"required actual fmt argv");
  need(r.commands.slice(fi+1).every(x=>!x.argv.some(a=>a.includes("/bin/reference_head_tests")||a.endsWith("/bin/rustc"))),"no compile/test after fmt");
  r.commands.forEach((x,k)=>{
    need(x.issue===null&&!x.timed_out&&!x.output_limit_exceeded,"command complete "+k);
    need(x.returncode===(k>=27?1:0),"actual command returncode "+k);
  });
  const pub="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/reference_head_rne/";
  return {
    schema:"hepta.reference-head.format-delta-independent.v1",success:true,checks,
    input_pins:pins,deltas:counts,
    token_equivalence:{production_tokens:oldp.length,tests_tokens:oldt.length,production_exact_trailing_comma_edits:3,test_exact_import_group_edits:1,all_other_tokens_literals_and_comments_unchanged:true},
    final_bindings:pairs.map(([key,name])=>({path:pub+name,native_tested:pins["before_"+key],formatted_publication:pins["after_"+key],basis:"whole forward/reverse delta and narrowly normalized token equivalence; original native run supplies test evidence",formatted_postimage_itself_compiled_or_tested:false})),
    reported_native_scope:{five_exact_methods:true,four_complete_oracle_responses:true,tests_before_fmt:true,fmt_exit_zero:true},
    qualification:"SOURCE_EQUIVALENCE_AND_PUBLICATION_BINDING; full H/log/archive acceptance remains ROOT-owned",
    no_native_or_H_calls:true,no_ref_mutation:true,old_MKL_bridge_not_closed:true
  };
}
