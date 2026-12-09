"""A variable-length conditional byte head on actual frozen Hepta states."""
import hashlib
import io
import json
import shutil
import sys
import tarfile
from pathlib import Path

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from run_intervention import configure_model, make_policy

EOS,BOS,PAD = 256,257,258


class ByteHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.condition=nn.GRU(32,32,batch_first=True)
        self.byte_embedding=nn.Embedding(259,20,padding_idx=PAD)
        self.decoder=nn.GRU(20,32,batch_first=True)
        self.logits=nn.Linear(32,257)

    def forward(self,features,previous):
        _,h=self.condition(features)
        sequence,_=self.decoder(self.byte_embedding(previous),h)
        return self.logits(sequence)

    def greedy(self,features):
        _,hidden=self.condition(features)
        prior=BOS
        result=[]
        allowed=[32,*range(97,123),EOS]
        for _ in range(48):
            x=self.byte_embedding(torch.tensor([[prior]]))
            row,hidden=self.decoder(x,hidden)
            logit=self.logits(row[0,0])
            prior=allowed[int(logit[allowed].argmax())]
            if prior==EOS: return bytes(result).decode('ascii'),False
            result.append(prior)
        return bytes(result).decode('ascii'),True


def labels(words):
    truth=[list(" ".join(v).encode("utf8"))+[EOS] for v in words]
    longest=max(map(len,truth))
    prev=torch.full((len(truth),longest),PAD,dtype=torch.long)
    target=torch.full((len(truth),longest),-100,dtype=torch.long)
    for i,row in enumerate(truth):
        prev[i,:len(row)]=torch.tensor([BOS]+row[:-1])
        target[i,:len(row)]=torch.tensor(row)
    return prev,target


def edit(a,b):
    row=list(range(len(b)+1))
    for i,c in enumerate(a,1):
        nxt=[i]
        for j,d in enumerate(b,1):nxt.append(min(nxt[-1]+1,row[j]+1,row[j-1]+int(c!=d)))
        row=nxt
    return row[-1]


def public_window(arr,i):
    vid=torch.from_numpy(arr['video'][i].astype(np.float64)/255)[None]
    image=vid[:,0]
    audio=torch.from_numpy(arr['audio'][i].copy())[None]
    return {'image':image,'image_mask':torch.ones_like(image),'video':vid,'video_mask':torch.ones_like(vid),'audio':audio,
            'audio_mask':torch.from_numpy(arr['audio_mask'][i].astype(np.float64))[None],'tokens':torch.tensor([[127]])}


def original_states(root,retained,output,protocol):
    archive=root/'sequence-inputs.tar.xz'
    assert file_sha(archive)==protocol['inputs_sha256']
    model,_=configure_model(retained,{'ancestor':'hepta-17-32','checkpoint_sha256':protocol['model_checkpoint']})
    before=tensor_digest(model.state_dict())
    vectors=[];names=[];answers=[];media=[]
    with tarfile.open(archive) as packet:
        index=json.load(packet.extractfile('INDEX.json'))
        assert len(index)==11 and len({row['stem'] for row in index})==11
        for j,row in enumerate(index):
            payload=packet.extractfile(row['stem']+'.npz').read()
            assert hashlib.sha256(payload).hexdigest()==row['input_digest']
            with np.load(io.BytesIO(payload),allow_pickle=False) as data:
                arr={k:data[k].copy() for k in data.files}
            obs=[public_window(arr,i) for i in range(6)]
            ctx=[]
            dest=output/'frozen'/row['stem']; dest.mkdir(parents=True,exist_ok=False)
            with torch.no_grad():
                for k,pub in enumerate(obs):
                    initial=model.encode(pub)
                    state,aux=model.advance(initial,'shared',pub,core_generator=torch.Generator().manual_seed(19100000+10*j+k))
                    ctx.append(state.shared[0].clone())
                # Primary media come from window 2 (1.0-1.5s), conditioned only on neutral text.
                pub=obs[2];pol=make_policy(pub,'text');file=dest/'POLICY.json';write_json(file,pol.payload())
                streams={'policy_seed':19200000+10*j,'core_seeds':[19200001+10*j,19200002+10*j,19200003+10*j],'emission_seed':19200004+10*j}
                _,receipt=complete_history_path(model,pub,pol,file,streams,dest/'path',{'study':protocol['study'],'clip':row['original_git'],'checkpoint':protocol['model_checkpoint']})
                assert receipt['service_account']['spent_service_credits']==130
                stopped=torch.load(dest/'path/STOPPED_STATE.pt',weights_only=True,map_location='cpu')
                ctx.append(stopped['after_state']['shared'][0].clone())
            vectors.append(torch.stack(ctx))
            names.append(row['stem']);answers.append(row['target_words']);media.append(dest/'path/media')
    assert tensor_digest(model.state_dict())==before
    vectors=torch.stack(vectors)
    assert vectors.shape==(11,7,32) and torch.isfinite(vectors).all()
    torch.save(vectors,output/'FROZEN_FEATURES.pt')
    return vectors,names,answers,media


def fit_one(source,truth,seed,steps,dest):
    torch.manual_seed(seed)
    head=ByteHead().double()
    opt=torch.optim.Adam(head.parameters(),lr=.01,weight_decay=0.)
    previous,target=labels(truth)
    losses=[];initial=tensor_digest(head.state_dict())
    for epoch in range(steps):
        opt.zero_grad(set_to_none=True)
        logits=head(source,previous)
        loss=F.cross_entropy(logits.transpose(1,2),target,ignore_index=-100)
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(head.parameters(),2.)
        assert torch.isfinite(loss) and torch.isfinite(norm)
        opt.step()
        losses.append([float(loss.detach()),float(norm)])
    assert tensor_digest(head.state_dict())!=initial
    torch.save({'head':head.state_dict(),'optimizer':opt.state_dict(),'actual_updates':steps},dest/'TRAINED.pt')
    write_json(dest/'FIT.json',{'seed':seed,'updates':steps,'initial':initial,'final':tensor_digest(head.state_dict()),'loss_and_preclip_norm':losses})
    head.eval();return head


def main(root,retained,out):
    plan=json.loads((root/'BYTE_PLAN.json').read_bytes())
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    out.mkdir(exist_ok=False)
    features,names,truth,media=original_states(root,retained,out,plan)
    rows=[]
    for test,clip in enumerate(names):
        train=[i for i in range(11) if i!=test]
        assert len({names[i] for i in train})==10 and clip not in {names[i] for i in train}
        for seed in plan['seeds']:
            for arm in plan['models']:
                x=features if arm=='conditional_7x32_states' else torch.zeros_like(features)
                dest=out/'heads'/clip/str(seed)/arm
                dest.mkdir(parents=True,exist_ok=False)
                head=fit_one(x[train],[truth[i] for i in train],seed,plan['epochs'],dest)
                with torch.no_grad():
                    prediction,censored=head.greedy(x[test:test+1])
                    prev,target=labels([truth[test]])
                    logits=head(x[test:test+1],prev)
                    nll=float(F.cross_entropy(logits.transpose(1,2),target))
                    torch.save({'next_byte_logits':logits[0].tolist(),'teacher_bytes':target[0].tolist()},dest/'TEST_LOGITS.pt')
                actual=' '.join(truth[test])
                delivery=dest/'delivery';delivery.mkdir()
                (delivery/'text.txt').write_text(prediction,encoding='utf8')
                for filename in ('image.png','video.apng','audio.wav'):
                    shutil.copyfile(media[test]/filename,delivery/filename)
                    assert file_sha(media[test]/filename)==file_sha(delivery/filename)
                rec={'arm':arm,'held_out':clip,'train_stems':[names[i] for i in train],'seed':seed,'byte_nll_including_eos':nll,
                     'target':actual,'generated':prediction,'generated_bytes':len(prediction.encode()),'censored':censored,
                     'char_edit_fraction':edit(prediction,actual)/len(actual),'exact':prediction==actual,
                     'delivery':{p.name:file_sha(p) for p in delivery.iterdir()}}
                write_json(dest/'TEST.json',rec);rows.append(rec)
    summary={}
    for arm in plan['models']:
        part=[r for r in rows if r['arm']==arm]
        summary[arm]={'n':len(part),'mean_byte_nll':float(np.mean([r['byte_nll_including_eos'] for r in part])),
            'mean_character_edit_fraction':float(np.mean([r['char_edit_fraction'] for r in part])),
            'exact':sum(r['exact'] for r in part),'censored':sum(r['censored'] for r in part)}
    files={p.relative_to(out).as_posix():{'bytes':p.stat().st_size,'sha256':file_sha(p)} for p in sorted(out.rglob('*')) if p.is_file()}
    assert len(rows)==44 and sum(k.endswith('/TRAINED.pt') for k in files)==44
    write_json(out/'ALL_FILES.json',files)
    write_json(out/'RESULT.json',{'profile':plan['study'],'fits':44,'updates':3520,'source_clips':len(names),'unique_original_frozen_nontext_bundles':11,
             'deliveries':44,'mode_specific_text_files':44,'heldout_metrics':summary,'all_files_sha':file_sha(out/'ALL_FILES.json'),
             'raw_count':len(files),'raw_bytes':sum(v['bytes'] for v in files.values()),'rows':rows})


if __name__=='__main__':
    main(*(Path(s) for s in sys.argv[1:]))
