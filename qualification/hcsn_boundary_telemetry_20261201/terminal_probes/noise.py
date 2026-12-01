import json
import experiment as e
if __name__=='__main__':
    curves=e.Curves()
    rows=[]
    for seed in (191,267,541,971,1031,1061,1091,1103,1153,1201):
        for noise in (1e-5,1e-3):
            for mode in ('small','balanced'):
                e.H=.025 if mode=='small' else min(.32,max(.025,.12*(noise/1e-5)**.25))
                row=e.train(seed,noise,curves)
                rows.append({**row,'step':e.H,'mode':mode})
    print(json.dumps(rows,indent=2))
