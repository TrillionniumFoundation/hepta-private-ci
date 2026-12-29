"""Replay the separately recorded diagnostic step. Its outer catch leaves the inner status 101 in timeline.jsonl."""
from pathlib import Path
import os,subprocess
n=Path(__file__).resolve().parent
import sys
sys.path.insert(0,str(n))
from drive import init,check,S,ARGS,call,IDENTITY
from preflight import ORIG,T,fileinfo,utc
init()
retry=n/'artifacts-retry'
if retry.exists():raise ValueError('prior')
subprocess.check_call(['cp','-a','--reflink=auto',str(ORIG/'artifacts'),str(retry)])
os.environ.update(CARGO_TARGET_DIR=str(retry),CARGO_LOG='cargo::core::compiler::fingerprint=info')
try:call('native-recheck',['cargo','test',*ARGS,'--no-run','-vv'])
except ValueError:pass
