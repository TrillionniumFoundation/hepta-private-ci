"""Replay the learned GRUs from saved scalars using NumPy and independent media reads."""
import hashlib,json,math,sys,tarfile
from pathlib import Path
import numpy as np
from scipy.special import expit,logsumexp
import torch


def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def gru_step(w,stage,x,h):
    xi=w[stage+".weight_ih_l0"]@x+w[stage+".bias_ih_l0"]
    hi=w[stage+".weight_hh_l0"]@h+w[stage+".bias_hh_l0"]
    ir,iz,inew=np.split(xi,3);hr,hz,hnew=np.split(hi,3)
    reset=expit(ir+hr); update=expit(iz+hz)
    new=np.tanh(inew+reset*hnew)
    return new+update*(h-new)


def run(root,study,out):
    current=read(root/'RESULT.json')
    inv=read(root/'ALL_FILES.json')
    assert sha(root/'ALL_FILES.json')==current['all_files_sha']
    allnames={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    assert allnames==set(inv)|{'RESULT.json','ALL_FILES.json'}
    for name,pin in inv.items():assert (root/name).stat().st_size==pin['bytes'] and sha(root/name)==pin['sha256']
    with tarfile.open(study/'sequence-inputs.tar.xz') as t:index=json.load(t.extractfile('INDEX.json'))
    original={r['stem']:r['target_words'] for r in index}
    allnames=[r['stem'] for r in index]
    X=torch.load(root/'FROZEN_FEATURES.pt',map_location='cpu',weights_only=True).numpy()
    maxlogit=maxnll=0.
    seeds=set()
    actual_updates=0
    duplicate_media=0
    pairs={}
    for row in current['rows']:
        stem=row['held_out'];arm=row['arm'];seed=row['seed']
        key=stem,arm,seed
        assert key not in seeds
        seeds.add(key);dest=root/'heads'/stem/str(seed)/arm
        assert set(row['train_stems'])==set(allnames)-{stem} and len(row['train_stems'])==10
        checkpoint=torch.load(dest/'TRAINED.pt',map_location='cpu',weights_only=True)
        steps={float(v['step']) for v in checkpoint['optimizer']['state'].values()}
        assert steps=={80.} and checkpoint['actual_updates']==80 and len(read(dest/'FIT.json')['loss_and_preclip_norm'])==80
        actual_updates+=int(next(iter(steps)))
        w={k:t.numpy() for k,t in checkpoint['head'].items()}
        x=X[allnames.index(stem)] if arm=='conditional_7x32_states' else np.zeros((7,32))
        h=np.zeros(32)
        for frame in x:h=gru_step(w,'condition',frame,h)
        frozen=h.copy()
        truth=" ".join(original[stem]);labels=[*truth.encode(),256]
        gold=torch.load(dest/'TEST_LOGITS.pt',weights_only=True,map_location='cpu')
        assert gold['teacher_bytes']==labels
        scores=[];prev=257
        for target in labels:
            h=gru_step(w,'decoder',w['byte_embedding.weight'][prev],h)
            scores.append(w['logits.weight']@h+w['logits.bias'])
            prev=target
        scores=np.stack(scores)
        maxlogit=max(maxlogit,float(np.max(abs(scores-np.asarray(gold['next_byte_logits'])))))
        loss=float(np.mean(logsumexp(scores,axis=1)-scores[np.arange(len(labels)),labels]))
        maxnll=max(maxnll,abs(loss-row['byte_nll_including_eos']))
        h=frozen.copy();prev=257;decoded=[]
        alphabet=np.array([32,*range(97,123),256])
        for _ in range(48):
            h=gru_step(w,'decoder',w['byte_embedding.weight'][prev],h)
            values=w['logits.weight']@h+w['logits.bias']
            prev=int(alphabet[np.argmax(values[alphabet])])
            if prev==256:break
            decoded.append(prev)
        assert bytes(decoded)==(dest/'delivery/text.txt').read_bytes()==row['generated'].encode('ascii')
        assert (len(decoded)==48)==row['censored']
        assert row['exact']==(truth==row['generated'])
        for f in ('audio.wav','image.png','video.apng'):
            assert (dest/'delivery'/f).read_bytes()==(root/'frozen'/stem/'path/media'/f).read_bytes()
            duplicate_media+=1
        pairs.setdefault((stem,seed),{})[arm]=loss
    assert (len(seeds),actual_updates,duplicate_media)==(44,3520,132)
    assert maxlogit<1e-10 and maxnll<1e-11
    diff=[v['conditional_7x32_states']-v['no_input_same_architecture'] for v in pairs.values()]
    result={'status':'replayed','full_original_payloads':len(inv),'full_payload_bytes':sum(v['bytes'] for v in inv.values()),
      'head_fits':44,'actual_head_steps_sum':actual_updates,'held_out_logits_replayed':True,
      'max_abs_logit_difference':maxlogit,'max_abs_held_out_byte_NLL_difference':maxnll,'greedy_text_deliveries_matched':44,
      'shared_nontext_files_compared':132,'paired_conditional_minus_constant_NLL_mean':float(np.mean(diff)),
      'positive_nll_differences':sum(x>0 for x in diff),'negative_nll_differences':sum(x<0 for x in diff),
      'raw_gradient_chain_independently_recreated':False}
    out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(result)


if __name__=='__main__':run(*(Path(p) for p in sys.argv[1:]))
