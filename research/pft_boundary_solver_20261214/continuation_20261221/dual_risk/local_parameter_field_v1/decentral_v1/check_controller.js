async function checkController(run) {
 const decode=s=>{const m=/^(-?)0x([0-9a-f]+)(?:\.([0-9a-f]+))?p([+-]?\d+)$/.exec(s);const v=(parseInt(m[2],16)+parseInt(m[3]||"0",16)/16**((m[3]||"").length))*2**Number(m[4]);return m[1]?-v:v;};
 const encode=x=>"0x"+x.toString(16)+"p+0";
 const wrap=x=>({content:[{type:"text",text:JSON.stringify(x)}]});
 async function one(failOwner){
  const packets=[],starts=[],written=[];
  const fake={
   mcp__codex_apps__h_process_start:async a=>{const p=JSON.parse(a.stdin);packets[p.owner]=p;starts.push(p.owner);return wrap({job:{id:"mock-"+p.owner}});},
   mcp__codex_apps__h_process_wait:async a=>wrap({state:a.job_id==="mock-"+failOwner?"failed":"succeeded",exit_code:a.job_id==="mock-"+failOwner?1:0,timed_out:false,output_complete:true}),
   mcp__codex_apps__h_process_read:async a=>{const id=Number(a.job_id.split("-")[1]),p=packets[id];
    const value={completed:true,owner:id,round:0,worker_source_sha256:"w",protocol_sha256:"p",inputs_sha256:"i",cell_ids:p.cells.map(c=>c.id),rows:p.lambda_hex.map(v=>[v,encode(.5*(1-decode(v))),"0x0.0p+0","0x0.0p+0","0x0.0p+0"])};
    const text=JSON.stringify(value)+"\n";return wrap({stdout:{text,next_offset:text.length,eof:true},stderr:{text:"",next_offset:0,eof:true}});},
   mcp__codex_apps__h_text_editor:async a=>{written.push(a);return {content:[{type:"text",text:"Created mock file"}]};}
  };
  const config={worker_source:"source-only mock",worker_sha256:"w",protocol_sha256:"p",inputs_sha256:"i",inputs:{alpha_hex:"0x1.0000000000000p-2",cells:Array.from({length:33},(_,id)=>({id,q_hex:"0x1.0p+0",s_hex:"0x0.0p+0"}))},public_directory:"/mock/public",private_directory:"/mock/private"};
  const result=await run(fake,config,{round:0,low_hex:"0x0.0p+0",high_hex:"0x1.0000000000000p+0",started_unix_ms:Date.now(),failed:false});
  if(starts.length!==2||written.length!==2||!result.state.receipts_persisted)throw new Error("round calls or receipt handling differ");
  if(failOwner===null){
   if(result.state.failed||result.public_record.selection!==48||decode(result.state.low_hex)!==47/64||decode(result.state.high_hex)!==.75)throw new Error("common grid selection differs");
   if(packets[0].lambda_hex[32]!=="0x1.0000000000000p-1"||JSON.stringify(packets[0].lambda_hex)!==JSON.stringify(packets[1].lambda_hex))throw new Error("shared multiplier encoding differs");
  }else if(!result.state.failed||result.public_record.raw_outputs.some(s=>!s)||!result.public_record.errors[failOwner])throw new Error("failed owner evidence lost");
  return {expected_owner_failure:failOwner,compute_launches_mocked:starts.length,receipts_mocked:written.length,grid_length:packets[0].lambda_hex.length,passed:true};
 }
 return {schema:"pft.local-field.dual-controller-preparation.v1",all_checks_passed:true,cases:[await one(null),await one(1)],physical_processes_started:0,actual_inputs_read:0,third_panel_reads:0,model_calls:0,scope:"Mock tools: common hex grid, plain-text editor response and failed-owner retention."};
}
