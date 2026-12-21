function checkSource(row,content,pinText){
 let checks=0;function check(v,m){checks++;if(!v)throw Error(row.path+": "+m);}
 const p=pinText(content);check(p.git_blob===row.git_blob,"Git");check(p.bytes===row.bytes,"bytes");check(p.sha256===row.sha256,"SHA256");
 const lines=content.match(/[^\n]*\n|[^\n]+$/g)||[];check(lines.length===row.lines,"EOF");
 const legacyScopes=["B41_full_semantic_source_read_fixed9b849_pending_ROOT","B42_full_semantic_source_read_fixed9b849_pending_ROOT"];
 check(row.semantic_read_complete===true||(row.status==="added"&&legacyScopes.includes(row.scope)),"team semantic statement");
 check(typeof row.semantic_summary_zh==="string"&&row.semantic_summary_zh.length>0,"semantic note");
 check(row.read_ids.length===row.read_ranges.length,"id count");
 let next=1;const ranges=[];
 for(let k=0;k<row.read_ranges.length;k++){const range=row.read_ranges[k];check(Array.isArray(range)&&range.length===2,"range shape");const [a,b]=range;check(Number.isInteger(a)&&Number.isInteger(b)&&a===next&&b>=a&&b<=lines.length,"continuous range");const t=lines.slice(a-1,b).join("");const z=pinText(t);ranges.push({id:row.read_ids[k],start:a,end:b,bytes:z.bytes,sha256:z.sha256});next=b+1;}
 check(next===lines.length+1,"full range");return {path:row.path,...p,lines:lines.length,ranges,checks,root_byte_range_verified:true,semantic_reader:"delegated audit agent"};
}