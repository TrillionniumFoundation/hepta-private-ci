from pathlib import Path
import hashlib,sys
root=Path('/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/generation')
source=(root/'run_generation.py').read_bytes()
if hashlib.sha256(source).hexdigest()!='7dcb895424fa2a3f83d1a7e569de38a1808f795196567a513e52953e5a5aa3cf':raise RuntimeError('generation source identity')
if hashlib.sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest()!='b5c5df4cbd9c3769d2875509fa1d0729f761b3c5eb401c3949398276cd5daed7':raise RuntimeError('source lock identity')
sys.argv=[str(root/'run_generation.py'),'b5c5df4cbd9c3769d2875509fa1d0729f761b3c5eb401c3949398276cd5daed7']
exec(compile(source,str(root/'run_generation.py'),'exec'),{'__name__':'__main__','__file__':str(root/'run_generation.py')})
