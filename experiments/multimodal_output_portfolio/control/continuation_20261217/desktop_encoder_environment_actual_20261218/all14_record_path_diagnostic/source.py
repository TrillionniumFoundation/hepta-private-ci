import csv,hashlib,importlib.metadata as md,io,json,sys
from pathlib import Path,PurePosixPath
names={"einops","filelock","fsspec","jinja2","markupsafe","mpmath","networkx","numpy","pillow","setuptools","sympy","torch","torchvision","typing-extensions"}
seen={};rows=[];bad=[];records=[]
for d in sorted([d for d in md.distributions() if d.metadata.get("Name","").lower().replace("_","-").replace(".","-") in names],key=lambda d:d.metadata["Name"].lower().replace("_","-")):
    name=d.metadata["Name"].lower().replace("_","-").replace(".","-")
    own=[x for x in d.files or [] if len(PurePosixPath(str(x)).parts)==2 and PurePosixPath(str(x)).parts[0].endswith(".dist-info") and PurePosixPath(str(x)).parts[1]=="RECORD"]
    if len(own)!=1:bad.append({"distribution":name,"record_count":len(own)});continue
    path=Path(d.locate_file(own[0]));raw=path.read_bytes()
    records.append({"distribution":name,"version":d.version,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
    for i,row in enumerate(csv.reader(io.StringIO(raw.decode("utf-8"))),1):
        if len(row)!=3:bad.append({"distribution":name,"row":i,"kind":"row_length"});continue
        rel,digest,size=row;p=PurePosixPath(rel)
        if p.suffix==".pyc" or "__pycache__" in p.parts:continue
        if p.parts[:4]==("..","..","..","bin") and len(p.parts)==5:continue
        reason="absolute" if p.is_absolute() else "parent" if ".." in p.parts else "noncanonical" if str(p)!=rel else "overlap" if rel in seen else None
        if reason:bad.append({"distribution":name,"row":i,"path":rel,"kind":reason,"prior_distribution":seen.get(rel),"record_digest":digest,"declared_bytes":size})
        seen[rel]=name
        if not digest and rel!=str(own[0]):bad.append({"distribution":name,"row":i,"path":rel,"kind":"unexpected_unhashed"})
        if digest and (not digest.startswith("sha256=") or not size.isdigit()):bad.append({"distribution":name,"row":i,"path":rel,"kind":"hash_or_size"})
print(json.dumps({"schema":"hepta.reuse-record-path-inspection.v1","distributions":records,"issues":bad,"model_modules_loaded":[x for x in ("torch","transformers","numpy") if x in sys.modules],"no_source_copy_or_model_execution":True},sort_keys=True))
