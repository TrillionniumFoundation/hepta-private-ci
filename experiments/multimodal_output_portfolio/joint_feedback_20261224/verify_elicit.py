"""Brute-force the integer minimax rule on small grids and reprice the complete released orders."""
from elicit import compute,minimum,Q,R,ACCURACY,read,require
from elicit_eval import compute as transfer,gains
from copy import deepcopy


def run():
    trials=0
    for q in ACCURACY:
        for d,e in [(2,7),(9,1),(8,4),(5,5)]:
            a=[[R(1),R(1+d)],[R(e+2),R(2)]]
            for n in [1,2,5,16]:
                brute=min(max(1+d*(1-(i*q+j*(1-q))/n),2+e*(i*(1-q)+j*q)/n)
                          for i in range(n+1)for j in range(n+1))
                require(minimum(a,q,n)[0]==brute)
                trials+=(n+1)**2
    a=read("elicit-orders.json")
    b=read("elicit-results.json")
    require(compute()==a and transfer()==b)
    for name,r in a["orders"].items():
        require(len(r)==24 and all(len(t)==4 for t in r))
        word=read(name+"-word.json")["rows"]
        for t,line in zip(r,word,strict=True):
            require(all(t[j]["upper"]>=t[j+1]["upper"] for j in range(3)))
            # The least upper regret is flat when the two numerical
            # optimality gaps differ. The exact-reveal endpoint is also optimal.
            books=line["supports"]
            forced=max(R(books[k]["upper"])-R(books[k]["integer"][k][0])for k in ("constant","recursive"))
            require(float(forced)==t[-1]["upper"])
        for k,panel in read(name+"-evaluation.json")["panels"].items():
            alt=deepcopy(r)
            for row in alt:
                row[-1]["fixed_units"]=[Q,0]
            marked=[gains(m,x)[-1]for m,x in zip(panel["models"],alt,strict=True)]
            print(name,k,"pure reveal",sum(min(z[:2])>1.e-12 for z in marked),
                  [sum(z[j]for z in marked)/len(marked)for j in range(2)])
        print(name,[sum(t[j]["surplus"]>0. for t in r)for j in range(4)])
    print("small actions",trials)


if __name__=="__main__":
    run()
