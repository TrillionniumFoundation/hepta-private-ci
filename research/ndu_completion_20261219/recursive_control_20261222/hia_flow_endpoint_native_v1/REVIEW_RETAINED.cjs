// Read-only retained-evidence verification; no H/native/model execution.
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const dir=__dirname,read=n=>fs.readFileSync(path.join(dir,n),"utf8");
const h=Function(read("HELPERS.js"))(),manifest=h.losslessJSON(read("DELIVERY.json"));
function checked(row){const s=read(row.path),b=Buffer.from(s,"utf8");if(b.length!==row.bytes||crypto.createHash("sha256").update(b).digest("hex")!==row.sha256)throw Error("pin "+row.path);return s;}
const actualText=manifest.actual.parts.map(checked).join("");
if(Buffer.byteLength(actualText)!==manifest.actual.bytes||crypto.createHash("sha256").update(actualText).digest("hex")!==manifest.actual.sha256)throw Error("whole actual pin");
checked(manifest.helpers);const source=h.losslessJSON(checked(manifest.source));
const verify=Function(checked(manifest.root_verifier)+";return verifyFlowActualRoot;")();
const result=verify(h.losslessJSON(actualText),source,h);
const recorded=h.losslessJSON(checked(manifest.root_review));
if(JSON.stringify(result)!==JSON.stringify(recorded))throw Error("retained review differs");
process.stdout.write(JSON.stringify({passed:result.passed,checks:result.checks,failures:result.failures,observed:result.observed,scope:result.scope},null,2)+"\n");
process.exitCode=result.passed?0:1;
