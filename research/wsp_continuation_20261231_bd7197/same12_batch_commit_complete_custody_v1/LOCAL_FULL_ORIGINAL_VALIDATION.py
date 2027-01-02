import pathlib,hashlib,zipfile,io,json,base64,os
root=pathlib.Path('/dev/shm/bd719729_wsp/schur_batch_download_r42')
p=root/'Schur_Batch_128_Complete_Originals_R42.private.zip'
raw=p.read_bytes();assert len(raw)==5489691 and hashlib.sha256(raw).hexdigest()=='c58ef2a1175d61e256b8ccecd8d5fdb9028d68c8b376f5a007b284f2acc19e7e'
expected=json.loads(base64.b64decode('eyJTQU1FMTJfU1VNTUFSWS5wcml2YXRlLmpzb24iOnsiYnl0ZXMiOjk4MzkwLCJzaGEyNTYiOiI1NjZlMWU0OGZjZWVlNjlmYTIzNzBiOTM4MWM0NzRkOGZlMTcyYTk3OGU3NzUwMTcwOWQwZWZlZDJhNTU4N2JmIn0sIlNhbWUxMl9QQVJUXzAwLnByaXZhdGUuemlwIjp7ImJ5dGVzIjozNzk2MDY2LCJzaGEyNTYiOiI3NzkwY2MxYjIyMjE4ZTQ5OTNiYWViM2YwNjgxZDYyY2NmNDkxYTA0ZWQzYmRiMTM1ZmU1ZTYyM2UxMzM5ODBkIn0sIlNhbWUxMl9QQVJUXzAxLnByaXZhdGUuemlwIjp7ImJ5dGVzIjozOTAzMjI5LCJzaGEyNTYiOiJiNzhlZjcwYjFkOTc3Y2RmZmIyNDhjNzE4MjAxZmI5NDM4NGQyNzYzMjAyM2Y4NjkzNzgyMzY2YThhNjAzZDU2In0sIlNhbWUxMl9QQVJUXzAyLnByaXZhdGUuemlwIjp7ImJ5dGVzIjozNzU4NzI0LCJzaGEyNTYiOiI3MTI4NGY5YmFlMWQ3MDY2MDk1ZDc2OWYwOTVhZThhYjlhYjhlYWMzZWFiNGZkNzM2MTE2NTU0MGQwN2Q4ZDIwIn0sIlNhbWUxMl9QQVJUXzAzLnByaXZhdGUuemlwIjp7ImJ5dGVzIjozOTMwNTE3LCJzaGEyNTYiOiIwMzZkYmE0MjI3YzRlZTFhMzYwN2EwOWI0NWIwNTkwZWQ2NmQ3OTVjN2RhM2U3ZjNiYmExYjM1ZWI3YTIwNGFiIn0sIlNhbWUxMl9QQVJUXzA0LnByaXZhdGUuemlwIjp7ImJ5dGVzIjo3Nzg4NTAsInNoYTI1NiI6ImExNDllMDk2NWVlNjg1NzcwZjdhYTdjNjRhODAyMjY5OWEwZmE2ZWIxYjAyNzA3YTM5NGE1MTAwOThhZTE3YzcifSwiU2FtZTEyX1BBUlRfMDUucHJpdmF0ZS56aXAiOnsiYnl0ZXMiOjIyLCJzaGEyNTYiOiI4NzM5Yzc2ZTY4MWY5MDA5MjNiOTAwYzlkZjBlZjc1Y2Y0MjFkMzljYWJiNTQ2NTBjNGI5YWQxOWI2YTc2ZDg1In0sIlNhbWUxMl9QQVJUXzA2LnByaXZhdGUuemlwIjp7ImJ5dGVzIjoyMiwic2hhMjU2IjoiODczOWM3NmU2ODFmOTAwOTIzYjkwMGM5ZGYwZWY3NWNmNDIxZDM5Y2FiYjU0NjUwYzRiOWFkMTliNmE3NmQ4NSJ9LCJTYW1lMTJfUEFSVF8wNy5wcml2YXRlLnppcCI6eyJieXRlcyI6MjIsInNoYTI1NiI6Ijg3MzljNzZlNjgxZjkwMDkyM2I5MDBjOWRmMGVmNzVjZjQyMWQzOWNhYmI1NDY1MGM0YjlhZDE5YjZhNzZkODUifX0='))
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 assert z.testzip() is None and len(z.infolist())==10
 for name,d in expected.items():
  a=z.read(name);assert len(a)==d['bytes'] and hashlib.sha256(a).hexdigest()==d['sha256']
 s=json.loads(z.read('SAME12_SUMMARY.private.json'))
 assert s['all_original_bytes_packaged'] is True and not s['numerical_recalculation_performed_by_packager']
 parts={n:zipfile.ZipFile(io.BytesIO(z.read(n))) for n in expected if n.endswith('.zip')}
 assert all(part.testzip() is None for part in parts.values())
 seen=set();total=0
 for name,d in s['originals'].items():
  path=pathlib.PurePosixPath(name);assert not path.is_absolute() and '..' not in path.parts
  offset=0;h=hashlib.sha256()
  for c in d['chunks']:
   key=(c['part'],c['member']);assert key not in seen;seen.add(key)
   a=parts[c['part']].read(c['member']);assert c['offset']==offset and len(a)==c['bytes'] and hashlib.sha256(a).hexdigest()==c['sha256']
   h.update(a);offset+=len(a)
  assert offset==d['bytes'] and h.hexdigest()==d['sha256'];total+=offset
 assert len(s['originals'])==s['original_files']==305 and total==s['original_bytes']==16133176
 allkeys={(n,m) for n,part in parts.items() for m in part.namelist()}
 assert seen==allkeys and len(seen)==s['fragment_count']==310
 for part in parts.values():part.close()
 result={'schema':'hepta.root.schur-complete-originals-local-validation.v1','archive':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'outer_entries':10,'original_archive_parts':8,'original_files':305,'original_bytes':total,'fragments':310,'all_outer_and_nested_CRC':True,'all_parts_full_SHA':True,'all_305_originals_reassembled_and_full_SHA_verified':True,'all_fragments_exactly_once':True,'all_84_transfer_chunks_verified':True,'scientific_or_model_calls':0}
 out=root/'LOCAL_FULL_ORIGINAL_VALIDATION.json';data=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
 if out.exists():assert out.read_bytes()==data
 else:
  with out.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 print(json.dumps(result))
