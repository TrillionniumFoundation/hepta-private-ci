import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const utf=b=>{let a=[];for(let i=0;i<b.length;i+=12000)a.push(String.fromCharCode(...b.slice(i,i+12000)));return a.join('').replace(/[\x80-\xff]+/g,l=>decodeURIComponent([...l].map(x=>'%'+x.charCodeAt(0).toString(16)).join('')))};
function scanSource(raw,oid,kind){
 const bytes=checked(raw,oid);need(bytes.length<=2625000,'size limit');
 if(kind==='pdf'){
   let a=[];for(let i=0;i<bytes.length;i+=12000)a.push(String.fromCharCode(...bytes.subarray(i,i+12000)));
   let data=a.join(""),end=/startxref\s+(\d+)\s+%%EOF\s*$/.exec(data);
   need(/^%PDF-\d\.\d/.test(data)&&!!end,'PDF envelope');
   let offset=Number(end[1]);need(offset>0&&offset<bytes.length,'xref bounds');
   let part=data.slice(offset,offset+120);
   const xref=/^xref\b/.test(part)?'table':/^\d+\s+\d+\s+obj\b/.test(part)?'object':'other';
   return {kind,bytes:bytes.length,xref,page_markers:(data.match(/\/Type\s*\/Page\b/g)||[]).length}
 }
 let s=utf(bytes);need(!s.includes('\0'),'text fixture');
 let lines=s.split(/\r?\n/).filter(t=>!/^\s*(?:#.*)?$/.test(t));
 let content=lines.join('\n');
 let fields={
  py_def:/^\s*(?:async\s+)?def\s+\w+\s*\(/m,
  rust_def:/\bfn\s+\w+\s*\(/,
  optimizer_reference:/\b(?:optimizer|autograd|weight_decay|backward)\b/i,
  regression_or_inverse:/\b(?:ridge|lstsq|pinv|regression)\b/i,
  hia_reference:/\bhia\b/i,
  numerical_test:/\b(?:assert|isfinite|allclose|isclose)\b/,
  torch_reference:/\btorch\b/,
  accelerator_reference:/\b(?:cuda|gpu|mps)\b/i,
  dependency_pin:/\b[\w.-]+\s*==\s*[0-9]+/,
  dependency_list:/^\s*\[.*?dependencies.*?\]\s*$/mi
 };
 return {kind,bytes:bytes.length,lines:lines.length,flags:Object.keys(fields).filter(k=>fields[k].test(content))}
}
function sourceStudy(map,read){
 let rows={},counts={},kinds={},files=0,bytes=0;
 for(let [name,v]of Object.entries(map)){
    let [b,kind]=v,o=scanSource(read(b),b,kind);files++;bytes+=o.bytes;rows[name]=o;kinds[kind]=(kinds[kind]||0)+1;
    for(let k of o.flags||[])counts[k]=(counts[k]||0)+1
 }
 return {files,bytes,kinds,counts,rows}
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(sourceStudy(map,read))+'\n',{flag:'wx'});
