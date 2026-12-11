from pathlib import Path
import sys
here=Path(__file__).resolve().parent
s=(here/'r8.py').read_text().split('def trainbp')[0]
s+=(here/'modify.py').read_text().split('def snapshot')[0]
s+=(here/'support.py').read_text()
compile(s,'support','exec')
Path(sys.argv[1]).write_text(s)
