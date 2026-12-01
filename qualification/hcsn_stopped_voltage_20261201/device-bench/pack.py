from pathlib import Path
import argparse,base64,hashlib,json,lzma
here=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--encoder-directory',type=Path,default=here.parent/'raw-encoder')
args=parser.parse_args()
enc=(args.encoder_directory/'encoder.py').read_bytes()
table=(args.encoder_directory/'strict.json').read_bytes()
assert hashlib.sha256(enc).hexdigest()=='95cda90eeba4823a1e62a98e92ffd8b4eb96a4864ed3e8aeb10fb8c616f9c093'
probe=here.joinpath('measure.py').read_bytes()
assert hashlib.sha256(table).hexdigest()=='c83f6d7cfc867ce47c041b2b025fd277f080d4b8db562a9ab655e3a5dbaee431'
def pack(b):return repr(base64.b85encode(lzma.compress(b)))
body="import base64,lzma,os\nfrom pathlib import Path\n"
for code,n in [(enc,'encoder.py'),(probe,'measure.py')]:body+=f"exec(compile(lzma.decompress(base64.b85decode({pack(code)})),{n!r},'exec'))\n"
body+=f"os.chdir('/kaggle/working');run_device(physics(lzma.decompress(base64.b85decode({pack(table)}))))\n"
compile(body,'provider_source.py','exec')
(here/'provider_source.py').write_text(body)
print(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in [('encoder',enc),('strict_table',table),('probe',probe),('provider_source',body.encode())]}))
