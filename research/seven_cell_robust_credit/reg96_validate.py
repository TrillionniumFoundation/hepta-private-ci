"""Run on each peer before timed work. Confirm routes point to the intended binary profiles."""
from pathlib import Path
import json,sys
from lineage_source import check,digest,wire
import reg96_relay
import reg72_peer
import reg72_review


if __name__=="__main__":
    root=Path(__file__).resolve().parent
    check(reg72_peer.TEST.endswith("scored_sample_survives_restart"))
    programs=["codex_hepta_agentd-4fea2822e538115e","codex_hepta_agentd-0000000000000000"]
    packages=[]
    for version,prog in enumerate(programs):
        cfg=dict(routes={"AC":["actor","/srv/actor"],"B":["evaluator","/srv/evaluator"]},
                 program=prog,package="measure",label="case",ix=8,images=True,variant=version)
        desc=reg96_relay.route(cfg,"actor")[-1]
        check(desc.count(("blank41Check","template92Build")[version])==2)
        check("HEPTA_PUBLISHED_TEST_BLANKS=1" in desc and "HEPTA_PUBLISHED_TEST_PAIR=1" in desc)
        scorer=reg96_relay.route(cfg,"scorer")[-1]
        check(prog not in scorer and "HEPTA_PUBLISHED" not in scorer)
        packages.append(digest([desc,scorer]))
    sys.stdout.buffer.write(wire(dict(files={f.name:digest(f.read_text()) for f in sorted(root.glob("*.py"))},
                                      checks=packages)))
