#!/usr/bin/env python3
"""HOST-only exact SDK extraction from the already signed APK. No phone calls."""
import argparse,hashlib,json,os,pathlib,zipfile
APK_SHA="3a71ceb450a332d3d2e381af97978630397846346abbdba9c7f3c2f4de708d01"
PAYLOAD_SHA="6fdb95a634fe6daf986bd70cef1ae370c7b87fd967ef218b0bfc59a91244aa9c"
def sha(b):return hashlib.sha256(b).hexdigest()
def put(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 return {"path":str(p),"bytes":len(b),"sha256":sha(b)}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--signed-apk",type=pathlib.Path,required=True);ap.add_argument("--payload",type=pathlib.Path,required=True);ap.add_argument("--out",type=pathlib.Path,required=True);a=ap.parse_args()
 raw=a.signed_apk.read_bytes();p=a.payload.read_bytes()
 assert len(raw)==58802016 and sha(raw)==APK_SHA and sha(p)==PAYLOAD_SHA
 manifest=json.loads(p);a.out.mkdir(mode=0o700,parents=False,exist_ok=False)
 for d in ["native","dsp","notices"]:(a.out/d).mkdir(mode=0o700)
 mapping={**{"lib/arm64-v8a/"+n:"native/"+n for n in ["libQnnSystem.so","libQnnHtpPrepare.so","libQnnHtpV79Stub.so","libQnnHtp.so"]},**{"assets/hcsn/qnn237/dsp/"+n:"dsp/"+n for n in ["libQnnHtpV79.so","libQnnHtpV79Skel.so"]},**{"assets/hcsn/qnn237/notices/"+n:"notices/"+n for n in ["LICENSE.pdf","NOTICE.txt","QNN_NOTICE.txt","QNN_README.txt"]}}
 rows=[]
 with zipfile.ZipFile(a.signed_apk) as z:
  assert len(z.namelist())==len(set(z.namelist()))
  for entry,target in mapping.items():
   b=z.read(entry);assert {"bytes":len(b),"sha256":sha(b)}==manifest[entry]
   item=put(a.out/target,b);item["original_apk_entry"]=entry;rows.append(item)
 result={"schema":"hepta.leased-qnn.sdk-extraction.v1","passed":True,"signed_apk_sha256":APK_SHA,"payload_sha256":PAYLOAD_SHA,"files":rows,"sdk_library_count":6,"sdk_library_bytes":sum(x["bytes"] for x in rows if x["path"].endswith(".so")),"no_new_sdk_download":True,"phone_operations":0}
 ref=put(a.out/"RESULT.json",(json.dumps(result,indent=2)+"\n").encode());print(json.dumps(ref))
if __name__=="__main__":main()
