"""Fetch the pinned public text sources. Range probes of audio only by opt-in."""
from pathlib import Path
import sys,json,tempfile,os
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import meta_fetch as acq
def main(with_audio):
    os.umask(0o077)
    pins=json.loads((HERE/'meta_text_pins.json').read_bytes())
    target=Path(tempfile.mkdtemp(dir='/tmp',prefix='meta-public-replay-'))
    source=target/'source';source.mkdir()
    entries=acq.tree()
    acq.need(set(acq.names())==set(pins))
    for k,(n,digest)in pins.items():
        acq.need(n==entries[k]['size'])
    got=acq.text_files(source,entries)
    acq.need({k:[n,h]for k,n,h in got}==pins)
    if with_audio:
        import meta_range,meta_quality
        status=meta_range.audio(entries)
        quality=meta_quality.check(entries)
        (target/'audio_metadata.json').write_text(json.dumps(status,sort_keys=True,indent=2))
        (target/'audio_checks.json').write_text(json.dumps(quality,sort_keys=True,indent=2))
    print(target)
if __name__=='__main__':
    acq.need(sys.argv[1:]in (['--only-text'],['--text-and-range-probes']))
    main(sys.argv[1]=='--text-and-range-probes')
