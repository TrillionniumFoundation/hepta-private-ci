from pathlib import Path
import sys
here=Path(__file__).resolve().parent
s=(here/'r8.py').read_text().split('def trainbp')[0].replace('reshape(len(X),50,8,8)','reshape(len(X),len(P),8,8)')
s+=(here/'modify.py').read_text()
compile(s,'edit','exec')
Path(sys.argv[1]).write_text(s)
