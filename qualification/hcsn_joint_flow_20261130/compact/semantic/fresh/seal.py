from pathlib import Path
import argparse,hashlib,json
p=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('original_coco_root',type=Path);ap.add_argument('semantic_state_dir',type=Path);opt=ap.parse_args()
old=opt.semantic_state_dir.resolve();root=opt.original_coco_root.resolve()
sha=lambda b:hashlib.sha256(b).hexdigest()
raw=(root/'working/captions.json').read_bytes(); obj=json.loads(raw)
ids=sorted((row['id'] for row in obj['images']),key=lambda i:hashlib.sha256(f'hcsn-coco-037661:{i}'.encode()).digest())
assert len(set(ids))==5000 and sha(raw)=='afe3b30e403dd7f228e2373023abbd60042a6e10ec6874d3652df034d289ebb9'
seed_cap={}
for a in obj['annotations']:
    i=a['image_id']; seed_cap[i]=min(a['id'],seed_cap.get(i,a['id']))
panels={'previous':ids[2304:3328],'cache_disjoint':ids[3328:3840],'novel_full':ids[3840:4864],'novel_half_fallback':ids[3840:4352]}
for name, roster in panels.items():
    eligible = roster[:512] if len(roster)==1024 else roster
    selected=sorted(eligible,key=lambda i:hashlib.sha256(f'hepta-view-1130:{i}'.encode()).digest())[:128]
    panels[name]={'ids':roster,'requests':selected,'supplied_caption_ids':[seed_cap[i] for i in selected]}
protocol={'frozen_semantic_files':{n:sha((old/n).read_bytes()) for n in ['semantic_state.npz','local_calibration_seal.json','local_rank.py','study.py']},'annotations_sha256':sha(raw),'selection':'Freeze official image and lowest annotation IDs before reading other caption text, encoded inputs or transfer measurements. One independently selected 128-of-first-512 installation per panel; original bilateral disjoint-radius policy, frozen representations, transformations, thresholds, amplitudes, channels, two evidence choices (separate calibration needed for fixed nonchosen evidence) and K. No new tuning. Original run uses its preselected strength, threshold, amplitude by method; secondary second evidence swaps evidence only with same original constants.','panels':panels,'primary':'novel_full never previously part of the parent captions panels; cache_disjoint as independently rerun second panel (prior separate wall-only architecture), fallback novel_half_fallback only if exact 1024 cannot be acquired but exact first512 can. Confirm original replay on previous set before interpreting new data.','metric':'image-to-text other-caption R@5 excluding supplied IDs; paired image bootstrap 10000, macro over three fixed seeds. Secondary supplied R@1, R@1 and R@10, reverse top-K FP32 exact candidate identity and unknown old image top1 changes. Report every shape, K and fixed evidence. No selection on new metrics.'}
(p/'seal.json').write_text(json.dumps(protocol,sort_keys=True,indent=2)+'\n')
print(sha((p/'seal.json').read_bytes()),panels['novel_full']['ids'][0],panels['cache_disjoint']['ids'][0])
