"""Convert a verified public tree to the original inventory table, read-only."""
from pathlib import Path
import os,subprocess,sys
from compose import PUBLIC,require
def main(repo,dest):
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_ALLOW_PROTOCOL='file',
               GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0')
    raw=subprocess.check_output(['git','-C',repo,'ls-tree','-rz','--full-tree',PUBLIC],env=env)
    rows=[]
    for item in raw.decode().rstrip('\0').split('\0'):
        meta,name=item.split('\t',1)
        mode,kind,oid=meta.split()
        require(kind=='blob' and '\t' not in name and '\n' not in name,'path or kind')
        rows.append(f'{name}\t{mode}\t{oid}\t0\n')
    require(len(rows)==10633,'inventory')
    with dest.open('x') as f:f.writelines(rows)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
