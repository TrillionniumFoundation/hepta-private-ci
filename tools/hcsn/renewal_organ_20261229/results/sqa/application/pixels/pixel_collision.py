"""Exact single-segment stress. Synthetic alphabet only, independent of Android."""
import itertools,json
W=(63,6,91,79,102,109,125,119,62)
def event(a,b):
    return 0<=a<=6 and 0<=b<=6 and a!=b
def trial(erasure):
    invalid=wrong=retained=bad=0
    for a,b in itertools.permutations(range(7),2):
        for j in (0,1):
            for bit in range(7):
                x=[a,b]
                addr=W[x[j]]
                if bool(addr&(1<<bit))!=erasure:continue
                addr^=1<<bit
                x[j]=W.index(addr)if addr in W else -1
                if not event(*x):invalid+=1
                elif x==[a,b]:retained+=1
                else:wrong+=1
                # A changed visible card cannot be silently accepted. The true card is
                # missing, or it duplicates an already present identity.
                labels=[*range(9)]
                labels[[a,b][j]]=x[j]
                bad+=set(labels)==set(range(9))
    return dict(n=wrong+invalid+retained,wrong_valid_pair=wrong,declines=invalid,same=retained,
                valid_incorrect_whole_keyboard=bad)
if __name__=='__main__':
    print(json.dumps(dict(synthetic_masks=True,erased_segment=trial(True),
        added_segment=trial(False),minimum_distance=min((x^y).bit_count()for x,y in itertools.combinations(W,2))),sort_keys=True))
