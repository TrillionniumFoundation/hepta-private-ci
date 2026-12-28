"""Insert process-clock marks at the same source boundaries in both candidates."""
from pathlib import Path
from lineage_source import check

LABELS=("files","connect","migrate","insert","explicit_acquire","quick","foreign_keys",
        "ledger","dispatch","schema_read","schema_digest","owner","rows_scopes","facts",
        "heads_validity","citation","receipts_pointers","fact_digest","projection",
        "registry","leases","compact")


def splice(text,markers,first):
    pos=0
    for i,s in enumerate(markers,first):
        check(text.count(s)==1)
        p=text.index(s)
        check(p>pos)
        indent=" "*(len(s)-len(s.lstrip()))
        insert=indent+"crate::probe::mark(&mut stamp, "+str(i)+");\n"
        text=text[:p]+insert+text[p:]
        pos=p+len(insert)
    return text


def prepare(tree,here):
    src=tree/"src"
    with (src/"lib.rs").open("a") as f:
        f.write("\npub mod probe;\n")
    (src/"probe.rs").write_bytes((here/"reg87_probe.rs").read_bytes())
    target=src/"cognitive_store.rs"
    raw=target.read_text()
    left=raw.index("    pub async fn open(layout:")
    right=raw.index("        Ok(Self {",left)
    init=raw[left:right]
    init=init.replace("        let root =", "        let mut stamp = crate::probe::cpu();\n        let root =",1)
    init=splice(init,["        let pool = sqlite_config","        MIGRATOR.run(&pool)",
                      "        #[cfg(not(unix))]","        verify_store(&pool,"],0)
    raw=raw[:left]+init+raw[right:]
    left=raw.index("async fn verify_store(")
    right=raw.index("    Ok(())",left)
    audit=raw[left:right]
    audit=audit.replace(" {\n"," {\n    let mut stamp = crate::probe::cpu();\n",1)
    mark=["let quick_check =","let foreign_key_errors =","verify_migration_ledger(",
          "let dispatch_claim_objects:","let mut schema_oracle_parts =",
          "for ((name, expected_type), object)","let row = sqlx::query(",
          "let foreign_owned_rows:","let incomplete_fact_sets:","let unbound_heads:",
          "let mismatched_citation_scope:","let incomplete_projection_receipts:",
          "verify_revision_fact_digests(","verify_current_projection_contents(",
          "crate::logical_turn_registry::","crate::local_lease_outbox::","crate::local_compact_executor::"]
    check(len(mark)+5==len(LABELS))
    audit=splice(audit,["    "+s for s in mark],4)
    audit+="    crate::probe::mark(&mut stamp, 21);\n"
    target.write_text(raw[:left]+audit+raw[right:])
