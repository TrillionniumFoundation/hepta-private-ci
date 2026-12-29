from pathlib import Path
import random,runpy,tempfile,hashlib
def main():
 r=random.Random(526)
 m=runpy.run_path('transport526.py')
 c=runpy.run_path('codec497.py')
 t=r.randbytes(100352)
 bank=[]
 for j in range(4):
    a=bytearray(t)
    for i in range(0,len(t),4096):
        if i//4096%4!=j:a[i:i+4096]=r.randbytes(len(t[i:i+4096]))
        else:a[i]^=1
    bank.append(bytes(a))
 choices=m['prepare'](bank,t,c)
 for profile in ('cold','full','striped','three_recent_partial'):
    for unit in (4096,16384):
        with tempfile.TemporaryDirectory()as d:
            rec=m['dispatch'](bank,t,choices,profile,unit,Path(d))
            if rec['single']<rec['encoded']:raise ValueError('plan')
            print(profile,unit,rec['encoded'],rec['mask'])
if __name__=='__main__':main()
