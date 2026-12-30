import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const utf=b=>{let a=[];for(let i=0;i<b.length;i+=12000)a.push(String.fromCharCode(...b.slice(i,i+12000)));return a.join('').replace(/[\x80-\xff]+/g,l=>decodeURIComponent([...l].map(x=>'%'+x.charCodeAt(0).toString(16)).join('')))};
function projectClock(oid,bytes){
 need(oid==='8b50b4d29fad08339e19d456283e6d92058791c8'&&bytes.length===3937265,'record');
 const d=JSON.parse(utf(bytes)),p=d.profiles,c=d.isolated;
 const dist=(a,b)=>{need(a.length===b.length,'length');let m=0;
    for(let i=0;i<a.length;i++){const t=Array.isArray(a[i])?dist(a[i],b[i]):Math.abs(a[i]-b[i]);need(Number.isFinite(t),'finite');m=Math.max(m,t)}
    return m};
 const summary=p.map((r,j)=>{
   let n=[12,1000,5000][j];need(n===r.profile.steps&&r.times.length===n+1&&r.absolute_states.length===n+1&&r.coordinate_states.length===n+1,'steps');
   need(r.times.every((x,i)=>Math.abs(x-i/50)<1e-10),'clock');
   const delta=dist(r.absolute_states,r.reference_absolute_states);
   need(delta===r.state_reference_max_error&&delta<2e-5,'archived state');
   let derivative=null;
   if(r.gradient){
      const g=r.gradient;
      derivative={adjoint_vs_forward:dist(g.reverse,g.forward),adjoint_vs_fd:dist(g.reverse,g.finite_difference)};
      need(g.reverse.every((x,i)=>Math.abs(x-g.finite_difference[i])<=g.allowed_error_per_coordinate[i]),'perturbation');
   }
   const rc=r.raw_control.rejected;
   return {duration:n/50,steps:n,delta,derivative,rejected_trial:rc?[rc.step,rc.stage,rc.accepted_time,Math.min(...rc.rejected_margins)]:null};
 });
 let iso=dist(c.absolute_samples,c.raw_samples_at_intrinsic_times);
 need(iso===c.same_intrinsic_time_state_max_error,'isolated');
 return {R:13096,git:oid,bytes:bytes.length,summary,single:{points:c.absolute_samples.length,max_dist:iso,intrinsic_delta:Math.abs(c.intrinsic_period-c.raw_return_times[0]),clock_period:c.clock_period,raw_period:c.raw_return_times[0]},coordinates:p.map(r=>r.coordinate_states.map(t=>[t[0],t[3]]))};
}
const [cache,target]=process.argv.slice(2),oid='8b50b4d29fad08339e19d456283e6d92058791c8';
const p=join(cache,oid),st=lstatSync(p);need(st.isFile()&&!st.isSymbolicLink()&&st.size===3937265,'file');
const body=checked(readFileSync(p).toString('base64'),oid);
writeFileSync(target,JSON.stringify(projectClock(oid,body))+'\n',{flag:'wx'});
