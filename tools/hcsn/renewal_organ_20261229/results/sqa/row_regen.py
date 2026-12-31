"""Direct integer transducer. A state consists only of two seven-bit coordinates."""
Q=127
MAT=((101,0,5,109,18),(101,5,15,80,16))
def clip(x):return min(127,max(0,x))
def pulse(B,A,s,e=0,f=0):
    u,v,w,x,y=MAT[s]
    return clip((u*B+v*A+63)//127+w+e),clip((x*A+63)//127+y+f)
def write(state,s,noise=(0,0,0,0)):
    B,A=state;e,f,g,h=noise
    B,A=pulse(B,A,1-s,e,f)
    return pulse(B,A,s,g,h)
def anchor(j):
    return 17*j+1-(j==1)+(j>=4)+2*(j>=5)+3*(j>=6)
def grid(i,j,e):
    if i==7 and j==4:return (63-e,69)
    return 8*i+7*(i>=8),anchor(j)+e
def encode(h):
    return grid((h//2+7)%16,(h//32+4)%8,h%2)
def ordinal(i,j):return (i+9)%16+16*((j+4)%8)
def inspect(state):
    B,A=state
    if not(0<=B<=127 and 0<=A<=127):return None
    i=B//8
    j=sum(A>=t for t in (17,35,52,69,89,109,126))
    e=63-B if A==69 else A-anchor(j)
    if e not in (0,1)or grid(i,j,e)!=state:return None
    return 2*ordinal(i,j)+e
def repair(state):
    B,A=state
    if not(0<=B<=127 and 0<=A<=127):return None
    j=sum(A>=t for t in (35,45,54,63,74,85,94))
    cut=write((0,anchor(j)),0,(-1,)*4)[1]
    s=int(A<cut and not (A==67 and 56<=B<=61))
    i=0
    for delta in (8,4,2,1):
        k=i+delta
        threshold=write(grid(k,j,int(k==7 and j==4)),s,(-1,)*4)[0]
        if B>=threshold:i=k
    m=ordinal(i,j)+128*s
    # Exact reachability, including intermediate dependence of B on A.
    for e in (0,1):
        x,y=grid(i,j,e)
        for n in (-1,0,1):
            l,r=pulse(x,y,1-s,-1,n)
            h,_=pulse(x,y,1-s,1,n)
            bl,al=pulse(l,r,s,-1,-1)
            bh,ah=pulse(h,r,s,1,1)
            if bl<=B<=bh and al<=A<=ah:
                return encode(m),m
    return None
def update(state,s,noise=(0,0,0,0)):
    if inspect(state)is None or s not in (0,1) or len(noise)!=4 or not all(x in (-1,0,1)for x in noise):return None
    # This split is physical in the native implementation. repair gets only B,A.
    return repair(write(state,s,noise))
