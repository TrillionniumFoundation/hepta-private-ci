from pathlib import Path
import hashlib,sys
root=Path('/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/generation_v2')
source=(root/'run_generation.py').read_bytes()
if hashlib.sha256(source).hexdigest()!='793b728d95a0cfbfcf90c474c2d15b33766118ee452497e77cc2d14f7e696dca':raise RuntimeError('generation source identity')
if hashlib.sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest()!='9fac71ad1799a6aea6872895c1c30fdda4ea89cf4236e3b33a4ca914fdb95f1e':raise RuntimeError('source lock identity')
sys.argv=[str(root/'run_generation.py'),'9fac71ad1799a6aea6872895c1c30fdda4ea89cf4236e3b33a4ca914fdb95f1e']
exec(compile(source,str(root/'run_generation.py'),'exec'),{'__name__':'__main__','__file__':str(root/'run_generation.py')})
