function compareBytes(a,b){const n=Math.min(a.length,b.length);for(let i=0;i<n;i++)if(a[i]!==b[i])return a[i]-b[i];return a.length-b.length;}
function treeHash(entries){
 const es=entries.map(e=>({...e,sort:u.utf8(e.name+(e.type==="tree"?"/":""))})).sort((a,b)=>compareBytes(a.sort,b.sort));
 const chunks=[];let len=0;
 for(const e of es){const text=u.utf8(e.mode.replace(/^0+/,"")+" "+e.name+"\0");const sh=Uint8Array.from(e.sha.match(/../g).map(h=>parseInt(h,16)));chunks.push(text,sh);len+=text.length+sh.length;}
 const h=u.utf8("tree "+len+"\0"), out=new Uint8Array(h.length+len);out.set(h);let n=h.length;for(const c of chunks){out.set(c,n);n+=c.length;}return u.sha1bytes(out);
}
function rootFromFiles(rows){
 const dirs=new Map([["",[]]]);
 for(const r of rows){const parts=r.path.split("/");for(let i=1;i<parts.length;i++){const p=parts.slice(0,i).join("/");if(!dirs.has(p))dirs.set(p,[]);}const dir=parts.slice(0,-1).join("/");dirs.get(dir).push({name:parts.at(-1),mode:r.mode,type:r.type,sha:r.sha});}
 for(const p of [...dirs.keys()].filter(Boolean).sort((a,b)=>b.split("/").length-a.split("/").length)){const sha=treeHash(dirs.get(p));const sp=p.lastIndexOf("/"),parent=sp<0?"":p.slice(0,sp),name=p.slice(sp+1);dirs.get(parent).push({name,mode:"040000",type:"tree",sha});}
 return {root:treeHash(dirs.get("")),directories_including_root:dirs.size};
}
