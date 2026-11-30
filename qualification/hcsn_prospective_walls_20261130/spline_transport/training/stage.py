"""Materialize the five pinned original HCSN files from an accessible Git object database."""
import argparse
import hashlib
from pathlib import Path
import subprocess

FILES={'torch_fv.py':'c7ab624e6aa7d6fb26d3379789b50dc7fc4f3694','torch_banded.py':'92b35cf9f638ef6fb7357a3bb9bddb1c2f355deb','batched_action.c':'70a84c0e350cd4e04d3bf9bacb4dfc6879f12113','hepta_spiking/network.py':'c665014b834c968bdfad53c93b301998ac78615f','hepta_spiking/pricing.py':'c407196927e11ff15553b10728513c19506ff678'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    for path,sha in FILES.items():
        data=subprocess.check_output(['git','-C',str(a.repo),'cat-file','blob',sha])
        assert hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==sha
        dest=a.out/path
        if dest.exists() and dest.read_bytes()!=data:raise ValueError('existing file differs: '+str(dest))
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
if __name__=='__main__':main()
