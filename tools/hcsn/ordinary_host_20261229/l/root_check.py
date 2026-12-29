"""Classify only immediate ancestor markers, without opening anything."""
import json,os
def status():
    result={}
    for root,label in [('/','root'),('/tmp/','tmp'),('/dev/','dev'),('/dev/shm/','tmpfs')]:
        for suffix,meaning in [('.codex','marker'),('.codex/config.toml','config'),('.git','git')]:
            try:os.lstat(root+suffix)
            except FileNotFoundError:continue
            except OSError:result[label+'_'+meaning]='unknown'
            else:result[label+'_'+meaning]='present'
    return result
if __name__=='__main__':print(json.dumps(status(),sort_keys=True))
