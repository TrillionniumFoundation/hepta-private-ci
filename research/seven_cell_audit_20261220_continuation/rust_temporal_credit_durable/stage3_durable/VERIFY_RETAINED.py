import pathlib,json,gzip,tarfile,hashlib,sys
root=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(__file__).parent
manifest=json.loads(gzip.decompress((root/'RETAINED_MANIFEST.json.gz').read_bytes()))['files']
seen={}
with tarfile.open(root/'RETAINED_BYTES.tar.gz','r:gz') as archive:
 for item in archive:
  assert item.isfile() and not item.name.startswith('/') and '..' not in pathlib.PurePosixPath(item.name).parts
  assert item.name in manifest and item.name not in seen
  expected=manifest[item.name];assert item.size==expected['bytes']
  raw=archive.extractfile(item).read()
  assert hashlib.sha256(raw).hexdigest()==expected['sha256'],item.name
  seen[item.name]=True
assert set(seen)==set(manifest)
print(json.dumps({'verified_regular_files':len(seen),'bytes_unchanged':True,'live_permits_reconstructed':False}))
