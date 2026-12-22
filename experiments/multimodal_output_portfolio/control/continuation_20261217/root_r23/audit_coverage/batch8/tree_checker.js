function checkFixedTreeLeaves(state,paths,integrity){
 const {utf8,sha1}=integrity;let checks=0;const checked=new Set();const need=(c,m)=>{checks++;if(!c)throw Error(m);};
 const cat=(parts)=>{let n=parts.reduce((s,a)=>s+a.length,0),out=new Uint8Array(n),at=0;for(const a of parts){out.set(a,at);at+=a.length;}return out;};
 const hashTree=(tr)=>{const parts=[];for(const e of tr.tree){need(/^[0-9a-f]{40}$/.test(e.sha),"entry SHA");const mode=e.mode==="040000"?"40000":e.mode;parts.push(utf8(mode+" "+e.path+"\0"));parts.push(Uint8Array.from(e.sha.match(/../g).map(x=>parseInt(x,16))));}const body=cat(parts);return sha1(cat([utf8("tree "+body.length+"\0"),body]));};
 const rows=[];
 for(const path of paths){
  let sha=state.target_tree;const steps=[];const names=path.split("/");
  for(let n=0;n<names.length;n++){
   const tr=state.trees[sha];need(!!tr&&tr.sha===sha&&!tr.truncated,"whole shallow tree "+sha);
   if(!checked.has(sha)){need(hashTree(tr)===sha,"normal Git tree identity "+sha);checked.add(sha);}
   const e=tr.tree.find(x=>x.path===names[n]);need(!!e,"path segment "+names[n]);steps.push({tree:sha,entry:e.path,mode:e.mode,type:e.type,sha:e.sha});
   if(n+1<names.length)need(e.type==="tree","nonleaf is tree");
   else need(e.type==="blob","leaf is blob");
   sha=e.sha;
  }
  const e=steps[steps.length-1];const lastTree=state.trees[steps[steps.length-1].tree],lastEntry=lastTree.tree.find(x=>x.path===e.entry);
  rows.push({path,git_blob:e.sha,mode:e.mode,bytes:lastEntry.size,steps});
 }
 return{schema:"hepta.R21.fixed-extra-dependency-binding.v1",source_commit:state.target_commit,source_tree:state.target_tree,checks,trees_checked:checked.size,rows};
}
