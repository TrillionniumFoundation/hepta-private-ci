"""Construct the analysis panel from the #7536 Allen recovery files (research root argument)."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract(root):
    src=root/"allen_drive"
    external=src/"external-sources.json"
    events=src/"exact-spikes.json"
    additional=root/"allen_endpoint/additional_sources.json"
    hashes={p.name:digest(p) for p in (external,events,additional)}
    assert hashes["exact-spikes.json"]=="61f719b19396704849dafe647d7fc35eb2ad649cca9b5e9b0d118974448f3aa2"
    meta=json.loads(external.read_text())
    native=json.loads(events.read_text())
    assert native["parent"]==hashes[external.name]
    assert meta["parent_manifest_sha256"]==hashes[additional.name]
    rows=[]
    skipped=[]
    more={r["donor"]:r for r in json.loads(additional.read_text())["records"]}
    for person in meta["records"]:
        donor=person["donor"]
        exact=native["people"][str(donor)]
        assert exact["nwb_sha256"]==person["nwb_sha256"]==more[donor]["nwb_sha256"]
        arc=src/"working/external"/f"{donor}-{person['specimen']}.npz"
        assert digest(arc)==person["data_sha256"]
        parent=root/"allen_endpoint/working/additional"/arc.name
        assert digest(parent)==more[donor]["compressed_sha256"]==person["source_current_sha256"]
        supplement={s["sweep"]:s for s in more[donor]["sweeps"]}
        with np.load(arc) as data,np.load(parent) as source_current:
            for i,sw in enumerate(person["sweeps"]):
                if sw["stimulus"]!="Long Square":
                    continue
                seq=sw["sweep"]
                t=np.array(exact["events"][str(seq)],dtype=float)
                counts=data[f"n{i}"]
                assert np.array_equal(np.bincount(np.floor(t/.005+1e-10).astype(int),minlength=len(counts)),counts)
                current=data[f"i{i}"]
                assert np.array_equal(current,source_current[f"current{i}"])
                assert np.array_equal(counts,source_current[f"counts{i}"])
                amp=supplement[seq]["amplitude_pA"]
                positive=current>.8*amp
                positive[:100]=False
                blocks=np.flatnonzero(np.diff(np.r_[False,positive,False])).reshape(-1,2)
                if len(blocks)==0:
                    skipped.append([donor,seq,"no sustained pulse"])
                    continue
                start,stop=max(blocks,key=lambda r:r[1]-r[0])
                inner=current[start+1:stop-1]
                if stop-start<100 or not len(inner) or abs(inner-amp).max()>.02*amp:
                    skipped.append([donor,seq,"length or flatness"])
                    continue
                onset=start*.005
                selected=t[(t>=onset)&(t<=onset+.5)]-onset
                rows.append(dict(donor=donor,specimen=person["specimen"],sweep=seq,
                                 nwb_file_id=person["nwb_file_id"],nwb_sha256=person["nwb_sha256"],
                                 onset=onset,horizon=.5,current_pA=amp,sample_rate=sw["sample_rate"],
                                 spikes=selected.tolist()))
    return dict(inputs_sha256=hashes,skipped=skipped,rows=rows)


if __name__=="__main__":
    result=extract(Path(sys.argv[1]))
    Path(__file__).with_name("allen_panel.json").write_text(json.dumps(result,separators=(",",":"))+"\n")
    print(len(result["rows"]),len({r["donor"] for r in result["rows"]}),
          sum(len(r["spikes"]) for r in result["rows"]),len(result["skipped"]))
