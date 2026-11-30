"""Execute the production seal and scoring barrier on isolated synthetic files."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from unittest.mock import patch
import numpy as np

class FirstArrayRead(RuntimeError):pass

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();src=a.source.resolve();sys.path.insert(0,str(src));import binding,fit,prepare_split
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
        root=Path(temp);work=root/'working';work.mkdir()
        for n in ('model.py','fit.py','binding.py','prepare_split.py','score.py','quotes.json'):
            shutil.copyfile(src/n,root/n)
        (root/'source.json').write_text(json.dumps({'vocab':8}))
        source=work/'cohort.npz';ids=np.arange(2816);own=np.repeat(ids,2)
        np.savez(source,images=np.arange(2816,dtype=np.int32)[:,None,None],captions=np.repeat(own[:,None],2,1),
                 owners=own,image_ids=ids,caption_ids=np.arange(len(own)))
        with patch.object(binding,'ROOT',root),patch.object(prepare_split,'ROOT',root):
            prepare_split.prepare();identity=binding.binding()
            with np.load(work/'train_dev.npz') as v:
                assert v['images'].shape[0]==2304 and v['owners'].max()==2303 and len(v['owners'])==4608
            prepare_split.prepare()
            folder=work/'price-17';folder.mkdir();w=folder/'selected.pt';w.write_bytes(b'synthetic frozen checkpoint')
            dh=binding.digest(w)
            def record(arm,seed):
                vals=(.4,.6,.6);c=[]
                for j,d in zip((64,128,256),vals):
                    m=[d/2,d,.85]
                    c.append(dict(step=j,weights_sha256=dh if j==128 else '0'*64,
                        dev=dict(image_to_text=m.copy(),text_to_image=m.copy(),text_to_image_caption_weighted=m.copy(),mean=m.copy())))
                return dict(arm=arm,seed=seed,batch=32,steps=256,curves=c,selected=128,binding=identity,selected_sha256=dh)
            base=record('price',17)
            def check(tag,modify):
                r=deepcopy(base);modify(r);(folder/'seal.json').write_text(json.dumps(r))
                try:binding.validate(folder,'price',17,identity);return [tag,False]
                except (ValueError,KeyError,TypeError):return [tag,True]
            mutate=lambda k,v:lambda r:r.__setitem__(k,v)
            def invalid_metric(r,val):
                for key in ('image_to_text','text_to_image','mean'):r['curves'][0]['dev'][key][1]=val
            tests=[check('wrong_arm',mutate('arm','lif')),check('wrong_seed',mutate('seed',73)),
                   check('wrong_batch',mutate('batch',16)),check('wrong_steps',mutate('steps',64)),
                   check('choose_later_dev_tie',mutate('selected',256)),check('stale_inputs',mutate('binding',{})),
                   check('bad_weight_sha',mutate('selected_sha256','0'*64)),
                   check('unscheduled',lambda r:r['curves'][1].update(step=160)),
                   check('wrong_selected_candidate',lambda r:r['curves'][1].update(weights_sha256='x')),
                   check('inconsistent_R5',lambda r:r['curves'][1]['dev']['mean'].__setitem__(1,.41)),
                   check('nonfinite_later_R5',lambda r:[r['curves'][2]['dev'][key].__setitem__(1,float('nan')) for key in ('image_to_text','text_to_image','mean')]),
                   check('out_of_range_R5',lambda r:invalid_metric(r,-.1)),check('nonmonotone_caption_recalls',lambda r:r['curves'][2]['dev']['text_to_image_caption_weighted'].__setitem__(2,.1)),check('inconsistent_R1',lambda r:r['curves'][1]['dev']['mean'].__setitem__(0,.01))]
            assert all(x[1] for x in tests)
            zero=check('valid earliest of tied maximum',lambda r:None);assert zero[1] is False
            for s in fit.SEEDS:
                for arm in fit.ARMS:
                    dest=work/f'{arm}-{s}';dest.mkdir(exist_ok=True)
                    (dest/'selected.pt').write_bytes(w.read_bytes())
                    (dest/'seal.json').write_text(json.dumps(record(arm,s)))
            last=work/f'{fit.ARMS[-1]}-{fit.SEEDS[-1]}'/'seal.json'
            good=last.read_bytes();bad=json.loads(good);bad['seed']=123;last.write_text(json.dumps(bad))
            def block_array(*args,**kw):raise FirstArrayRead()
            with patch.object(np,'load',block_array):
                try:runpy.run_path(str(root/'score.py'),run_name='__main__')
                except FirstArrayRead:raise AssertionError('cohort opened before last seal')
                except ValueError:pass
                else:raise AssertionError('corrupt final seal was accepted')
                last.write_bytes(good)
                try:runpy.run_path(str(root/'score.py'),run_name='__main__')
                except FirstArrayRead:pass
                else:raise AssertionError('valid panel did not reach scoring')
            assert len(json.loads((root/'training_seal.json').read_text()))==12
            with (source).open('ab') as f:f.write(b'changed full cohort')
            try:
                with patch.object(np,'load',block_array):runpy.run_path(str(root/'score.py'),run_name='__main__')
            except ValueError:pass
            else:raise AssertionError('changed full cohort was accepted')
            code=(root/'model.py');code.write_text(code.read_text()+'\n')
            assert identity!=binding.binding()
            (root/'source.json').write_text('{"vocab":4}')
            try:binding.binding()
            except ValueError:pass
            else:raise AssertionError('changed provenance accepted')
    a.out.write_text(json.dumps(dict(fixtures_rejected=dict(tests),good_seal_accepted=True,
        all_12_required_before_first_full_array_read=True,full_cohort_swap_rejected=True,
        changed_code_binding_detected=True,source_metadata_swap_rejected=True,synthetic_train_dev_max_owner=2303,
        guarded_program_sha256={n:binding.digest(src/n) for n in ('binding.py','prepare_split.py','fit.py','score.py','panel.py')}),indent=2)+'\n')
if __name__=='__main__':main()
