"""Bounded durable image evidence inside the existing declared output owner."""
import hashlib
import os
from shared import need, canonical, bounded_read, pin


class ImageJournal:
    def __init__(self, outputs, name):
        need(name in ('IMAGE_FD_BEFORE.jsonl','IMAGE_FD_AFTER.jsonl'), 'two fixed image evidence names')
        self.outputs,self.name=outputs,name
        self.fd=outputs.claim(name)
        self.used,self.completed=0,0
        self.digest=hashlib.sha256()
        self.closed=False

    def emit(self, row):
        need(not self.closed and row['sequence']==self.completed, 'one sequential image evidence stream')
        raw=canonical(row)+b'\n'
        need(len(raw) <= 2 << 20 and self.used+len(raw) <= 4 << 20,
             'unchanged FSIZE and bounded image record')
        need(self.outputs.total+len(raw) <= self.outputs.maximum,
             'same own artifact aggregate including image evidence')
        view=memoryview(raw)
        while view:
            n=os.write(self.fd,view[:65536]); need(n > 0, 'complete image journal write')
            self.digest.update(view[:n]); self.used+=n; self.outputs.total+=n; view=view[n:]
        os.fsync(self.fd)
        self.completed+=1

    def close(self):
        if self.closed: return
        try: os.fsync(self.fd)
        finally:
            os.close(self.fd); self.closed=True
        raw,now=bounded_read(self.outputs.root/self.name,4 << 20)
        need(now[:2]==self.outputs.reserved[self.name][:2]
             and len(raw)==self.used and hashlib.sha256(raw).hexdigest()==self.digest.hexdigest(),
             'complete actually written image journal prefix readback')
        self.outputs.files[self.name]=pin(raw)


def observe_images(inventory, excluded_roots, outputs, phase, budget):
    need(phase in ('BEFORE','AFTER'), 'predeclared image boundary')
    def checkpoint(): budget('runtime_image_'+phase,0)
    journal=ImageJournal(outputs,'IMAGE_FD_'+phase+'.jsonl')
    try:
        result=inventory(excluded_roots,checkpoint,journal.emit)
    except BaseException:
        try: journal.close()
        except BaseException: pass
        # Original rejection remains authoritative if retention also fails.
        raise
    journal.close()
    checkpoint()
    return result
