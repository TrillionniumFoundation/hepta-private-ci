import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const utf=b=>{let a=[];for(let i=0;i<b.length;i+=12000)a.push(String.fromCharCode(...b.slice(i,i+12000)));return a.join('').replace(/[\x80-\xff]+/g,l=>decodeURIComponent([...l].map(x=>'%'+x.charCodeAt(0).toString(16)).join('')))};
function sumProof(checks,proof,read){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(checks)))==='4fa37b9ec3ac3cd40d69824d11d4f60e92b799ffd10993c083c8344ba98875f4','checksum inventory');
 const index=new Map(),catalog=[];
 for(let [rank,[h,n]] of Object.entries(proof)){
   need(!index.has(h),'payload content reuse');
   index.set(h,Number(rank.slice(1)));
   catalog.push([Number(rank.slice(1)),h,n]);
 }
 catalog.sort((a,b)=>a[0]-b[0]);
 const row_data=[],verified=new Set(),unique=new Set();
 const stats={files:0,bytes:0,nonempty_lines:0,recognized_lines:0,gnu:0,bsd:0,bare:0,unrecognized_lines:0,internally_conflicting_files:0,files_with_matches:0,matched_references:0};
 for(let [key,b] of Object.entries(checks)){
   const raw=checked(read(b),b);
   need(raw.length<=2625000,'size');
   const lines=utf(raw).split(/\r?\n/);
   const targets=new Map(),matches=new Set();
   let parsed=0,unknown=0,bad=false;
   for(let line of lines){
      if(!line.trim())continue;
      stats.nonempty_lines++;
      let h,name;
      let g=/^([0-9a-f]{64}) [ *](.+)$/i.exec(line);
      let d=/^SHA256 \((.+)\) = ([0-9a-f]{64})$/i.exec(line);
      if(g){h=g[1];name=g[2];stats.gnu++}
      else if(d){h=d[2];name=d[1];stats.bsd++}
      else if(/^[0-9a-f]{64}$/i.test(line.trim())){h=line.trim();stats.bare++}
      else{unknown++;stats.unrecognized_lines++;continue}
      h=h.toLowerCase();parsed++;unique.add(h);stats.recognized_lines++;
      if(name){if(targets.has(name)&&targets.get(name)!==h)bad=true;targets.set(name,h)}
      if(index.has(h)){
        const i=index.get(h);
        verified.add(i);matches.add(i);stats.matched_references++;
      }
   }
   if(bad)stats.internally_conflicting_files++;
   if(matches.size)stats.files_with_matches++;
   row_data.push([Number(key.slice(1)),raw.length,parsed,unknown,+bad,[...matches].sort((a,b)=>a-b)]);
   stats.files++;stats.bytes+=raw.length;
 }
 const hit=catalog.filter(([i])=>verified.has(i));
 return {stats,reference_digests:unique.size,unique_matches:hit.length,matched_payload_bytes:hit.reduce((n,v)=>n+v[2],0),
       lookup_universe:catalog.length,lookup_bytes:catalog.reduce((n,v)=>n+v[2],0),catalog_sha256:digest(ascii(JSON.stringify(catalog))),
       row_schema:['C0','bytes','lines_parsed','unrecognized','same_name_distinct_digests','P1_matches'],row_data};
}
function compileProof(payloads,read){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(payloads)))==='02d5849abab95c99beece1bb49f1d38aca9051794fc567656ece06d664f0d643','payload inventory');
 const out={};
 for(let [tag,b] of Object.entries(payloads)){
   const bytes=checked(read(b),b);
   out[tag]=[digest(bytes),bytes.length];
 }
 return out;
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}
const [checks,payloads]=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(sumProof(checks,compileProof(payloads,read),read),null,2)+'\n',{flag:'wx'});
