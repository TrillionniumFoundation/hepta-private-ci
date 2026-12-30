"""Read only this synthetic experiment's receipts. No device or GUI access."""
from pathlib import Path
import hashlib,json,statistics
R=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):return json.loads((R/name).read_bytes())
def timing(xs):
    return dict(n=len(xs),min_us=min(xs),median_us=statistics.median(xs),max_us=max(xs),sum_us=sum(xs))
def review():
    desktop=read('span_desktop.json');mobile=read('span_phone.json')
    build=read('span_build_receipt.json');link=read('span_platform.json');ref=read('span_reference.json')
    assert desktop['components']==ref
    assert mobile['matches_reference'] and mobile['uninstalled'] and mobile['permissions']==build['permissions']==0
    assert mobile['input']==ref['input_sha']==sha((R/'span_fixture.txt').read_bytes())
    assert mobile['program']==sha((R/'span_probe.py').read_bytes())
    assert mobile['native']==link['app_sha256']==build['sources']['android/libspan.so']
    assert mobile['adapter']==link['android_jni']==build['sources']['android/libspanjni.so']
    assert mobile['parameters']==link['weights']==build['sources']['span.bin']
    assert mobile['apk']==build['sha256'] and link['object_bytes']==link['official']['object']
    tech=desktop['tests'];app=mobile['readback']
    mask=[r for r in tech if r['control']in ('','different','unknown')]
    assert len(app)==len(mask)==12 and len(tech)==20
    for a,b in zip(mask,app,strict=True):
        assert (a['operation'],a['generation'],a['control'],a['receipt'])==(b['operation'],b['generation'],b['altered'],b['receipt_digest'])
        assert a['receipt']==sha(ref['expected'][str(a['generation'])].encode())
    assert len({r['frame']for r in app})>=3
    valid=[q['display']for q in mask if q['generation']>=0]
    assert valid==['Key | location unconfirmed','Key | drawer','Key | drawer','Key | location unconfirmed','Key | location unconfirmed']
    shots={}
    for op in ('init','select','undo'):
        f=R/('span_'+op+'.png')
        if f.exists():shots[op]=sha(f.read_bytes())
    return dict(physical_device=False,external_effects=False,live_screen_capture=False,
        desktop=dict(processes=len(tech),accepted=sum(z['generation']>=0 for z in tech),cold_jvm=timing([z['cold_us']for z in tech]),
                     distinct_frames=len({z['frame']for z in tech}),synthetic_png_sha256=shots),
        droidloom=dict(invocations=len(app),accepted=sum(z['generation']>=0 for z in app),
            observed_am_instrument=timing([z['micros']for z in app]),distinct_frames=len({z['frame']for z in app}),
            cleanup=mobile['uninstalled'],full_seconds=mobile['seconds']),
        first_party_only=True,steps=len(ref['sequence']),common_receipts=len(mask),kernel_negative_controls_per_accepted=5,display_sequence=valid)
if __name__=='__main__':print(json.dumps(review(),sort_keys=True))
