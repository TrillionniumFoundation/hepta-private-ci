"""Assemble bounded repository prediction files for the original numerical verifier."""
import argparse,shutil
from pathlib import Path
import numpy as np
def main(source,out):
    out.mkdir(parents=True,exist_ok=True)
    for folder in sorted((source/'predictions').iterdir()):
        if not folder.is_dir():continue
        arrays={}
        for file in sorted(folder.glob('*.npz')):
            with np.load(file,allow_pickle=False) as f:arrays[file.stem]=f['data']
        np.savez_compressed(out/(folder.name+'_outputs.npz'),**arrays)
    shutil.copy2(source/'results.json',out/'results.json')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();main(a.input,a.output)
