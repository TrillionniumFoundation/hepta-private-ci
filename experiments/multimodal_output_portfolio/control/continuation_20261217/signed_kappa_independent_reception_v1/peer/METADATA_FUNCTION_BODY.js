
const H = new Function(helper + "\nreturn {utf8, sha256, pinText};")();
let checks = 0;
function need(ok, label) { checks++; if (!ok) throw new Error(label); }
need(H.sha256(H.utf8("")) === "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "SHA256 empty standard vector");
need(H.sha256(H.utf8("abc")) === "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", "SHA256 abc standard vector");
need(H.pinText("").git_blob === "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "Git empty blob");
function applyUnified(before, patch, reverse) {
  need(before.endsWith("\n") && patch.endsWith("\n"), "complete LF terminated inputs");
  const old = before.split("\n"); old.pop();
  const ds = patch.split("\n"); ds.pop();
  need(ds[0].startsWith("--- ") && ds[1].startsWith("+++ "), "two complete diff headers");
  let cursor=0, k=2, out=[], hunks=0, additions=0, deletions=0;
  while(k<ds.length) {
    const m=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?:.*)$/.exec(ds[k++]);
    need(m!==null,"canonical unified hunk");
    const oldStart=Number(m[reverse?3:1]), oldCount=Number(m[reverse?4:2]??"1");
    const newStart=Number(m[reverse?1:3]), newCount=Number(m[reverse?2:4]??"1");
    const target=oldCount===0?oldStart:oldStart-1;
    need(target>=cursor && target<=old.length, "monotone exact hunk location");
    out.push(...old.slice(cursor,target)); cursor=target;
    need(out.length === (newCount===0?newStart:newStart-1), "new exact hunk location");
    let consumed=0, produced=0;
    while(k<ds.length && !ds[k].startsWith("@@ ")) {
      const line=ds[k++]; const c=line[0]; const body=line.slice(1);
      need(c===" "||c==="+"||c==="-","complete normal diff line");
      const mode=reverse?(c==="+"?"-":c==="-"?"+":c):c;
      if(mode!="+") {need(cursor<old.length && old[cursor]===body,"exact original line");cursor++;consumed++;}
      if(mode!="-") {out.push(body);produced++;}
      if(mode==="+")additions++;
      if(mode==="-")deletions++;
    }
    need(consumed===oldCount && produced===newCount,"exact hunk counts");
    hunks++;
  }
  out.push(...old.slice(cursor));
  return {text:out.join("\n")+"\n",hunks,additions,deletions};
}
const files=[];
for(const item of input.files) {
  const pin=H.pinText(item.text);
  need(pin.git_blob===item.git_blob,"normal retrieved Git identity "+item.name);
  if(item.bytes!==undefined)need(pin.bytes===item.bytes,"complete bytes "+item.name);
  if(item.sha256!==undefined)need(pin.sha256===item.sha256,"complete SHA "+item.name);
  files.push({name:item.name,...pin,lines:item.text.endsWith("\n")?item.text.split("\n").length-1:null,ascii:!/[\u0080-\uffff]/.test(item.text)});
}
const deltas=[];
for(const p of input.patches) {
  const forward=applyUnified(p.before,p.patch,false);
  const backward=applyUnified(p.after,p.patch,true);
  need(forward.text===p.after,"exact forward reconstruction "+p.name);
  need(backward.text===p.before,"exact reverse reconstruction "+p.name);
  deltas.push({name:p.name,hunks:forward.hunks,additions:forward.additions,deletions:forward.deletions,forward_complete_equal:true,reverse_complete_equal:true});
}
return {schema:"signed-observed-receiver-static-text-metadata.v1",normal:true,checks,files,deltas,scope:"only complete supplied text hashes, normal immutable Git identities, exact patch round trips; no import, AST, receiver/model/solver/codec execution or filesystem/ref/H action"};
