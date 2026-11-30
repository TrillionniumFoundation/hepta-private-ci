import { readFileSync } from "node:fs";
import { auditOriginals } from "./audit_originals.mjs";
if(process.argv.length!==4)throw new Error("usage: node run_node.mjs CURRENT.safetensors PARENT.safetensors");
const cpu=process.cpuUsage(),start=process.hrtime.bigint();
const current=new Uint8Array(readFileSync(process.argv[2])),parent=new Uint8Array(readFileSync(process.argv[3]));
const result=auditOriginals(current,parent),elapsed=process.cpuUsage(cpu);
result.measurement={wall_seconds:Number(process.hrtime.bigint()-start)/1e9,
 cpu_seconds:(elapsed.user+elapsed.system)/1e6,scope:"two input reads, complete identity checks and exact parameter diagnostics"};
process.stdout.write(JSON.stringify(result,null,2)+"\n");
