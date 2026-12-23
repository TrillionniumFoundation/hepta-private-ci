"""Reserve whole file bytes before opening; failed writes stay charged."""
from pathlib import Path
import os
from event_io import Writer as OriginalWriter,need,pin
from resource_contract import PHASE_CAPS,CONTROLLER_BYTES,FILE_BYTES

class Writer(OriginalWriter):
 def __init__(self,root,cap):
  need(cap in {x['output_bytes'] for x in PHASE_CAPS.values()}|{CONTROLLER_BYTES},'fixed process output partition')
  super().__init__(root,cap=cap)
 def save(self,name,raw):
  relative=Path(name)
  need(not relative.is_absolute() and '..' not in relative.parts,'owned relative output path')
  need(len(raw)<=FILE_BYTES and self.bytes+len(raw)<=self.cap,'file and allocated output caps before write')
  self.bytes+=len(raw)
  path=self.root/relative;path.parent.mkdir(exist_ok=True,parents=True)
  with path.open('xb') as stream:
   need(stream.write(raw)==len(raw),'complete owned file write');stream.flush();os.fsync(stream.fileno())
  result=dict(name=name,**pin(raw));self.manifest.append(result);return result
