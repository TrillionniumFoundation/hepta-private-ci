"""Stream a gzip tar into <=2 MiB declared shards; never create a large file."""
import hashlib
from pathlib import Path
import tarfile
from experiment_base import save


class Shards:
    def __init__(self,folder):
        self.folder,self.buffer,self.records = Path(folder),bytearray(),[]

    def _publish(self):
        assert len(self.records)<28,'fixed evidence cap exceeded; retain failure'
        name = f'evidence-{len(self.records):03}.bin'
        pin = save(self.folder/name,bytes(self.buffer))
        self.records.append({'name':name,**pin}); self.buffer.clear()

    def write(self,data):
        original = len(data)
        while data:
            size = min(len(data),2*1024*1024-len(self.buffer))
            self.buffer.extend(data[:size]); data=data[size:]
            if len(self.buffer)==2*1024*1024:
                self._publish()
        return original

    def flush(self):
        pass

    def finish(self):
        if self.buffer: self._publish()
        used = len(self.records)
        while len(self.records)<28: self._publish()
        return {'format':'concatenate ordered shards then open gzip tar','used_shards':used,'shards':self.records}


def archive(source,destination):
    writer = Shards(destination)
    files = []
    def clean(info):
        info.uid=info.gid=0; info.uname=info.gname=''; info.mtime=0
        return info
    with tarfile.open(fileobj=writer,mode='w|gz') as tar:
        for path in sorted(Path(source).rglob('*')):
            if not path.is_file(): continue
            assert not path.is_symlink() and path.stat().st_size<4*1024*1024
            name = str(path.relative_to(source))
            files.append({'name':name,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
            tar.add(path,arcname=name,recursive=False,filter=clean)
    result = writer.finish(); result['files']=files
    save(Path(destination)/'archive_manifest.json',result)
    return result
