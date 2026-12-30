"""Aggregate replay, with optional code and original isolated-voice reruns."""
from pathlib import Path
import json,sys
if __package__:
    from . import pulse_word_eval as e
else:
    import pulse_word_eval as e

p,t=e.p,e.tests
need=p.need


def verify(first,manifest,full=False):
    record=e.source(first)
    root=Path(__file__).resolve().parent
    logic=json.loads((root/"pulse_word_code.json").read_bytes())
    audio=json.loads((root/"pulse_word_original.json").read_bytes())
    need(logic["pin"]==t.check_hia(manifest) and logic["programs"]==t.identity(),"V9")
    need(logic["digits"]["ternary"]==dict(valid=10,reject=233),"ternary")
    row=logic["row"]
    need(row["reference_reject"]=={"1":110,"2":5995,"3":215820}
         and row["vm_single_reject"]==row["vm_erasure_reject"]==110 and row["bare_silent"]==60
         and row["checked_whole_group_swap_silent"] and row["plain_swap_silent"],"symbolic tests")
    need(audio["source"]=={Path(f).name:e.pin(f) for f in
        (p.__file__,e.a.__file__,t.__file__,e.__file__)} and audio["old_decoder"]==e.AUDIO and
        audio["first"]==e.PIN and audio["old_trial"]==e.TRIAL,"program pin")
    need(set(audio["observations"])==set(e.rt.VOICES) and audio["unaltered_pcm_verified"]==78 and
         audio["distinct_carrier_waveforms"]==6 and audio["development"] and not audio["authorization"]
         and not any(audio[k] for k in ("perturbed_audio","stored_audio","device_actions")),"scope")
    packets=["".join(row) for row in record["packets"]]
    sent={check:[t.reference(x,check) for x in packets] for check in (False,True)}
    expected=e.evaluate(record,audio["observations"],packets,sent,False)
    need(expected==audio["counts"],"aggregate reconstruction")
    need(sum(v["plain_alias_position_pairs"] for v in expected.values())==1980,"alias positions")
    for v in expected.values():
        need(v["lexical"]["strict"]["carrier_hits"]==2 and not v["lexical"]["strict"]["aliases"],"lexicon")
        for u in v["protocols"].values():
            need(u["summary"]["row"]["correct"]==10 and u["summary"]["field"]["correct"]==60,"projection")
    if full:
        need(logic==t.run(manifest),"VM replay")
        need(audio==e.run(first),"unaltered voice replay")
    return dict(protocols=len(sent),voices=len(expected),first=e.PIN,full_original_replay=full,
                development=True,authorized=False)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2]),"--full" in sys.argv[3:]),sort_keys=True))
