// node history_cell_verify.mjs CACHE PREVIOUS LEDGER_JSON_ARRAY
// LEDGER_JSON_ARRAY contains only the sorted distinct historical blob IDs.
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {auditCell,emitPolicy,advance,verifyMetered} from './history_cell.mjs';
const [cache,file,ledger]=process.argv.slice(2);
const sha=x=>createHash('sha256').update(x).digest('hex');
const readGit=async oid=>{
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error("bad identity");
 const a=await readFile(join(cache,oid));
 if(createHash('sha1').update('blob '+a.length+'\0').update(a).digest('hex')!==oid)throw Error("bad object");
 return a;
};
let result=await auditCell(readGit,sha);
const src=emitPolicy(result.policy);
if(src!==await readFile(new URL("metered_policy.hepta",import.meta.url),"utf8"))throw Error("source differs");
let out={source_sha256:sha(src),audit:result,integer_grid:verifyMetered(result.policy,src,sha)};
if(file&&ledger){
 const previous=JSON.parse(await readFile(file,"utf8"));
 out={...out,...advance(JSON.parse(await readFile(ledger,"utf8")),previous,result.refs,sha)};
}
console.log(JSON.stringify(out,null,2));
