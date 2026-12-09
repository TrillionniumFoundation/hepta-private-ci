"""Cold block inference. No filesystem containing labels or repository is mounted."""
import json,sys
def read():return json.loads(sys.stdin.readline())
def say(data):print(json.dumps(data,sort_keys=True,separators=(',',':')),flush=True)
def main():
    msg=read();heads=msg['heads'];state=msg['state'];assert len(heads)==8
    for _ in range(msg['count']):
        item=read();i=item['index'];crate=item['crate'];assert i==state['through']+1
        selected=state['credit'].get(crate);n=selected['n'] if selected else 0
        ss=selected['s'] if selected else [0]*8
        forecast=[]
        for j,h in enumerate(heads):
            p=h['crate_base'].get(crate,h['global_p']);m=h['m']
            forecast.append((m*p+ss[j])/(m+n) if m else p)
        say(dict(index=i,p=forecast))
        receipt=read()
        if receipt is not None:
            assert receipt['i']==i and len(receipt['y'])==8 and all(y in (0,1) for y in receipt['y'])
            state['credit'][crate]=dict(n=n+1,s=[x+y for x,y in zip(ss,receipt['y'])])
        state['through']=i
    say(state)
if __name__=='__main__':main()
