"""Optional download into a dedicated empty directory. No private account or credentials."""
import json,sys,os,subprocess
from pathlib import Path
from corpus import external,inventory,ARCHIVE,INVENTORY,AUDIO
from waveform import need

BASE='https://raw.githubusercontent.com/soerenab/AudioMNIST/'+AUDIO+'/data/'


def download(urls,folder,limit,timeout):
    # Suppress credential/config discovery. A batch has one public origin only.
    cmd=['curl','--disable','--silent','--show-error','--fail','--parallel','--parallel-max','3',
         '--max-time',str(timeout),'--max-filesize',str(limit),'--retry','1']
    for name,url in urls:
        need(not (folder/name).exists())
        cmd.extend(['--output',name,url])
    return subprocess.run(cmd,cwd=folder,env=dict(PATH=os.defpath,HOME=str(folder)),
                          capture_output=True,timeout=1250).returncode


def prepare(folder):
    folder.mkdir(exist_ok=True,mode=0o700)
    need(not any(folder.iterdir()))
    need(download([('index.json',INVENTORY)],folder,2500000,180)==0)
    raw=json.loads((folder/'index.json').read_bytes())
    (folder/'pins.json').write_text(json.dumps(inventory(raw)))
    (folder/'index.json').unlink()
    need(download([('source.zip',ARCHIVE)],folder,48000000,480)==0)


def holdout(folder):
    targets=[(f'v{i:03d}.bin',BASE+n) for i,n in enumerate(external())]
    status=download(targets,folder,420000,55)
    print('transfer',status,'present',sum((folder/name).is_file() for name,_ in targets))


if __name__=='__main__':
    folder=Path(sys.argv[2])
    {'prepare':prepare,'holdout':holdout}[sys.argv[1]](folder)
