const sources=load("b62_sources"),reads=load("b62_reads"),notes=load("b62_notes");
for(const r of reads)if(r.complete_display_pending){r.complete_display_pending=false;r.display_complete=true;r.read_credit=1;}
const v=sources[path],rs=reads.filter(r=>r.path===path&&r.display_complete&&r.read_credit===1);
if(!v||notes.some(n=>n.path===path))throw Error("missing or duplicate semantic note "+path);
const cover=new Uint8Array(v.lines+1);for(const r of rs)for(let k=r.start_line;k<=r.end_line;k++)cover[k]++;
for(let k=1;k<=v.lines;k++)if(cover[k]!==1)throw Error("source coverage not exactly once "+path+":"+k);
const role=path.includes("/tests/")||path.endsWith("_tests.rs")?"test":"implementation";
notes.push({path,git_blob:v.git_blob,bytes:v.bytes,sha256:v.sha256,lines:v.lines,role,full_semantic_read:true,read_ids:rs.map(r=>r.id),...data,execution:0});
store("b62_reads",reads);store("b62_notes",notes);
