const plan=load("b62_plan"),sources=load("b62_sources"),reads=load("b62_reads");
for(const r of reads)if(r.complete_display_pending){r.complete_display_pending=false;r.display_complete=true;r.read_credit=1;}
for(const id of ids){
 const p=plan.find(r=>r.id===id);
 if(!p||reads.some(r=>r.id===id))throw Error("missing or duplicate range "+id);
 reads.push({...p,display_complete:false,complete_display_pending:true,read_credit:0});
 const lines=sources[p.path].content.match(/[^\n]*\n|[^\n]+$/g)??[];
 text({id:p.id,path:p.path,source_git_blob:p.source_git_blob,start:p.start_line,end:p.end_line});
 text(lines.slice(p.start_line-1,p.end_line).map((x,i)=>String(p.start_line+i)+": "+x.replace(/\n$/,"")).join("\n"));
}
store("b62_reads",reads);
