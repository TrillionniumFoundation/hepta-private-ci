"""Freeze captures and frame identities from publisher metadata, before images."""
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs')
EXCLUDED_THIRD_PARTY = ['dog-agility','breakdance','drift-chicane','drift-turn',
    'drift-straight','motocross-bumps','motocross-jump','parkour']
TEXT_SHA = {'train.txt':'5040d10f0a11b65745d90a6bebc0467ce706690f61c6dacc5a05dbc1acfd045d',
    'val.txt':'faf846ed80d5fd5f5aaede98abfc7de185b81f1a4d75b9465d5ac89c2d235e49',
    'README.md':'a99c97a7c801aae2722f18d503baaffaa073c4161138bccbc8d76429f9c0f0a7'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    helpers = Path(__file__).with_name('davis_zip_members.py')
    assert sha(helpers.read_bytes()) == 'd1f89fa44d54fd91f638acb4af34e52bef078ec286061fb6657747c4a34c0d09'
    api = runpy.run_path(str(helpers)); rows = api['inventory']()
    publisher = {}; text_root = ROOT/'davis-source-texts-20261229-v1'
    for name, digest in TEXT_SHA.items():
        raw = (text_root/name).read_bytes(); assert sha(raw) == digest
        if name == 'README.md':
            assert all(capture in raw.decode() for capture in EXCLUDED_THIRD_PARTY)
            continue
        frame_names=[]
        for line in raw.decode().splitlines():
            image, annotation = line.split()
            assert image.startswith('/JPEGImages/480p/') and image.endswith('.jpg')
            assert 'DAVIS'+image in rows
            frame_names.append('DAVIS'+image)
        assert len(frame_names)==len(set(frame_names))
        publisher[name] = dict(frames=len(frame_names), captures=sorted({Path(n).parent.name for n in frame_names}))
    train_set, test_set = publisher['train.txt']['captures'],publisher['val.txt']['captures']
    assert len(train_set)==30 and len(test_set)==20 and not set(train_set)&set(test_set)
    def rank(names):
        return sorted(set(names)-set(EXCLUDED_THIRD_PARTY), key=lambda n:(hashlib.sha256(f'hepta-davis-capture-v1:2971:{n}'.encode()).digest(),n))
    training, heldout = rank(train_set),rank(test_set)
    splits = dict(train=training[:4],validation=training[4:6],test=heldout[:2])
    assert len({n for v in splits.values() for n in v})==8
    captures={}
    for split, names in splits.items():
        for name in names:
            selected=[rows[f'DAVIS/JPEGImages/480p/{name}/{i:05d}.jpg'] for i in range(24)]
            ordered=sorted(selected,key=lambda row:row['local_header_offset'])
            gaps=[b['local_header_offset']-a['local_header_offset']-30-len(a['name'].encode())-a['compressed_bytes'] for a,b in zip(ordered,ordered[1:])]
            captures[name]=dict(split=split,frames=selected,frame_index_range=[0,23],
                compressed_bytes=sum(r['compressed_bytes'] for r in selected),
                archive_offsets_in_frame_order=[r['local_header_offset'] for r in selected]==sorted(r['local_header_offset'] for r in selected),
                neighboring_archive_gaps=gaps,all_next_local_offsets_within_64KiB_extra=all(0<=gap<=65535 for gap in gaps))
    plan=dict(schema='hepta.davis-consecutive-capture-source-plan.v1',status='fixed_metadata_only_no_image_fetched',
        url=api['URL'],etag=api['ETAG'],object_bytes=api['OBJECT_BYTES'],inventory_sha256=api['INVENTORY_SHA'],
        publisher_text_sha256=TEXT_SHA,publisher_splits=publisher,excluded_third_party_captures=EXCLUDED_THIRD_PARTY,
        license='CC-BY-NC-4.0 according to package Terms of Use and publisher dataset metadata; no commercial-use assertion',
        publisher_readme_credits_also_says_attribution4=True,
        selection_seed=2971,selection_rule='ascending SHA256 hepta-davis-capture-v1:2971:{capture}, then capture',
        splits=splits,frames_per_capture=24,captures=captures,total_selected_jpegs=192,
        total_compressed_member_bytes=sum(c['compressed_bytes'] for c in captures.values()),
        physical_fps_assumed=False,annotations_used=False,audio_requested=False,
        captures_disjoint=True,pixels_observed_for_selection=False,model_or_metric_execution=False,
        source_sha256=sha(Path(__file__).read_bytes()))
    out=ROOT/'davis-capture-plan-20261229-v1';out.mkdir(parents=True,exist_ok=False)
    path=out/'CAPTURE_PLAN.json';raw=api['canonical'](plan);path.write_bytes(raw)
    print(json.dumps(dict(path=str(path),bytes=len(raw),sha256=sha(raw),splits=splits,
        total_compressed_member_bytes=plan['total_compressed_member_bytes'],
        captures={n:{k:v for k,v in c.items() if k!='frames'} for n,c in captures.items()})),flush=True)


if __name__=='__main__':
    main()
