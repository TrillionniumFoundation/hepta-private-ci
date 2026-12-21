function verify(p,pinText,applyOne){
 let checks=0;const need=(v,s)=>{checks++;if(!v)throw Error(s);};
 for(const name of ["oldSource","source","oldTests","tests","patch","package"]){const pin=pinText(p[name]);for(const k of ["bytes","sha256","git_blob"])need(pin[k]===p.pins[name][k],name+" "+k);}
 const before='    requireRecord(host, "browser host");\n';
 const after='    // The local host port may be a class instance, unlike wire records.\n    if (host === null || typeof host !== "object" || Array.isArray(host)) {\n      throw new TypeError("browser host must be an object");\n    }\n';
 need(p.oldSource.split(before).length===2,"one old host gate");
 need(p.source.split(after).length===2,"one new host gate");
 need(p.source.replace(after,before)===p.oldSource,"complete production reverse");
 const section=(s,a,b)=>{const start=s.indexOf(a);const end=s.indexOf(b,start+a.length);if(start<0||end<start)throw Error("section range");return s.slice(start,end);};
 need(section(p.oldSource,"function requireRecord(","function boundedError(")===section(p.source,"function requireRecord(","function boundedError("),"wire plain-object helper unchanged");
 need(section(p.oldSource,"export class ParentFinalUseAuthority","export class BrowserAgentdService")===section(p.source,"export class ParentFinalUseAuthority","export class BrowserAgentdService"),"entire ParentFinalUseAuthority unchanged");
 const methodBlock=section(p.oldSource,'    for (const method of [\n','    if (!(channel instanceof AgentdBrowserChannel))');
 need(methodBlock.length>100&&p.source.includes(methodBlock),"all original seven method checks exact");
 need(p.source.includes("if (!(authority instanceof ParentFinalUseAuthority))"),"authority type check");
 need(p.source.slice(p.source.indexOf("  async run()"))===p.oldSource.slice(p.oldSource.indexOf("  async run()")),"complete dispatch/serve loop unchanged");
 const extra=p.helpers+p.first+p.second;
 need(p.tests.endsWith(extra),"complete new tests appended");
 const base=p.tests.slice(0,-extra.length);
 const imports='import { browserActionDigest } from "../src/action.js";\nimport { MemoryBrowserOperationJournal } from "../src/journal.js";\nimport { BrowserProfileHost } from "../src/runtime.js";\n\n';
 const constants='const D1 = "1".repeat(64);\nconst D2 = "2".repeat(64);\nconst D3 = "3".repeat(64);\nconst D5 = "5".repeat(64);\nconst W1 = "a".repeat(64);\n';
 need(base.replace(imports+constants,'const D1 = "1".repeat(64);\nconst W1 = "a".repeat(64);\n')===p.oldTests,"all three old test bodies byte-identical");
 const names=s=>[...s.matchAll(/^test\("([^"]+)"/gm)].map(x=>x[1]);
 need(names(p.oldTests).length===3&&names(p.tests).length===5,"three original plus two new");
 need(JSON.stringify(names(p.tests).slice(0,3))===JSON.stringify(names(p.oldTests)),"old ordered test names");
 need(JSON.parse(p.package).scripts.test==="node --test","original package gate");
 need(!extra.includes("setTimeout(")&&!extra.includes("setInterval("),"no sleeps/scheduled fixture controls");
 need(!extra.includes("SubprocessBrowserDriver")&&!extra.includes("FileBrowserOperationJournal")&&!extra.includes("fetch("),"new cases do not use actual worker/network/file journal");
 need(extra.includes("new BrowserProfileHost(")&&extra.includes("new MemoryBrowserOperationJournal()")&&extra.includes("new ParentFinalUseAuthority(channels.child)"),"real local components");
 need((extra.match(/channels\.close\(\);/g)||[]).length===2&&(extra.match(/if \(running\) await running;/g)||[]).length===2,"two finally closures");
 for(const d of p.deltas){need(applyOne(p[d.old],d.patch,false).text===p[d.current],"forward "+d.path);need(applyOne(p[d.current],d.patch,true).text===p[d.old],"reverse "+d.path);}
 return {schema:"f53-01-static-source-relation-v1",normal:true,checks,source:pinText(p.source),tests:pinText(p.tests),patch:pinText(p.patch),production_change:{hunks:1,added:4,deleted:1},tests_change:{hunks:2,added:303,deleted:0},original_tests:3,new_tests:2,root_execution_required:true,node_parse_import_or_test_execution:0,H_calls:0,worktree_or_ref_mutation:0,limits:"Pure string/JSON/hash/diff metadata, not JavaScript syntax or runtime verification. Author source review is not independent peer review."};
}