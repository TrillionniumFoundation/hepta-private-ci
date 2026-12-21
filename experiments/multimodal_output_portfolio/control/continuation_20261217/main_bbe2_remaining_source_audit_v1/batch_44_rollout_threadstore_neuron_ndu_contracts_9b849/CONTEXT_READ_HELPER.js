function show(path,start,end){
 const src=load("b44_context_sources")[path]||load("b44_sources")[path];if(!src)throw Error("source absent");
 const lines=src.content.match(/[^\n]*\n|[^\n]+$/g)||[];if(start<1||end>lines.length||end<start)throw Error("range");
 const part=lines.slice(start-1,end).join(""),H=new Function(load("b34_hash_helper")+";return{pinText};")(),pin=H.pinText(part);
 const rows=load("b44_context_reads"),id="b44c"+String(rows.length+1).padStart(3,"0");
 rows.push({id,path,git_blob:src.git_blob,start_line:start,end_line:end,range_bytes:pin.bytes,range_sha256:pin.sha256,display_complete:false,pending:true,read_credit:0,new_full_path_credit:0});
 store("b44_context_reads",rows);text(rows.at(-1));text(lines.slice(start-1,end).map((x,i)=>(start+i)+": "+x.replace(/\n$/,"")).join("\n"));return id;
}
function ack(id){const r=load("b44_context_reads"),x=r.find(x=>x.id===id);if(!x||!x.pending)throw Error("not pending");x.pending=false;x.display_complete=true;x.read_credit=1;store("b44_context_reads",r);}