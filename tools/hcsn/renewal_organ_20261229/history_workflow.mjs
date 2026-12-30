import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const utf=b=>{let a=[];for(let i=0;i<b.length;i+=12000)a.push(String.fromCharCode(...b.slice(i,i+12000)));return a.join('').replace(/[\x80-\xff]+/g,l=>decodeURIComponent([...l].map(x=>'%'+x.charCodeAt(0).toString(16)).join('')))};
function scanWorkflow(raw,oid){
 let data=checked(raw,oid),s=utf(data);
 need(data.length>0&&data.length<=512000&&!s.includes('\0'),'workflow bytes');
 let lines=s.split(/\r?\n/).filter(t=>!/^\s*(?:#.*)?$/.test(t));
 let content=lines.join('\n');
 let norms={
   declares_job:/^jobs\s*:/m,
   declares_trigger:/^['"]?on['"]?\s*:/m,
   manual_flag:/\bworkflow_dispatch\b/,
   runner_field:/^\s*runs-on\s*:/m,
   step_list:/^\s*steps\s*:/m,
   invokes_script:/^\s*(?:-\s*)?run\s*:/m,
   python_reference:/\bpython(?:3(?:\.\d+)?)?\s+/i,
   explicit_test_command:/\b(?:pytest|unittest|ctest)\b|cargo\s+test\b/,
   artifact_step:/\bactions\/(?:upload|download)-artifact\b/,
   numeric_check:/\b(?:math\.)?(?:isfinite|isclose|allclose|assert_allclose)\(/,
   cpu_arg:/--device(?:=|\s+)cpu\b|\btorch\.set_num_threads\b|\bOMP_NUM_THREADS\b/,
   accelerator_reference:/\b(cuda|mps|gpu|nvidia[-_]smi)\b/i,
   training_arg:/--(?:train|training|optimization|optimizer)[_-]?steps(?:=|\s+)[1-9][0-9]*/,
   zero_training_arg:/--(?:train|training|optimization|optimizer)[_-]?steps(?:=|\s+)0\b/,
   backward_expression:/\b(?:backward|autograd\.grad)\s*\(/,
   checkpoint_reference:/\bcheckpoint\b|\.(?:ckpt|safetensors|pt|pth)\b/i,
   hia_reference:/(?:^|[^a-z0-9])hia(?:$|[^a-z0-9])/i,
   theta_reference:/(?:^|[^a-z0-9])theta(?:$|[^a-z0-9])/i,
   pft_reference:/(?:^|[^a-z0-9])pft(?:$|[^a-z0-9])|parameter[_ -]field/i,
   hcsn_reference:/hcsn/i,
   self_edit_reference:/self[_ -](?:editing|edit|modify|modification)/i,
   direct_edit_reference:/(?:direct|weight)[_ -]edit/i
 };
 let flags=Object.entries(norms).filter(([k,v])=>v.test(content)).map(([k])=>k);
 return {flags,bytes:data.length,nonempty_lines:lines.length}
}
function auditWorkflows(map,read){
 let total=0,counts={},per={},lines=0,n=0;
 for(let [k,b]of Object.entries(map)){
   let r=scanWorkflow(read(b),b);
   n++;total+=r.bytes;lines+=r.nonempty_lines;
   for(let f of r.flags)counts[f]=(counts[f]||0)+1;
   per[k]=[r.bytes,r.nonempty_lines,r.flags]
 }
 return {n,total,lines,counts,per}
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(auditWorkflows(map,read))+'\n',{flag:'wx'});
