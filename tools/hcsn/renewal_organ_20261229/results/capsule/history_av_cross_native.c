/* Domain-limited HIA driver and native verification. ABI words, prior bit, then current bit. */
#include <stdint.h>
typedef uint64_t U;
typedef U (*Fn2)(U,U);
typedef U (*Fn3)(U,U,U);
typedef U (*Fn6)(U,U,U,U,U,U);
typedef struct { Fn2 f,s; Fn3 z; Fn6 q; } Ops;
typedef struct { U a,b,c,d,e,f; } State;
static State init(unsigned p){
    U m=(U)1<<(p-1);
    return (State){m,m,m,m,m,m};
}
static State step(Ops o,State x,unsigned i) {
    unsigned j=2-i;
    return (State){o.f(i,x.a),o.f(j,x.b),o.s(i,x.c),o.s(j,x.d),o.z(i,x.e,x.c),o.z(j,x.f,x.d)};
}
static U head(Ops o,State x){return o.q(x.a,x.b,x.c,x.d,x.e,x.f);}
static int ready(const Ops *o){return o&&o->f&&o->s&&o->z&&o->q;}

/* One binary threshold per row. Never accept a free ternary word. */
int run(const Ops *v,unsigned p,unsigned lag,unsigned n,unsigned t,const uint8_t *x,uint16_t *out) {
    if(!ready(v)||!(p==32||p==49)||!(lag==1||lag==2)||!n||n>65536||!t||t>21||!x||!out)return -1;
    Ops o=*v;
    for(unsigned i=0;i<n;i++){
        State y=init(p);
        const uint8_t *u=x+i*(t+lag);
        for(unsigned j=0;j<lag;j++)if(u[j]>1)return -2;
        for(unsigned j=0;j<t;j++){
            if(u[j+lag]>1)return -2;
            y=step(o,y,1+u[j+lag]-u[j]);
            U q=head(o,y);
            if(q>32768)return -3;
            out[i*t+j]=(uint16_t)q;
        }
    }
    return 0;
}

static int check(const Ops *v,unsigned lag,unsigned history,unsigned depth,State a,State b,U *totals){
    if(depth==21)return 0;
    U *counts=totals+4*depth;
    for(unsigned u=0;u<2;u++){
        unsigned j=1+u-(history&1);
        State x=step(v[0],a,j),y=step(v[1],b,j);
        U left=8*x.a+6*x.c+3*x.e,right=8*x.b+6*x.d+3*x.f;
        U z=right>left?right-left:left-right;
        U k=z>>21,r=z&2097151;
        U dist=(r+1048602)&2097151;
        U raw=k+((r<<1)+(k&1)>2097152);
        raw=right>left?16384+raw:16384-raw;
        U p=head(v[0],x),q=head(v[1],y);
        if(p>32768||p!=q)return -(int)(depth+2);
        counts[0]++;
        counts[1]+=dist<=43;
        counts[2]+=p!=raw;
        counts[3]+=p==16384;
        int status=check(v,lag,(history>>1)|(u<<(lag-1)),depth+1,x,y,totals);
        if(status)return status;
    }
    return 0;
}
int all(const Ops *v,U *totals){
    if(!ready(v)||!ready(v+1)||!totals)return -1;
    for(unsigned lag=1;lag<=2;lag++)for(unsigned i=0;i<(1U<<lag);i++){
        int status=check(v,lag,i,0,init(32),init(49),totals+84*(lag-1));
        if(status)return status;
    }
    return 0;
}

/* Negative control only. This deliberately bypasses the binary-level API. */
static U outside(const Ops *v,unsigned n,U path,State a,State b) {
    for(unsigned i=0;i<3;i++){
        State x=step(v[0],a,i),y=step(v[1],b,i);
        U u=n==1?(head(v[0],x)!=head(v[1],y)?3*path+i:0):outside(v,n-1,3*path+i,x,y);
        if(u)return u;
    }
    return 0;
}
U invalid_example(const Ops *v){
    if(!ready(v)||!ready(v+1))return 0;
    for(unsigned n=1;n<=14;n++){
        U key=outside(v,n,1,init(32),init(49));
        if(key)return key;
    }
    return 0;
}
