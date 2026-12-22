function(I){
"use strict";
function need(v,m){if(!v)throw Error(m);}
function cat(a){const out=new Uint8Array(a.reduce((n,x)=>n+x.length,0));let n=0;for(const x of a){out.set(x,n);n+=x.length;}return out;}
function treeHash(t){
 need(t.truncated===false&&Array.isArray(t.tree),"complete shallow tree");
 const rows=[...t.tree].sort((a,b)=>{const x=a.path+(a.type==="tree"?"/":""),y=b.path+(b.type==="tree"?"/":"");return x<y?-1:x>y?1:0;});
 const body=cat(rows.map(r=>{need(/^[^/\u0000]+$/.test(r.path)&&/^[\x20-\x7e]+$/.test(r.path),"ASCII tree name");need((r.type==="blob"&&["100644","100755","120000"].includes(r.mode))||(r.type==="tree"&&r.mode==="040000"),"mode");need(/^[0-9a-f]{40}$/.test(r.sha),"digest");return cat([I.utf8((r.mode==="040000"?"40000":r.mode)+" "+r.path+"\0"),Uint8Array.from(r.sha.match(/../g).map(x=>parseInt(x,16)))]);}));
 return I.sha1(cat([I.utf8("tree "+body.length+"\0"),body]));
}
function build(rootText,packageText,docsText,sourceMap){
 const root=JSON.parse(rootText),pkg=JSON.parse(packageText),docs=JSON.parse(docsText);
 for(const[t,h]of[[root,"1e0a5724aa072f1817ce860c976d14142a3a425e"],[pkg,"f9e8ceb5c948ffa3f8826b78f865b0a96def81c4"],[docs,"9681dc997b3b078ed68e2a947c97d2020a3719e0"]])need(t.sha===h&&treeHash(t)===h,"exact whole tree");
 need(root.tree.find(x=>x.path==="hepta").sha===pkg.sha&&root.tree.find(x=>x.path==="docs").sha===docs.sha,"root membership");
 need(pkg.tree.length===293&&pkg.tree.every(x=>x.type==="blob"&&x.mode==="100644"&&/^[A-Za-z_][A-Za-z0-9_]*\.py$/.test(x.path)),"full Python package");
 const selected=pkg.tree.map(x=>({...x,path:"hepta/"+x.path}));selected.push(root.tree.find(x=>x.path==="pyproject.toml"));
 for(const name of["HIA_CORE_LOWERING_ABI.json","HIA_CORE_EMITTER_ABI.json","HIA_BYTE_WRAPPER_ABI.json","HIA_MACHINE_OBJECT_ABI.json"]){const r=docs.tree.find(x=>x.path===name);need(r&&r.type==="blob"&&r.mode==="100644","ABI membership");selected.push({...r,path:"docs/"+r.path});}
 selected.sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
 need(selected.length===298&&new Set(selected.map(x=>x.path)).size===298&&Object.keys(sourceMap).length===298,"exact inventory");
 const files=selected.map(r=>{const content=sourceMap[r.path];need(typeof content==="string","whole source");const pin=I.pinText(content);need(pin.git_blob===r.sha&&pin.bytes===r.size,"source membership");return{path:r.path,mode:r.mode,...pin,content};});
 need(files.reduce((n,x)=>n+x.bytes,0)===4543566,"source bytes");
 need(sourceMap["hepta/hia_default_native_pin.py"]==='"""Build-derived native default pin; None is the portable source profile."""\n\nRELEASE_PIN = None\n',"unchanged portable source pin");
 const groups=[];let current=[];
 for(const f of files){if(current.length&&I.utf8(JSON.stringify([...current,f])).length>850000){groups.push(current);current=[];}current.push(f);}if(current.length)groups.push(current);
 const packs=groups.map((rows,index)=>{const value={schema:"hepta.hia.reference-source-pack.v1",repository:"TrillionniumFoundation/Hepta",commit:"722e00d07d10ecc9546f5f2ec8a0de9733781fb5",root_tree:root.sha,package_tree:pkg.sha,part_index:index,part_count:groups.length,files:rows};const text=JSON.stringify(value)+"\n",pin=I.pinText(text);need(pin.bytes<=900000,"bounded part");return{name:"ndu-hia-reference-head-source-v1-part-"+String(index).padStart(2,"0")+".json",text,pin,file_count:rows.length};});
 return{schema:"hepta.hia.reference-source-bundle.v1",repository:"TrillionniumFoundation/Hepta",commit:"722e00d07d10ecc9546f5f2ec8a0de9733781fb5",root_tree:root.sha,package_tree:pkg.sha,docs_tree:docs.sha,source_files:298,package_files:293,source_bytes:4543566,tree_objects_reconstructed:3,tree_inputs:[I.pinText(rootText),I.pinText(packageText),I.pinText(docsText)],files:files.map(({content,...r})=>r),packs,scope:"Fixed source package, checkout marker and four ABI resources. Source collection is not semantic review or installed MCP-owner qualification. Portable profile must reject every present HEPTA_HIA_* environment key, retain original guards, and make no selection override."};
}
return{build,treeHash};
}