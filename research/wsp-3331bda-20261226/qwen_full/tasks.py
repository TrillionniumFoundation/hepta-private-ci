"""Fresh balanced probes. The test is disjoint from the engineering check."""
import hashlib,random,json
CATS=('copy','lookup','arithmetic','units')
SEED=67023513

def probes():
    rng=random.Random(SEED)
    output=[]
    for kind in CATS:
        rows=[]
        for i in range(10):
            j=rng.randrange(10)
            if kind=='copy':
                query=f'Copy this single digit: {i}.'
            elif kind=='lookup':
                seq=list(range(10))
                rng.shuffle(seq)
                loc=seq.index(i)
                query='The ten digits from left to right are '+', '.join(map(str,seq))+f'. Which digit is in position {loc+1}, counting from 1?'
            elif kind=='arithmetic':
                if j<=i:query=f'What is {i-j} + {j}?'
                else:query=f'What is {j} - {j-i}?'
            elif kind=='units':
                a=rng.randrange(1,9)*10+j
                b=rng.randrange(1,9)*10+(i-j)%10
                query=f'What is the units digit of the sum {a} + {b}?'
            rows.append(dict(kind=kind,query=query+' Reply with exactly one digit and nothing else.',target=str(i)))
        rng.shuffle(rows)
        output.extend(rows)
    assert len(set(r['query'] for r in output))==len(output)==40
    return output

def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
if __name__=='__main__':
    print(digest(probes()))
