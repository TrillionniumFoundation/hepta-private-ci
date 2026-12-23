"""Create-only synthetic qualification preservation, independent of ML runtimes."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import traceback


def need(value,message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


class Output:
    def __init__(self,root):
        self.root=Path(root).absolute()
        need(self.root.resolve()==self.root and not self.root.exists(),'New canonical qualification directory')
        self.root.mkdir(mode=0o700)
        self.intentions={}

    def write(self,name,raw):
        path=Path(name)
        need(type(raw) is bytes and not path.is_absolute() and '..' not in path.parts
             and str(path)==name and name not in self.intentions,'New relative synthetic output')
        self.intentions[name]=dict(bytes=len(raw),sha256=sha(raw),confirmed=False)
        target=self.root/path
        target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            need(stream.write(raw)==len(raw),'Short output write')
            stream.flush();os.fsync(stream.fileno())
        self.intentions[name]['confirmed']=True

    def json(self,name,value):
        self.write(name,canonical(value))

    def inventory(self):
        result={}
        def onerror(error):
            raise error
        for base,dirs,files in os.walk(self.root,followlinks=False,onerror=onerror):
            for name in dirs:
                path=Path(base)/name
                need(not path.is_symlink(),'No symlink output directory')
            for name in files:
                path=Path(base)/name;before=path.lstat()
                need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'Regular output original')
                raw=path.read_bytes();after=path.lstat()
                keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
                need(tuple(getattr(before,k) for k in keys)==tuple(getattr(after,k) for k in keys),'Stable output read')
                result[str(path.relative_to(self.root))]=dict(bytes=len(raw),sha256=sha(raw))
        return result

    def finish(self,result):
        self.json('RESULT.json',dict(result,passed=False,completion='pending_manifest_and_terminal'))
        inventory=self.inventory()
        need(set(inventory)==set(self.intentions),'Complete actual output directory')
        need(all(v['confirmed'] and inventory[name]=={k:v[k] for k in ('bytes','sha256')}
                 for name,v in self.intentions.items()),'Every intended original confirmed and unchanged')
        self.json('FILE_MANIFEST.json',dict(schema='synthetic-complete-originals-v1',files=inventory))
        terminal=dict(result,passed=result['tests_passed'],result=inventory['RESULT.json'],
            file_manifest={k:self.intentions['FILE_MANIFEST.json'][k] for k in ('bytes','sha256')},
            completion='complete_originals_written',requires_successful_process_exit=True,
            finalization_failure_override='FINALIZATION_FAILURE.json')
        self.json('QUALIFICATION.json',terminal)
        return terminal

    def failure(self,error,name='FAILURE_TRACEBACK.txt'):
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        print(full,file=sys.stderr,end='')
        self.write(name,full.encode())

    def finalization_failure(self,error):
        # A partial terminal remains original evidence; this false override and
        # nonzero process status forbid claiming an fsync failure as success.
        self.failure(error,'FINALIZATION_TRACEBACK.txt')
        self.json('FINALIZATION_FAILURE.json',dict(passed=False,completion='failed',
            error_type=type(error).__name__,error=str(error),intentions=self.intentions))
        self.json('FAILED_OUTPUT_INVENTORY.json',self.inventory())
