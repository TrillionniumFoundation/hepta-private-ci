// The transport adapter is supplied by the caller. No credentials, logs or event bodies are retained.
// Call with the approved historical period and one row at a time, in order.
export async function collect({period,row,meta,eligible,get}){
if(!['nov','dec'].includes(period))throw Error('period')
let [dates,start,end]=period==='nov'?['2026-11-01..2026-11-30','2026-11-01T00:00:00Z','2026-12-01T00:00:00Z']:['2026-12-01..2026-12-27','2026-12-01T00:00:00Z','2026-12-28T00:00:00Z']
async function one(row){
let {order,repo,branch,repository_id}=row;
if(!meta[order-1].ok)return {order,state:'metadata'}
if(period==='dec'&&!eligible.includes(order))return {order,state:'excluded'}
let trials=[]
for(let n of [20,10,5]){
let rows=[],pages=[],total,ids=new Set(),reason=null
for(let page=1;page<=200/n;page++){
let url='https://api.github.com/repos/'+repo+'/actions/runs?event=push&branch='+encodeURIComponent(branch)+'&created='+dates+'&per_page='+n+'&page='+page,x;
try{let r=await get(url);if(!r.content){let e=JSON.stringify(r);reason=/size|large|limit|truncat|exceed|bytes/i.test(e)?'size':'transport';break}x=JSON.parse(r.content)}catch(err){reason=/truncat|end of JSON|size|large|limit|exceed|bytes/i.test(err.message)?'size':'transport';break}
if(!Number.isSafeInteger(x.total_count)||x.total_count<0||!Array.isArray(x.workflow_runs)){reason='shape';break}
if(page===1)total=x.total_count;
pages.push([page,x.total_count,x.workflow_runs.length])
if(x.total_count!==total||x.workflow_runs.length!==Math.min(n,total-(page-1)*n)){reason='pagination';break}
for(let r of x.workflow_runs){
if(!Number.isSafeInteger(r.id)||r.id<=0||ids.has(r.id)){reason='run_id';break}
ids.add(r.id);
if(String(r.repository?.id)!==repository_id||r.repository?.full_name!==repo||r.repository?.private!==false||r.head_branch!==branch||r.event!=='push'||!(r.created_at>=start&&r.created_at<end)){reason='scope';break}
rows.push([r.id,r.workflow_id,r.run_attempt,r.head_sha,r.created_at,r.updated_at,r.status,r.conclusion])
}
if(reason||rows.length===total)break
}
trials.push({n,pages,reason})
if(reason===null)return {order,state:'ok',trials,total,truncated:total>200,rows}
if(reason!=='size')break
}
return {order,state:'unknown',trials}
}
return one(row)
}
