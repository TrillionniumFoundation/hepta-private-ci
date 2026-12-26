"""Persist directory entries as well as file bytes for create-only evidence."""
import os
from pathlib import Path
from value_io import Evidence
def sync_directory(path):
 fd=os.open(Path(path),os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
class DurableEvidence(Evidence):
 def __init__(self,root,max_total,max_file):
  super().__init__(root,max_total,max_file)
  sync_directory(self.root.parent);sync_directory(self.root);self._known_dirs={self.root}
 def _path(self,name):
  out=super()._path(name);directory=out.parent;fresh=[]
  while directory not in self._known_dirs:
   fresh.append(directory);directory=directory.parent
  for directory in reversed(fresh):
   sync_directory(directory.parent);sync_directory(directory);self._known_dirs.add(directory)
  return out
 def start(self,name):
  answer=super().start(name);sync_directory((self.root/name).parent);return answer
