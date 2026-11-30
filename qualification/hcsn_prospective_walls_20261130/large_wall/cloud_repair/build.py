"""Make the exact four-arm Colab source from the frozen original program."""
from pathlib import Path
import hashlib

ROOT=Path(__file__).resolve().parent
ORIGINAL='15975a4017236858b1cdea312d5354acd2d20ba193605c319606d7cb43207409'

def replace_once(source,before,after):
    assert source.count(before)==1,before
    return source.replace(before,after)

def main():
    upstream=(ROOT.parent/'cloud_gpu.py').read_bytes()
    assert hashlib.sha256(upstream).hexdigest()==ORIGINAL
    s=upstream.decode();extra=(ROOT/'lif.py').read_text()
    s=replace_once(s,'class Attention(nn.Module):',extra+'\n\nclass Attention(nn.Module):')
    s=replace_once(s,"ARMS=('full','transformer','off')","ARMS=('full','transformer','off','lif')")
    s=replace_once(s,"        if arm=='transformer':","        if arm=='lif':\n            self.blocks=nn.Sequential(*[LIFBlock() for _ in range(LAYERS)])\n        elif arm=='transformer':")
    s=replace_once(s,'def run_arm(arm,tables,train,panels,archive):','def run_arm(arm,tables,train,panels):')
    s=replace_once(s,'losses.append(float(loss))','losses.append(float(loss.detach()))')
    s=replace_once(s,"    archive.writestr(arm+'.pt',raw);compressed_sha=digest(raw)\n    model.load_state_dict(compact);half_result=panel(model,panels)","""    file=Path(arm+'.pt');limit=32*1024*1024
    if len(raw)>=limit:raise RuntimeError('model exceeds provider per-file ceiling')
    file.write_bytes(raw);compressed_sha=digest(file.read_bytes())
    assert compressed_sha==digest(raw)
    del compact,stream,raw
    # Independent module instance and real file load, rather than copying the training module.
    fresh=Model(arm,tables).cuda()
    fresh.load_state_dict(torch.load(file,map_location='cpu',weights_only=True))
    half_result=panel(fresh,panels)
    selected_gate=None
    if arm=='lif':
        with torch.no_grad():
            x=panels['validation'][:2,:-1].long()
            z=fresh.embed(x)+fresh.pos[:x.shape[1]];rates=[]
            for layer in fresh.blocks:
                b=layer.spikes(z);assert torch.all((b==0)|(b==1))
                rates.append(float(b.mean()));z=layer.receive(b)
            selected_gate=rates""")
    s=replace_once(s,'half_checkpoint_bytes=len(raw)','half_checkpoint_bytes=file.stat().st_size,hard_spike_fractions=selected_gate')
    a=s.index("    with zipfile.ZipFile('checkpoints.zip'");b=s.index("    report['total_seconds']",a)
    s=s[:a]+"""    import resource
    report['rlimit_fsize']=list(resource.getrlimit(resource.RLIMIT_FSIZE))
    report['checkpoint_format']='one separate fp16 state_dict per arm; SHA verifies serialized disk bytes'
    report['arms_order']=list(ARMS)
    for arm in ARMS:
        report['arms'][arm]=run_arm(arm,tables,data['train'],panels)
        print(arm,report['arms'][arm]['points']['final']['step'],flush=True)
        # Incremental atomic scores survive a later arm failure while explicitly remaining incomplete.
        tmp=Path('result.partial.json');tmp.write_text(json.dumps(dict(report,completed_arms=list(report['arms'])),allow_nan=False)+'\\n');tmp.replace('result.json')
    report['completed_arms']=list(report['arms'])
"""+s[b:]
    (ROOT/'cloud_gpu_repaired.py').write_text(s)
if __name__=='__main__':main()
