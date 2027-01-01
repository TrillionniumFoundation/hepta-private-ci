"""Wait for this controller before any phase module or data is loaded."""
from pathlib import Path
import os,resource,runpy,sys

def main():
 assert len(sys.argv)==4
 phase,root,protocol_sha=sys.argv[1:]
 assert phase in ('actor','comparison') and len(protocol_sha)==64
 assert resource.getrlimit(resource.RLIMIT_CPU)==(240,250)
 assert resource.getrlimit(resource.RLIMIT_FSIZE)==(8388608,8388608)
 # The controller creates both children before lowering its own hard CPU cap.
 # No scientific source import, model/input read, or timer starts before this.
 token=sys.stdin.buffer.read(256)
 assert token==(phase+':'+protocol_sha+'\n').encode('ascii'),'phase gate closed or invalid'
 script=Path(root)/('rebuild_actor.py' if phase=='actor' else 'compare_baselines.py')
 assert Path(__file__).resolve().parent==Path(root).resolve()
 sys.argv=[str(script),root,protocol_sha]
 runpy.run_path(str(script),run_name='__main__')

if __name__=='__main__':main()
