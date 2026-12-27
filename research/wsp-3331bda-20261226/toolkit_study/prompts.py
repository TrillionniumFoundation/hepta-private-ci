"""Deterministic synthetic stress prefixes, never generated reasoning."""
import random,json,hashlib
def prompts(split):
    assert split in ['fit','transfer','stress']
    n={'fit':12,'transfer':20,'stress':20}[split]
    rng=random.Random(dict(fit=625103,transfer=628163,stress=177426)[split])
    prefix=[]
    for i in range(n):
        y=i%10
        if i<10:
            q=f'Transcribe the digit in square brackets [{y}].'
        else:
            j=rng.choice(range(0,10-y))
            q=f'Subtract {j} from {y+j}.'
        if split=='fit':q='Instruction number '+str(i+17)+'. '+q
        if split=='stress':q='Single numeral requested. '+q
        q+=' Give the answer as a single digit with no other text.'
        word=rng.choice(['Tick.','Again.','Wait.','Next.'] if split!='stress' else ['Once.','Check.','Go.','Note.'])
        prefix.append(dict(question=q,target=y,positive=(word+'\n')*(5 if split!='stress' else 3),
                      negative=word+'\n',group='copy' if i<10 else 'sub'))
    rng.shuffle(prefix)
    return prefix

def binding():
    b=[prompts(s) for s in ('fit','transfer','stress')]
    assert len(set(r['question'] for s in b for r in s))==52
    return hashlib.sha256(json.dumps(b,sort_keys=True,separators=(',',':')).encode()).hexdigest()
if __name__=='__main__':print(binding())
