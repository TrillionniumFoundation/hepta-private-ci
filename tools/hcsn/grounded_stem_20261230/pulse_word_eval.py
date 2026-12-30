"""Original synthetic isolated words only. No altered signals, no files holding audio or playback."""
from pathlib import Path
from hashlib import sha256
import json,sys,subprocess
from tools.hcsn.grounded_stem_20261230 import receipt_trial as rt
if __package__:
    from . import pulse_word as p,pulse_word_audio as a,pulse_word_tests as tests
else:
    import pulse_word as p,pulse_word_audio as a,pulse_word_tests as tests

PIN="d04a513fe2f4d3d096410995808e4510387dd2a42f7f98762795e4c7468276fe"
AUDIO="aaec808a85328b24cc72ffad39f70c20d023ca62249adb428f32fc359c244050"
TRIAL="6809fc2fe67549b7c1d2eac26afc275e4d089af271d8ec72fd501c03e1a72c1f"
need=p.need
words=rt.DIGITS+rt.NEG+rt.OTHER


def pin(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def source(path):
    need(pin(path)==PIN and pin(rt.__file__)==TRIAL and pin(a.base.__file__)==AUDIO,"frozen source")
    rec=json.loads(path.read_bytes())
    need(len(rec["packets"])==10 and rt.SHAPE==p.SHAPE,"framing")
    need(all(tuple(map(len,r))==p.SHAPE for r in rec["packets"]),"packet")
    need(tuple(rt.VOICES)==("awb","kal","kal16") and len(words)==26,"vocabulary")
    return rec


def replay(voice,original):
    plain=[]
    strict=[]
    margins=[]
    sample_count=[]
    raw=[]
    try:
        for i,word in enumerate(words):
            pcm=rt.speak(word,voice)
            need(sha256(pcm).hexdigest()==original["pcm_sha256"][i],"PCM generation drift")
            label,margin=a.base.recognize(pcm)
            raw.append("?" if label is None else str(label))
            plain.append(a.plain(pcm))
            strict.append(a.symbol(pcm))
            need(plain[-1]==(raw[-1] if raw[-1] in "14" else "?") and
                 strict[-1]==a.decision(label,margin),"API mismatch")
            margins.append(int(margin*1000000))
            sample_count.append(len(pcm)//2)
    finally:
        rt.speak.cache_clear()
    need("".join(raw)==original["symbols"],"first readback")
    return dict(plain="".join(plain),strict="".join(strict),margin_ppm=margins,samples=sample_count)


def evaluate(record,voices,packets,emissions,physical):
    groups={}
    for voice,obs in voices.items():
        old=record["audio"][voice]
        base=obs["plain"]
        strict=obs["strict"]
        need(base=="".join(x if x in "14" else "?" for x in old["symbols"]),"binary projection")
        need(len(strict)==len(obs["samples"])==len(obs["margin_ppm"])==26,"whole vocabulary")
        for i,token in enumerate(base):
            if token=="?":
                need(strict[i]=="?","accept after reject")
            else:
                required=p.THRESHOLDS[int(token)]
                need(strict[i]==(token if obs["margin_ppm"][i]>=required else "?"),"host threshold")
        counts={}
        for label,look in (("plain",base),("strict",strict)):
            aliases={word:look[i] for i,word in enumerate(words) if i not in (1,4) and look[i]!="?"}
            counts[label]=dict(aliases=aliases,other_digits=sum(look[i]!="?" for i in range(10) if i not in (1,4)),
                familiar=sum(x!="?" for x in look[10:18]),additional=sum(x!="?" for x in look[18:]),
                carrier_hits=sum(look[i]==str(i) for i in (1,4)))
        raw_samples=sum(obs["samples"][int(x)] for row in packets for x in row)
        protocols={}
        for check,sent in emissions.items():
            heard=["".join(strict[int(ch)] for ch in row) for row in sent]
            decode=p.read if physical else tests.inverse
            results=[decode(x,21,check) for x in heard]
            wrong=sum(y is not None and x!=y for x,y in zip(packets,results,strict=True))
            rejected=results.count(None)
            rows=[p.fields(row) if row is not None else ["?"*n for n in p.SHAPE] for row in results]
            compared=rt.summary(record["packets"],rows)
            need(compared["row"]==dict(correct=10-wrong-rejected,wrong=wrong,reject=rejected),"comparison")
            samples=(21+int(check))*(3*obs["samples"][1]+2*obs["samples"][4])
            need(samples*10==sum(obs["samples"][int(x)] for row in sent for x in row),"duration")
            protocols["checked" if check else "bare"]=dict(summary=compared,samples_per_row=samples,
                consistent_symbol_count=sum(x==y for a0,b0 in zip(sent,heard,strict=True)
                                            for x,y in zip(a0,b0,strict=True)))
        # Symbolic substitutions only, never edit the original PCM. Same observed symbol survives every check.
        same=0
        for word,token in counts["plain"]["aliases"].items():
            i=words.index(word)
            seq=emissions[True][0]
            pos=seq.index(token)
            x=seq[:pos]+base[i]+seq[pos+1:]
            y=seq[:pos]+strict[i]+seq[pos+1:]
            need(decode(x,21,True)==packets[0],"plain alias demonstration")
            need(decode(y,21,True) is None,"gated alias")
            same+=sum(line.count(token) for line in emissions[True])
        groups[voice]=dict(lexical=counts,legacy_rows=old["summary"]["row"],raw_samples_10=raw_samples,
            protocols=protocols,plain_alias_position_pairs=same)
    return groups


def run(initial):
    record=source(initial)
    packets=["".join(row) for row in record["packets"]]
    codes={checked:[p.emit(row,checked) for row in packets] for checked in (False,True)}
    need(all(group==[tests.reference(row,k) for row in packets] for k,group in codes.items()),"encoder")
    observations={voice:replay(voice,record["audio"][voice]) for voice in rt.VOICES}
    need(len(set(x for r in record["audio"].values() for x in r["pcm_sha256"]))==78,"distinct PCM")
    protocols=evaluate(record,observations,packets,codes,True)
    return dict(schema="pulse.word.audio.v1",first=PIN,old_decoder=AUDIO,old_trial=TRIAL,
        source={Path(f).name:pin(f) for f in (p.__file__,a.__file__,tests.__file__,__file__)},
        rate=16000,observations=observations,counts=protocols,words_per_voice=len(words),
        unaltered_pcm_verified=78,distinct_carrier_waveforms=6,emitted_packet_calls=20,
        full_vm_packet_reads=60,training=False,development=True,authorization=False,
        device_actions=0,perturbed_audio=0,stored_audio=0,
        numpy=a.base.np.__version__,ffmpeg=subprocess.check_output(["ffmpeg","-version"]).decode().splitlines()[0])


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
