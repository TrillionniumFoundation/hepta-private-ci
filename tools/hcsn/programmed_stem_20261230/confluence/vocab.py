"""Generate names, address order and shared hyperparameters. No addressed role values."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fields import file,lexical,check
def emit():
    check()
    pairs,intents,aliases,names=lexical()
    bi=file('bilingual');model=file('intent')
    del bi['lex'],model['lexicon']
    print(json.dumps(dict(words=pairs,phrases=intents,aliases=aliases,labels=names,bi=bi,temporal=model),
              ensure_ascii=False,indent=1,sort_keys=True))
if __name__=='__main__':emit()
