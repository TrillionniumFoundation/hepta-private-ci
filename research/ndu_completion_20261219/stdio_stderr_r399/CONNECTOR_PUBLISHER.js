async function publishPatchConnector(req, tools, store, load) {
  const repo="TrillionniumFoundation/hepta-private-ci";
  const branch="research/ndu-reference-policy-282018-r386-v1";
  if(!/^[a-z0-9_-]+$/.test(req.label)||!/^[a-f0-9]{40}$/.test(req.parent))throw new Error("identity");
  const key="connector_patch_publication_"+req.label;
  if(load(key))throw new Error("already attempted; inspect original state");
  const state={request:req,stage:"INITIAL",calls:[],files:[],ref_updated:false};
  store(key,state);
  function object(raw) {
    if(raw.isError)throw new Error("GitHub isError");
    const s=raw.structuredContent;
    if(s&&typeof s.content==="string")return JSON.parse(s.content);
    if(s)return s;
    const ts=(raw.content||[]).filter(x=>x.type==="text");
    if(ts.length!==1)throw new Error("unknown response");
    return JSON.parse(ts[0].text);
  }
  async function call(name,args){
    const row={name,args,status:"ENTERED"};
    state.calls.push(row);state.stage=name;store(key,state);
    try{row.response=await tools[name](args);row.status="RETURNED";store(key,state);return row.response;}
    catch(error){row.status="TRANSPORT_EXCEPTION_EFFECT_UNKNOWN";row.error=String(error);store(key,state);throw error;}
  }
  async function checkpoint(stage){
    const contents=JSON.stringify({schema:"connector-only-publication-receipt-v1",stage,state,publisher:publishPatchConnector.toString()})+"\n";
    const args={repository_full_name:repo,content:contents,encoding:"utf-8"};
    store(key+"_checkpoint_"+stage+"_request",args);
    const raw=await tools.mcp__codex_apps__github_create_blob(args);
    store(key+"_checkpoint_"+stage+"_response",raw);
    const oid=object(raw).sha;
    if(!/^[a-f0-9]{40}$/.test(oid))throw new Error("checkpoint blob missing");
    const read=await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:repo,blob_sha:oid});
    if(read.isError||read.structuredContent?.content!==contents)throw new Error("checkpoint readback");
    store(key+"_checkpoint_"+stage,{sha:oid,whole_readback_equal:true});
    return oid;
  }
  try{
    const url="https://api.github.com/repos/"+repo+"/git/ref/heads/"+branch;
    const before=object(await call("mcp__codex_apps__github_fetch",{url}));
    if(before.object.sha!==req.parent)throw new Error("initial lease changed");
    const parent=object(await call("mcp__codex_apps__github_fetch",{url:"https://api.github.com/repos/"+repo+"/git/commits/"+req.parent}));
    if(!Array.isArray(req.contracts)||req.contracts.length!==6)throw new Error("six unchanged contracts required");
    for(const contract of req.contracts){
      const current=await call("mcp__codex_apps__github_fetch_file",{repository_full_name:repo,path:contract.path,ref:req.parent,encoding:"utf-8"});
      if(current.isError||current.structuredContent?.sha!==contract.sha||current.structuredContent?.content!==contract.text)throw new Error("unchanged contract identity");
    }
    const paths=new Set();
    for(const f of req.files){
      const allowed=["codex-rs/exec-server/src/client_transport.rs","codex-rs/exec-server/src/client_transport_stderr.rs","codex-rs/exec-server/src/client_transport_stderr_tests.rs"];
      if(req.files.length!==3||paths.has(f.path)||typeof f.text!=="string"||!allowed.includes(f.path))throw new Error("exact stderr patch scope");
      const prior=await call("mcp__codex_apps__github_fetch_file",{repository_full_name:repo,path:f.path,ref:req.parent,encoding:"utf-8"});
      if(f.before===null){
        if(!prior.isError||prior.structuredContent?.error_code!=="NOT_FOUND"||prior.structuredContent?.error_data?.status!=="404")throw new Error("new source absence not proved");
      }else if(prior.isError||prior.structuredContent?.sha!==f.before.sha||prior.structuredContent?.content!==f.before.text)throw new Error("existing source identity changed");
      paths.add(f.path);
      const b=object(await call("mcp__codex_apps__github_create_blob",{repository_full_name:repo,content:f.text,encoding:"utf-8"}));
      if(f.git_blob&&b.sha!==f.git_blob)throw new Error("expected blob identity");
      state.files.push({path:f.path,mode:"100644",type:"blob",sha:b.sha});
    }
    const tree=object(await call("mcp__codex_apps__github_create_tree",{repository_full_name:repo,base_tree_sha:parent.tree.sha,tree_elements:state.files}));
    const commit=object(await call("mcp__codex_apps__github_create_commit",{repository_full_name:repo,message:req.message,parent_sha:req.parent,tree_sha:tree.sha}));
    state.commit=commit.sha;store(key,state);
    const diff=object(await call("mcp__codex_apps__github_compare_commits",{repo_full_name:repo,base:req.parent,head:commit.sha}));
    if(diff.ahead_by!==1||diff.behind_by!==0||diff.too_large||diff.files.length!==req.files.length)throw new Error("commit topology/files");
    const rows=new Map(diff.files.map(x=>[x.filename,x]));let changed=0;
    for(let i=0;i<req.files.length;i++){
      const f=req.files[i],row=rows.get(f.path);
      if(!row||row.status!==(f.before===null?"added":"modified")||row.additions!==f.additions||row.deletions!==f.deletions)throw new Error("exact source diff stats");
      changed+=row.additions+row.deletions;
      const got=await call("mcp__codex_apps__github_fetch_file",{repository_full_name:repo,path:f.path,ref:commit.sha,encoding:"utf-8"});
      if(got.isError||got.structuredContent?.content!==f.text||got.structuredContent?.sha!==state.files[i].sha)throw new Error("complete file readback");
    }
    if(!(changed<500))throw new Error("changed-line cap");
    state.changed_lines=changed;
    state.pre_update_checkpoint=await checkpoint("PRE_UPDATE");
    const lease=object(await call("mcp__codex_apps__github_fetch",{url}));
    if(lease.object.sha!==req.parent)throw new Error("final lease changed");
    const update=await call("mcp__codex_apps__github_update_ref",{repository_full_name:repo,branch_name:branch,sha:commit.sha,expected_sha:req.parent,force:false});
    if(update.isError||object(update).success!==true)throw new Error("ref update unsuccessful");
    state.ref_updated=true;store(key,state);
    const after=object(await call("mcp__codex_apps__github_fetch",{url}));
    if(after.object.sha!==commit.sha)throw new Error("post-update lease changed");
    state.stage="COMPLETE";state.head=commit.sha;store(key,state);
    const receipt=await checkpoint("COMPLETE");
    state.complete_receipt_blob=receipt;store(key,state);
    return {status:"COMPLETE",head:commit.sha,changed_lines:changed,files:req.files.length,receipt_blob:receipt};
  }catch(error){
    state.error=String(error);store(key,state);
    try{state.failure_receipt_blob=await checkpoint("FAILURE");store(key,state);}catch(retention){state.retention_error=String(retention);store(key,state);}
    throw error;
  }
}
