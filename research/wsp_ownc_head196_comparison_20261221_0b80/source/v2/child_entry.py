"""Precreated child: import scientific code only after its unique stdin gate."""
from pathlib import Path
import json,os,resource,runpy,sys
from event_io import need,pin,read
from resource_contract import PHASE_CAPS,FILE_BYTES,enforce_phase

def main():
 need(len(sys.argv)==4,'PHASE ROOT PROTOCOL_SHA required')
 phase,root,protocol_sha=sys.argv[1:];root=Path(root).resolve()
 need(phase in PHASE_CAPS and len(protocol_sha)==64,'known phase and protocol')
 cap=PHASE_CAPS[phase]
 need(resource.getrlimit(resource.RLIMIT_CPU)==(cap['CPU_soft_seconds'],cap['CPU_hard_seconds']),'child partition before gate')
 need(resource.getrlimit(resource.RLIMIT_FSIZE)==(FILE_BYTES,FILE_BYTES),'file limit before gate')
 token=sys.stdin.buffer.read(256)
 need(token==(phase+':'+protocol_sha+'\n').encode('ascii'),'closed or invalid scientific gate')
 need(root==Path(__file__).resolve().parent,'isolated root')
 raw=read(root/'PROTOCOL.json');need(pin(raw)['sha256']==protocol_sha,'frozen protocol at gate release')
 p=json.loads(raw);need(p['event_root']==str(root) and p['schema']=='hepta.own-c-head196.protocol.v2','event root/schema')
 for name,identity in p['source_files'].items():read(root/name,identity)
 enforce_phase(phase)
 script=root/{'fit':'fit_heads.py','applied':'apply_heads.py','evaluation':'evaluate_heads.py'}[phase]
 sys.argv=[str(script),str(root)];runpy.run_path(str(script),run_name='__main__')
if __name__=='__main__':main()
