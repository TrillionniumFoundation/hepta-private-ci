from pathlib import Path
import hashlib,sys
root=Path('/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/evaluation')
source=(root/'download_evaluation.py').read_bytes()
if hashlib.sha256(source).hexdigest()!='b8ff9b45ee1a7cc49c5d07c4b685d448f82cd06e26486761961c4754e235ca26':raise RuntimeError('evaluation program identity')
if hashlib.sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest()!='88c38b4ca8fcd43e1f9c088338c99e6726c7e878a66678734173a38434b927b3':raise RuntimeError('evaluation lock identity')
sys.argv=[str(root/'download_evaluation.py'),'88c38b4ca8fcd43e1f9c088338c99e6726c7e878a66678734173a38434b927b3']
exec(compile(source,str(root/'download_evaluation.py'),'exec'),{'__name__':'__main__','__file__':str(root/'download_evaluation.py')})
