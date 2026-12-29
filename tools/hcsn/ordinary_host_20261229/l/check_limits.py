"""Classify config-path preconditions via metadata only. No application is started."""
import json
import os
import sys
def status():
    fixed={'system':('/etc/codex/config.toml',), 'requirements':('/etc/codex/requirements.toml','/etc/codex/managed_config.toml'),
           'ancestor':('/tmp/.codex','/.codex','/tmp/.git','/.git')}
    found={}
    for group,items in fixed.items():
        for path in items:
            try:os.lstat(path)
            except FileNotFoundError:continue
            except OSError:found[group]='unknown';break
            found[group]='present';break
    return found
if __name__=='__main__':print(json.dumps(status(),sort_keys=True))
