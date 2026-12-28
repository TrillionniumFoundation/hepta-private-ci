from pathlib import Path
import hashlib,sys
root=Path('/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/evaluation')
source=(root/'run_evaluation.py').read_bytes()
if hashlib.sha256(source).hexdigest()!='719d0ea41961dfb83e8ea4f5d7304d3dd3aa170319890608c6c17e57540177e0':raise RuntimeError('evaluation program identity')
if hashlib.sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest()!='88c38b4ca8fcd43e1f9c088338c99e6726c7e878a66678734173a38434b927b3':raise RuntimeError('evaluation lock identity')
sys.argv=[str(root/'run_evaluation.py'),'88c38b4ca8fcd43e1f9c088338c99e6726c7e878a66678734173a38434b927b3']
exec(compile(source,str(root/'run_evaluation.py'),'exec'),{'__name__':'__main__','__file__':str(root/'run_evaluation.py')})
