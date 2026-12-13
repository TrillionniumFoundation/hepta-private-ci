from pathlib import Path
import sys
here=Path(__file__).resolve().parent
s=(here/'r8.py').read_text().split('def trainbp')[0]
s+=(here/'modify.py').read_text().split('def snapshot')[0]
s+=(here/'support.py').read_text().split('def eval_group')[0]
s+=(here/'mass_gpu.py').read_text()
s+='def run(res):'+(here/'support.py').read_text().split('def run(res):')[1].replace('r11','r12')
compile(s,'mass','exec')
Path(sys.argv[1]).write_text(s)
