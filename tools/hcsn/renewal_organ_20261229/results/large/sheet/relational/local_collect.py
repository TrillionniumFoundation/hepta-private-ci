"""Read exact apt-cache entries for packages matching the local LibreOffice core, no system install."""
import hashlib,sys,subprocess,json,re
from pathlib import Path
def records():
    c=subprocess.check_output(['dpkg-query','-W','-f=${Version}','libreoffice-core'],text=True).strip()
    assert c=='4:26.2.6.3-0ubuntu0.26.04.2'
    names=['libreoffice-base-core','libreoffice-uiconfig-calc','libreoffice-calc','libwps-0.4-4']
    b=subprocess.check_output(['apt-cache','show',*names],text=True)
    out={}
    for item in b.split('\n\n'):
        info={s.split(': ',1)[0]:s.split(': ',1)[1]for s in item.splitlines()if ': 'in s and not s.startswith(' ')}
        k=info.get('Package')
        if k not in names:continue
        if info.get('Version')!=('0.4.14-2build2'if k=='libwps-0.4-4'else c):continue
        path=info['Filename']
        assert re.fullmatch('pool/main/[a-z0-9/._+-]+[.]deb',path)and '..'not in path
        out[k]=dict(path=path,bytes=int(info['Size']),sha256=info['SHA256'])
    assert set(out)==set(names)and sum(x['bytes']for x in out.values())<15000000
    return out
