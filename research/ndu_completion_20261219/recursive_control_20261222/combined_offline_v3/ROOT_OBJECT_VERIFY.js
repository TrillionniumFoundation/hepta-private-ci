function verify(b,capture,patch,h){
 const {sha1,joinBytes}=Function(b.verification.sha1_helper_source)(),checks=[];
 const ck=(id,ok)=>{checks.push({id,pass:!!ok});if(!ok)throw Error(id);};
 const enc=h.utf8,hash=h.sha256,git=(t,x)=>sha1(joinBytes([enc(t+" "+x.length+"\0"),x]));
 const canon=x=>Array.isArray(x)?x.map(canon):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
 const same=(a,b)=>JSON.stringify(canon(a))===JSON.stringify(canon(b));
 const cmp=(a,b)=>{for(let i=0;i<Math.min(a.length,b.length);i++)if(a[i]!==b[i])return a[i]-b[i];return a.length-b.length;};
 ck("known-empty-blob",git("blob",new Uint8Array())==="e69de29bb2d1d6434b8b29ae775ad8c2e48c5391");
 ck("host-not-claimed",["host_import","fsck","checkout"].every(k=>b.verification[k]===null));
 ck("counts",b.trees.length===13&&b.blobs_from_retained_capture.length===48&&b.required_existing_objects.length===631);
 const gd=h.losslessJSON(b.provenance.gitdata_original_utf8),co=h.losslessJSON(b.provenance.compare_original_utf8),raw=enc(b.commit.body_utf8),ls=b.commit.body_utf8.split("\n");
 ck("commit-whole",raw.length===b.commit.bytes&&hash(raw)===b.commit.sha256&&git("commit",raw)===b.commit.sha);
 ck("commit-api",gd.sha===b.commit.sha&&gd.sha===b.target.commit&&gd.tree.sha===b.target.tree&&same(gd.parents.map(p=>p.sha),b.target.parents));
 const id=(k,o)=>k+" "+o.name+" <"+o.email+"> "+Math.floor(Date.parse(o.date)/1000)+" -0500";
 ck("commit-fields",ls[0]==="tree "+gd.tree.sha&&ls[1]==="parent "+gd.parents[0].sha&&ls[2]===id("author",gd.author)&&ls[3]===id("committer",gd.committer)&&ls.slice(5).join("\n")===gd.message);
 ck("mailbox-whole",enc(patch).length===b.provenance.mailbox_bytes&&hash(enc(patch))===b.provenance.mailbox_sha256);
 const mail=b.provenance.f607_mail_original_utf8;
 ck("mail-original",patch.includes(mail)&&mail.startsWith("From "+b.commit.sha+" Mon Sep 17 00:00:00 2001\n")&&mail.includes("Date: Mon, 28 Dec 2026 00:18:18 -0500\n"));
 ck("compare",co.base_commit.sha===b.base.commit&&co.base_commit.commit.tree.sha===b.base.tree&&co.ahead_by===32&&co.files.length===48&&co.commits.at(-1).sha===b.target.commit);
 const ts=new Map(b.trees.map(t=>[t.path,t])),bs=new Map(b.blobs_from_retained_capture.map(x=>[x.path,x])),os=new Map(b.provenance.tree_api_originals.map(x=>[x.path,h.losslessJSON(x.content)]));
 const fs=new Map(capture.files.map(f=>[f.path,f])),cs=new Map(co.files.map(f=>[f.filename,f])),ut=new Set([""]),ub=new Set(),bound=new Map();
 ck("unique-paths",ts.size===13&&bs.size===48&&os.size===13);
 for(const t of b.trees){
  const o=os.get(t.path),x=h.unb64(t.body_base64);
  ck("tree-api:"+t.path,o?.sha===t.sha&&o.truncated===false&&same(o.tree,t.entries));
  ck("tree-whole:"+t.path,x.length===t.bytes&&hash(x)===t.sha256&&git("tree",x)===t.sha);
  const es=[...t.entries].sort((a,b)=>cmp(enc(a.path+(a.type==="tree"?"/":"")),enc(b.path+(b.type==="tree"?"/":""))));
  const y=joinBytes(es.map(e=>joinBytes([enc(e.mode.replace(/^0/,"")+" "+e.path+"\0"),h.unhex(e.sha)])));
  ck("tree-wire:"+t.path,cmp(x,y)===0);
  for(const e of es){
   const p=t.path?t.path+"/"+e.path:e.path;
   ck("entry:"+p,!e.path.includes("/")&&!e.path.includes("\0")&&![".","..",""].includes(e.path)&&/^[0-9a-f]{40}$/.test(e.sha)&&["tree","blob"].includes(e.type));
   if(e.type==="tree"&&ts.has(p)){ck("tree-join:"+p,ts.get(p).sha===e.sha&&e.mode==="040000");ut.add(p);}
   else if(e.type==="blob"&&bs.has(p)){const f=bs.get(p);ck("blob-join:"+p,f.expected===e.sha&&f.mode===e.mode);ub.add(p);}
   else{const k=e.type+":"+e.sha,v=bound.get(k)||{type:e.type,sha:e.sha,paths:[]};v.paths.push(p);bound.set(k,v);}
  }
 }
 ck("all-reachable",ut.size===13&&ub.size===48&&ts.get("").sha===b.target.tree);
 for(const m of b.blobs_from_retained_capture){
  const f=fs.get(m.path),c=cs.get(m.path),x=enc(f?.content??"");
  ck("blob-whole:"+m.path,!!f&&x.length===m.bytes&&f.bytes===m.bytes&&hash(x)===m.sha256&&f.sha256===m.sha256&&git("blob",x)===m.expected&&m.expected===m.git_sha1);
  ck("blob-compare:"+m.path,!!c&&c.sha===m.expected&&c.status===m.status);
 }
 const norm=xs=>xs.map(x=>({type:x.type,sha:x.sha,paths:[...x.paths].sort()})).sort((a,b)=>(a.type+":"+a.sha).localeCompare(b.type+":"+b.sha));
 ck("boundary-exact",same(norm([...bound.values()]),norm(b.required_existing_objects)));
 ck("no-gitlinks",b.external_gitlinks.length===0);
 return {schema:"hepta.ndu.exact_git_transport_root_review.v1",complete:true,passed:checks.length,failed:0,checks,transported_objects:62,trees:13,retained_blobs:48,commit:1,existing_boundary:bound.size,source_only:true,host_import:null,host_fsck:null,host_checkout:null,notes:["Retained SHA-1 helper checked on a known Git object; host Git must independently verify identities and target closure.","Capture has a09 HEAD plus the recorded 48-file post-format overlay, not an already checked-out f607."]};
}
return {verify};
