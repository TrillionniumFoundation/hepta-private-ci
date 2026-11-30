"""Check every textual candidate, excluding lexical hits buried in base64-like runs."""
from pathlib import Path
import json, re, subprocess
root=Path(__file__).resolve().parent.parent
rows=json.loads((root/'emg_name_audit/source_matches.json').read_text())
pattern=re.compile(rb'\b(?:EMG|myoelectric|electromyograph\w*|Lobov)\b|C5ZP5C|emg.{0,30}gesture|gesture.{0,30}emg|Thalmic',re.I)
token=re.compile(rb'[A-Za-z0-9+/=]{45,}')
evidence=[];n=0
for item in rows:
    blob=subprocess.check_output(['git','-C',str(root/'delta.git'),'cat-file','blob',item['oid']])
    for match in pattern.finditer(blob):
        n+=1
        window=blob[max(0,match.start()-48):match.end()+48]
        if token.fullmatch(window) is None:
            evidence.append({'oid':item['oid'],'context':window.decode('utf8','replace')})
(root/'emg_name_audit/all_hits_classified.json').write_text(json.dumps({'candidate_objects':len(rows),'lexical_occurrences':n,'non_encoded_neighborhoods':evidence},indent=2)+'\n')
print(n,len(evidence))
