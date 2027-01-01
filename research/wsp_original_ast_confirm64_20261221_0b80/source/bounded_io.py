"""Reserve complete file bytes before writing, including failed writes."""
from pathlib import Path
import os
from event_io import Writer as OriginalWriter,need,pin

class Writer(OriginalWriter):
 def __init__(self,root,cap):
  need(cap in (100663296,16777216),'fixed per-process output allocation')
  super().__init__(root,cap=cap)
 def save(self,name,raw):
  relative=Path(name)
  need(not relative.is_absolute() and '..' not in relative.parts,'owned relative output')
  need(len(raw)<=8388608,'8MiB per-file cap before open')
  need(self.bytes+len(raw)<=self.cap,'reserved aggregate output allocation')
  self.bytes+=len(raw) # failed/partial writes remain conservatively charged
  path=self.root/relative;path.parent.mkdir(exist_ok=True,parents=True)
  with path.open('xb') as stream:
   need(stream.write(raw)==len(raw),'complete file write');stream.flush();os.fsync(stream.fileno())
  result=dict(name=name,**pin(raw));self.manifest.append(result);return result
