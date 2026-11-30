"""Archive shareable weight parameters only, verifying that all buffers are reconstructible."""
from io import BytesIO
import json
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import torch
from net import ROOT,WallPair
from seal import HERE,WORK,SEEDS,read,sha


def main():
    records=read(HERE/'training-seal.json')['selections'];manifest={}
    with ZipFile(HERE/'selected-weights.zip','w',ZIP_DEFLATED) as archive:
        for name,r in records.items():
            f=WORK/name/'selected.pt';assert sha(f)==r['selected_sha']
            state=torch.load(f,weights_only=True);net=WallPair(r['arm'],2048,read(ROOT/'quotes.json'))
            for k,b in net.named_buffers():assert torch.equal(b,state[k])
            params={k:state[k] for k,p in net.named_parameters()}
            stream=BytesIO();torch.save(params,stream);blob=stream.getvalue()
            archive.writestr(name+'.pt',blob)
            net.load_state_dict({**dict(net.named_buffers()),**torch.load(BytesIO(blob),weights_only=True)})
            assert all(torch.equal(v,net.state_dict()[k]) for k,v in state.items())
            manifest[name]={'full_selected_pt_sha256':r['selected_sha'],'selected_step':r['selected'],'parameters_only':True,'parameter_file_sha256':hashlib.sha256(blob).hexdigest()}
        archive.writestr('manifest.json',json.dumps(manifest,indent=2)+'\n')
    print('Verified',len(manifest),'models',sha(HERE/'selected-weights.zip'))
if __name__=='__main__':torch.set_num_threads(1);main()
