"""Bind the artifact-level reconstruction, live trace, previous source and formatted source."""
from iteration_review import HERE,STAGES,digest,check,read,validate


def run():
    prior=read(HERE/"observed.json")
    live=read(HERE/"iteration_live.json")
    validate(live,prior)
    audit=read(HERE/"iteration_audit.json")
    pos=0
    for g,(row,steps,actual) in enumerate(zip(audit,STAGES,live["cycles"],strict=True),1):
        pos+=len(steps)
        final=live["phases"][pos-1]
        check(g==row["generation"] and row["receipts"]==len(steps) and row["head"]==actual["head"]
              and row["host"]==final["witness"] and row["payload"]==final["payload"] and
              row["slots"]==len(steps)*512 and row["host_bytes"]==112*(2*len(steps)+2),"reconstruction")
    rust=read(HERE/"iteration_source.json")
    root=HERE.parents[1]/"codex-rs"
    for name,sha in rust["after"].items():
        check(digest((root/name).read_bytes())==sha,"formatted "+name)
    check(len(rust["after"])==7 and rust["after"].keys()==rust["before"].keys(),"scoped files")
    previous=read(HERE/"read_v2_source.json")["formatted"]["lib.rs"]
    original=(root/"hepta-agentd/src/lib.rs").read_text().splitlines(keepends=True)
    reduced="".join(s for s in original if s!="mod learning_owner;\n" and not s.startswith("pub use learning_owner::"))
    check(digest(reduced.encode())==previous,"existing export list")
    check("389 passed, 12 skipped" in rust["litestall1"]["summary"][-1] and
          "4 passed" in rust["litest1"]["summary"][-1],"Rust test runs")
    return rust["after"]["hepta-agentd/src/lib.rs"]


if __name__=="__main__":
    print(run())
