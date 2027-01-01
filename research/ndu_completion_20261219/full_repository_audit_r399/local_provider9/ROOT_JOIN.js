function joinLocalProviderAudit(packetText,parentText,childText,pinText) {
  const packet=JSON.parse(packetText),parent=JSON.parse(parentText),child=JSON.parse(childText);
  const checks=[];const need=(value,label)=>{if(!value)throw new Error(label);checks.push(label);};
  const top=pinText(packetText);
  need(top.bytes===205821&&top.sha256==="d7b31d2e94acfffdc4d4dc1688ba4bfeaab527116d43623ed7e6e95ea60c5fee","complete original peer packet");
  need(packet.files.length===28&&new Set(packet.files.map(x=>x.filename)).size===28,"distinct original members");
  for(const f of packet.files){const p=pinText(f.content);need(p.bytes===f.bytes&&p.sha256===f.sha256,"member "+f.filename);}
  const get=name=>packet.files.find(x=>x.filename===name).content;
  const delta=JSON.parse(get("ORDERED_DELTA.json")),ledger=JSON.parse(get("FULL_TEXT_LEDGER.json"));
  const pp=pinText(parentText),cp=pinText(childText);
  need(pp.bytes===delta.parent.bytes&&pp.sha256===delta.parent.sha256,"original parent bytes");
  need(cp.bytes===delta.after.bytes&&cp.sha256===delta.after.sha256,"original child bytes");
  need(parent.length===1867&&child.length===1858&&delta.parent.accepted_by_root===2031,"fixed canonical counts");
  need(delta.canonical_ref==="85f378d4738b655294ff3b31647a2817ba87232c","fixed canonical tree");
  need(new Set(parent.map(x=>x.path)).size===parent.length&&new Set(child.map(x=>x.path)).size===child.length,"distinct canonical membership");
  const selected=new Map(delta.added_rows.map(x=>[x.path,x]));
  need(selected.size===9&&ledger.length===9&&new Set(ledger.map(x=>x.path)).size===9,"nine distinct newly read paths");
  for(const row of delta.added_rows){
    const original=parent.find(x=>x.path===row.path),note=ledger.find(x=>x.path===row.path);
    need(original!==undefined&&JSON.stringify(original)===JSON.stringify(row),"exact original row "+row.path);
    need(note.sha===row.sha&&note.size===row.size&&note.cargo_package_root===row.cargo_package_root,"ledger source identity "+row.path);
    const text=get("originals/"+row.path),p=pinText(text);
    need(p.bytes===row.size&&p.sha256===note.sha256,"complete source bytes "+row.path);
    const lines=text.split("\n").length-(text.endsWith("\n")?1:0);
    need(lines===note.line_count&&JSON.stringify(note.read_ranges)===JSON.stringify([[1,lines]])&&note.eof_read===true&&note.semantically_read===true,"full read coverage "+row.path);
  }
  const expected=parent.filter(x=>!selected.has(x.path));
  need(JSON.stringify(expected)===JSON.stringify(child),"all retained fields and order preserved");
  need(ledger.reduce((n,x)=>n+x.size,0)===57251&&ledger.reduce((n,x)=>n+x.line_count,0)===1597,"whole source totals");
  return {schema:"hepta.canonical-local-provider-root-join.v1",status:"PASS",checks,check_count:checks.length,
    canonical_ref:delta.canonical_ref,canonical_denominator:3898,prior_accepted:2031,
    added_complete_peer_reviews:9,accepted:2040,remaining:1858,support_credit:0,
    parent_remaining_blob:delta.parent.git_blob,remaining_blob:delta.after.git_blob,
    peer_packet_blob:"d527517d7f1fbfe1f603d5a7c8c82ee7ddff27ee",
    root_reviewed_all_nine_semantic_notes:true,
    current_main_full_coverage_claimed:false,new_native_calls:0,new_rust_tests:0,
    finding_status:{LP9_F1_source_fix_commit:"c8516b91aa27331518c7b8296664dc00f997b848",normal_test_fix_fmt:"UNRUN",
      separate_open_observations:["no-newline buffer growth","progress total u64 overflow","low-level duplicate success event"]}};
}
