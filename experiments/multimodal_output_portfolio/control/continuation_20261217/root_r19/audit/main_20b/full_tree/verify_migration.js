
function utf8(s){
 const a=[];for(const c of s){let v=c.codePointAt(0);if(v>=0xd800&&v<=0xdfff)v=0xfffd;
 if(v<0x80)a.push(v);else if(v<0x800)a.push(0xc0|(v>>6),0x80|(v&63));else if(v<0x10000)a.push(0xe0|(v>>12),0x80|((v>>6)&63),0x80|(v&63));else a.push(0xf0|(v>>18),0x80|((v>>12)&63),0x80|((v>>6)&63),0x80|(v&63));}
 return new Uint8Array(a);
}
function padded(a){const n=a.length,m=Math.ceil((n+9)/64)*64,b=new Uint8Array(m);b.set(a);b[n]=128;const hi=Math.floor(n/536870912),lo=(n*8)>>>0;for(let i=0;i<4;i++){b[m-8+i]=(hi>>>(24-8*i))&255;b[m-4+i]=(lo>>>(24-8*i))&255;}return b;}
function hexWords(a){return Array.from(a,v=>(v>>>0).toString(16).padStart(8,"0")).join("");}
function sha256(a){
 const b=padded(a),K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64),r=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<64;i++){const u=w[i-15],v=w[i-2];w[i]=(w[i-16]+(r(u,7)^r(u,18)^(u>>>3))+w[i-7]+(r(v,17)^r(v,19)^(v>>>10)))>>>0;}
  let [a,c,d,e,f,g,h,j]=H;
  for(let i=0;i<64;i++){const t1=(j+(r(f,6)^r(f,11)^r(f,25))+((f&g)^((~f)&h))+K[i]+w[i])>>>0,t2=((r(a,2)^r(a,13)^r(a,22))+((a&c)^(a&d)^(c&d)))>>>0;j=h;h=g;g=f;f=(e+t1)>>>0;e=d;d=c;c=a;a=(t1+t2)>>>0;}
  const v=[a,c,d,e,f,g,h,j];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function sha1(a){
 const b=padded(a),H=new Uint32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]),w=new Uint32Array(80),rol=(x,n)=>(x<<n)|(x>>>(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);
  let [a,c,d,e,f]=H;
  for(let i=0;i<80;i++){let fn,k;if(i<20){fn=(c&d)|((~c)&e);k=0x5a827999;}else if(i<40){fn=c^d^e;k=0x6ed9eba1;}else if(i<60){fn=(c&d)|(c&e)|(d&e);k=0x8f1bbcdc;}else{fn=c^d^e;k=0xca62c1d6;}const t=(rol(a,5)+fn+f+k+w[i])>>>0;f=e;e=d;d=rol(c,30);c=a;a=t;}
  const v=[a,c,d,e,f];for(let i=0;i<5;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function pinText(s){const b=utf8(s),pre=utf8("blob "+b.length+"\0"),obj=new Uint8Array(pre.length+b.length);obj.set(pre);obj.set(b,pre.length);return{bytes:b.length,sha256:sha256(b),git_blob:sha1(obj)};}

function treeIdentity(tree, I) {
  if(tree.truncated===true || !Array.isArray(tree.tree)) throw Error("not a complete shallow tree");
  const paths=new Set(),chunks=[];let total=0;
  for(const e of tree.tree){
    if(typeof e.path!=="string"||e.path.includes("/")||e.path.includes("\0")||paths.has(e.path))throw Error("invalid shallow tree basename");paths.add(e.path);
    if(!/^[0-9a-f]{40}$/.test(e.sha)||!["blob","tree","commit"].includes(e.type))throw Error("invalid tree entry");
    if(e.type==="tree"&&e.mode!=="040000"||e.type==="commit"&&e.mode!=="160000"||e.type==="blob"&&!["100644","100755","120000"].includes(e.mode))throw Error("tree mode/type mismatch");
    const prefix=I.utf8(e.mode.replace(/^0+/,"")+" "+e.path+"\0"),oid=new Uint8Array(20);for(let i=0;i<20;i++)oid[i]=parseInt(e.sha.slice(2*i,2*i+2),16);
    chunks.push(prefix,oid);total+=prefix.length+20;
  }
  const header=I.utf8("tree "+total+"\0"),whole=new Uint8Array(header.length+total);whole.set(header);let offset=header.length;
  for(const c of chunks){whole.set(c,offset);offset+=c.length;}
  const sha=I.sha1(whole);if(sha!==tree.sha)throw Error("actual Git tree identity mismatch "+tree.sha+" != "+sha);
  return {sha,entries:tree.tree.length,serialized_bytes:total,unique_basenames:true,complete:true};
}
function verifyAuditMigration(treeProof, diff, migration, formalIndexText) {
 let assertions=0;const need=(v,s)=>{assertions++;if(!v)throw Error(s)};
 const I={utf8,sha1},formal=JSON.parse(formalIndexText);
 need(pinText(formalIndexText).git_blob===migration.formal_index.git_blob,"formal index actual blob");
 need(formal.current_reviewed_path_count===3343&&formal.current_reviewed_files.length===3343,"formal count3343");
 const trees=new Map();
 for(const t of treeProof.trees){need(!trees.has(t.sha),"unique tree");treeIdentity({sha:t.sha,tree:t.tree,truncated:false},I);trees.set(t.sha,t);}
 need(trees.size===treeProof.tree_count,"tree proof count");
 const get=sha=>{const t=trees.get(sha);need(!!t,"all traversed tree objects provided "+sha);return t;};
 const leaf=e=>e?({type:e.type,mode:e.mode,sha:e.sha,...(e.size===undefined?{}:{bytes:e.size})}):null;
 const changed=[],cuts=[],expanded=[];
 function walk(path,b,a){
  if(b&&a&&b.type===a.type&&b.mode===a.mode&&b.sha===a.sha){if(b.type==="tree")cuts.push({path,sha:b.sha,mode:b.mode});return;}
  const bt=b&&b.type==="tree",at=a&&a.type==="tree";
  if(!bt&&!at){changed.push({path,status:!b?"added":!a?"deleted":"modified",before:b,after:a});return;}
  expanded.push({path,before_tree:bt?b.sha:null,after_tree:at?a.sha:null});
  if(bt&&!at&&a)changed.push({path,status:"added",before:null,after:a});
  if(at&&!bt&&b)changed.push({path,status:"deleted",before:b,after:null});
  const bm=new Map(bt?get(b.sha).tree.map(e=>[e.path,e]):[]),am=new Map(at?get(a.sha).tree.map(e=>[e.path,e]):[]);
  for(const name of [...new Set([...bm.keys(),...am.keys()])].sort())walk(path?path+"/"+name:name,leaf(bm.get(name)),leaf(am.get(name)));
 }
 walk("",{type:"tree",mode:"040000",sha:diff.base_tree},{type:"tree",mode:"040000",sha:diff.target_tree});
 const normal=v=>{if(Array.isArray(v))return v.map(normal);if(v&&typeof v==="object")return Object.fromEntries(Object.keys(v).sort().map(k=>[k,normal(v[k])]));return v;};
 const equal=(a,b)=>JSON.stringify(normal(a))===JSON.stringify(normal(b));
 const projectChange=c=>({path:c.path,status:c.status,before:c.before,after:c.after});
 const sortRows=rows=>rows.slice().sort((a,b)=>a.path.localeCompare(b.path));
 need(equal(sortRows(changed),sortRows(diff.changes.map(projectChange))),"complete independently reconstructed leaf diff");
 need(equal(sortRows(cuts),sortRows(diff.identical_subtrees)),"identical complete Merkle cuts");
 need(equal(sortRows(expanded),sortRows(diff.expanded_pairs)),"every differing tree pair accounted");
 for(const k of ["added","modified","deleted"])need(changed.filter(x=>x.status===k).length===diff.counts[k],"exact diff count "+k);
 need(diff.counts.total_changed===changed.length,"complete change count");
 need(new Set(changed.map(x=>x.path)).size===changed.length,"actual inventory unique changed paths");
 function lookup(root,path){
  const names=path.split("/");need(names.every(p=>p&&p!=="."&&p!==".."),"ordinary indexed path");
  let sha=root;
  for(let i=0;i<names.length;i++){const t=get(sha),e=t.tree.find(x=>x.path===names[i]);need(!!e,"indexed path present "+path);
   if(i===names.length-1)return {exists:true,type:e.type,mode:e.mode,git_blob:e.sha,bytes:e.size??null,parent_tree:sha};
   need(e.type==="tree","indexed ancestor is tree");sha=e.sha;
  }
 }
 need(formal.source_tree===diff.base_tree&&formal.source_commit===diff.base_commit,"formal original source bound");
 need(migration.rows.length===3343&&new Set(migration.rows.map(r=>r.path)).size===3343,"migration exact unique3343");
 const counts={same_path_blob_mode:0,same_path_blob_mode_changed:0,blob_changed:0,deleted:0,invalid_index:0};
 for(let i=0;i<migration.rows.length;i++){
  const r=migration.rows[i],f=formal.current_reviewed_files[i];need(r.index===i&&r.path===f.path&&r.declared_blob===f.git_blob&&r.declared_bytes===f.bytes&&(r.declared_mode??null)===(f.mode??null),"formal exact row "+i);
  const b=lookup(diff.base_tree,r.path),a=lookup(diff.target_tree,r.path);need(equal(b,r.base)&&equal(a,r.target),"actual two root path resolution "+i);
  need(b.type==="blob"&&b.git_blob===f.git_blob&&b.bytes===f.bytes&&(!f.mode||b.mode===f.mode),"formal baseline object correct "+i);
  const status=a.git_blob!==b.git_blob||a.type!==b.type?"blob_changed":a.mode!==b.mode?"same_path_blob_mode_changed":"same_path_blob_mode";
  need(r.migration_status===status,"migration status "+i);counts[status]++;
 }
 need(equal(counts,migration.counts),"migration counts actual");
 const actualChangedIndex=migration.rows.filter(r=>r.migration_status!=="same_path_blob_mode").map(r=>r.path).sort(),indexSet=new Set(migration.rows.map(r=>r.path)),diffChangedIndex=changed.filter(r=>indexSet.has(r.path)).map(r=>r.path).sort();
 need(equal(actualChangedIndex,diffChangedIndex),"independent path resolver and full diff agree on indexed drift");
 return {schema:"hepta.fixed-tree-migration-independent-verifier-result.v1",assertions_passed:assertions,tree_objects_recomputed:trees.size,complete_diff_counts:diff.counts,migration_counts:counts,formal_index_blob:migration.formal_index.git_blob,base_tree:diff.base_tree,target_tree:diff.target_tree,native_runs:0,H_calls:0,source_semantic_reads:0,new_formal_coverage:0};
}
