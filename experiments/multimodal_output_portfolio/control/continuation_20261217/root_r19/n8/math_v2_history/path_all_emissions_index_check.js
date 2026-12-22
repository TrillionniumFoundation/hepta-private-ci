function checkAllEmissionIndices(trees) {
 let checks=0, paths=0, emissions=0, overwrittenPathCount=0;
 const need=(ok,why)=>{checks++;if(!ok)throw Error(why);};
 for(const tree of trees){
  need(tree.leaves.length===73&&tree.payloads.length===76,"whole actual catalog");
  for(const leaf of tree.leaves){
   const d=leaf.depth,p=leaf.path,ids=[0,1,2,3],current=ids.slice();
   if(d>0){const b=2*p[0]+Number(p[1]===1);ids.push(4+9*b);current[p[0]]=ids[4];
    if(d===2){ids.push(5+9*b+2*p[2]+Number(p[3]===1));current[p[2]]=ids[5];if(p[0]===p[2])overwrittenPathCount++;}}
   need(ids.length===4+d&&new Set(ids).size===ids.length,"all emissions retained");
   need(JSON.stringify(current)===JSON.stringify(leaf.payload_ids),"selected final payload membership exact");
   need(ids.every(i=>i>=0&&i<76),"whole media emission indices");
   for(let j=0;j<ids.length;j++){
    const mode=j<4?j:p[j===4?0:2];
    need(tree.payloads[ids[j]].mode===["text","image","audio","video"][mode],"every actual emission modality");
   }
   paths++;emissions+=ids.length;
  }
 }
 need(paths===584&&overwrittenPathCount===128,"complete overwritten-same-mode path coverage");
 return {schema:"N8.all-emitted-path-static-index-check.v1",all_passed:true,checks,
  source_tree_records:8,paths,emissions,overwritten_same_modality_paths:overwrittenPathCount,
  no_Python_or_model_execution:true,scope:"Canonical index algebra against eight complete original TREE records, not native byte equivalence."};
}
