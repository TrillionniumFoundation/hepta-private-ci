// Integer-only branch and bound on the per-neuron obstruction, grid 2^-36.
// No library floating point or casts to floating point. See proof notes.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
using namespace std;

using I=int64_t;
using Z=__int128_t;
constexpr int B=36,A=12,T=10,L=5,D=86,C=4;
constexpr I U=I(1)<<B,R=5*U/8;
constexpr Z U2=Z(U)*U, R2=Z(R)*R;
constexpr int G=14;
constexpr int LEN=6401; // (5/8)^2 * 2^14 + 1
static_assert((-3LL>>1)==-2);
static_assert((Z(-3)>>1)==-2);

#define insist(ok) do{if(!(ok)){cerr<<"failed line "<<__LINE__<<"\n";abort();}}while(0)
inline Z prod(I a,I b){return Z(a)*b;}
inline Z sq(I a){return Z(a)*a;}
inline I mag(I v){return v<0?-v:v;}
inline Z mag(Z v){return v<0?-v:v;}
inline I down(Z x){return I(x>>B);}
inline I up(Z x){return I((x+U-1)>>B);}
inline I mul(I a,I b){return down(prod(a,b));}
inline I ceiling(I a,I b){return up(prod(a,b));}
I values[(8<<A)+1],lengths[LEN];
I input[T][D+L],ray[T][C],offset[T][48],old[C][48],initial[48];
I get(){I a;insist(bool(cin>>a));return a;}
I bounded(I low,I high){I a=get();if(!(low<=a&&a<=high)){cerr<<low<<" <= "<<a<<" <= "<<high<<"\n";abort();}return a;}

// A grid point, not a floating approximation. Accuracy is established by
// integer doubling and Taylor bounds, independent of the search path.
inline I tangent(I z){
    I v=mag(z);
    insist(v<=8*U);
    I k=(v+(U>>(A+1)))>>(B-A);
    I t=values[k],d=v-(k<<(B-A));
    I w=t+mul(U-mul(t,t),mul(d,U-mul(t,d)));
    w=max(I(0),min(w,U));
    return z<0?-w:w;
}

struct Box{I lo[L],hi[L];};
int neuron,slots,idx[L],allow[D],nallow,degree;
I target;
I factors[C][L][T],cols[T][L];
int active[C],nactive=0;
int64_t checked_supports,visits,total,peak;
int depth,deep;
I tight;
constexpr int64_t MAX_VISITS=30000000;

// Bound |sum c(t)*(integral_slope(t)-grid_slope(t))| in units U^2.
inline Z remainder(const I* a,const I* dev,const I* diff){
    Z u=0;
    for(int t:{2,4,6,8,9})u+=prod(mag(a[t]),dev[t]);
    I combo=mag(a[1]+a[5]);
    u+=min({prod(mag(a[1]),dev[1])+prod(mag(a[5]),dev[5]),
            prod(combo,dev[1])+prod(mag(a[5]),diff[5]),
            prod(combo,dev[5])+prod(mag(a[1]),diff[5])});
    Z x=prod(mag(a[3]),dev[3]),y=prod(mag(a[7]),dev[7]);
    Z dx=prod(mag(a[3]),diff[3]),dy=prod(mag(a[7]),diff[7]);
    return u+min({prod(mag(a[0]),dev[0])+x+y,
                  prod(mag(a[0]+a[3]),dev[0])+dx+y,
                  prod(mag(a[0]+a[7]),dev[0])+x+dy,
                  prod(mag(a[0]+a[3]+a[7]),dev[0])+dx+dy});
}

bool cover(Box box,int level){
    if(++visits>MAX_VISITS||level>75)return false;
    depth=max(depth,level);
    I mid[L],rad[L];
    Z near=0,part[L];
    for(int j=0;j<slots;j++){
        part[j]=sq(max({I(0),box.lo[j],-box.hi[j]}));near+=part[j];
    }
    if(near>R2)return true;
    Z charge=0;
    for(int j=0;j<slots;j++){
        constexpr Z bin=Z(1)<<(2*B-G);
        I k=I((R2-near+part[j]+bin-1)>>(2*B-G));
        insist(0<=k&&k<LEN);
        const I radius=lengths[k];
        I a=box.lo[j]=max(box.lo[j],-radius),b=box.hi[j]=min(box.hi[j],radius);
        if(a>b)return true;
        mid[j]=a+(b-a)/2;
        rad[j]=b-mid[j];
        charge+=sq(mid[j]);
    }
    I z[T],slope[T],diff[T],r[T],dev[T],h[C],tanh_mid[T];
    for(int t=0;t<T;t++){
        Z w=0,v=0;
        for(int j=0;j<slots;j++){
            w+=prod(cols[t][j],mid[j]);
            v+=prod(mag(cols[t][j])+1,rad[j]);
        }
        z[t]=offset[t][neuron]+down(w);
        r[t]=up(v);
        I a=tanh_mid[t]=tangent(z[t]);
        slope[t]=U-mul(a,a);
        dev[t]=min((77*r[t]+199)/200+33,max(slope[t],U-slope[t]));
    }
    for(int t:{3,5,7}){
        int s=t==5?1:0;
        I gap=mag(z[t]-z[s])+12;
        Z width=0;
        for(int j=0;j<slots;j++)
            width+=prod(rad[j],mag(cols[t][j]-cols[s][j])+2);
        I dx=up(width);
        diff[t]=min((77*(2*gap+dx)+199)/200+mag(slope[t]-slope[s]),
                    (77*dx+199)/200+ceiling(min(r[t],r[s]),gap+(dx+2)/3)+66);
    }
    Z current=-charge-prod(initial[neuron],U);
    for(int a=0;a<C;a++){
        Z t0=0;
        for(int t=0;t<T;t++)t0+=prod(ray[t][a],tanh_mid[t]);
        h[a]=old[a][neuron]+down(t0);
        current+=sq(mag(h[a])+192);
    }
    Z squared=0;
    I upper_g[L],priority[L];
    for(int j=0;j<slots;j++){
        Z by_state[T]={};
        I norm=0;
        for(int q=0;q<nactive;q++){
            int a=active[q];
            const I *v=factors[a][j];
            Z term=0;
            for(int t=0;t<T;t++){
                term+=prod(v[t],slope[t]);
                by_state[t]+=prod(h[a],v[t]);
            }
            I bound=up(mag(term)+remainder(v,dev,diff))+80;
            squared+=sq(bound);
            norm+=bound;
        }
        I weight[T];
        Z grad=-prod(U,mid[j]);
        for(int t=0;t<T;t++){
            weight[t]=down(by_state[t]);
            grad+=prod(weight[t],slope[t]);
        }
        Z residual=remainder(weight,dev,diff);
        I p=up(mag(grad)+residual)+10000;
        upper_g[j]=p;
        priority[j]=up(residual)+p/20+mul(norm,rad[j]);
    }
    I q=U-up(squared);
    int split=-1;
    Z best=-1;
    for(int j=0;j<slots;j++){
        I p=upper_g[j],d=rad[j];
        // Bound quadratic in units U^2. The exact vertex p/q is used,
        // without rounding its position, when it belongs to the interval.
        if(q>0&&prod(p,U)<=prod(q,d))
            current+=(sq(p)*U+q-1)/q;
        else
            current+=2*prod(p,d)-((Z(q)*sq(d))>>B);
        Z priority_j=prod(priority[j],d);
        if(box.hi[j]-box.lo[j]>1&&priority_j>best){
            best=priority_j;split=j;
        }
    }
    Z slack=prod(target,U)-current;
    if(slack>=0){tight=min(tight,down(slack));return true;}
    if(split<0)return false;
    I orig=box.hi[split];
    box.hi[split]=mid[split];
    if(!cover(box,level+1))return false;
    box.hi[split]=orig;box.lo[split]=mid[split];
    return cover(box,level+1);
}

bool expand(int selected,int pos){
    insist(0<=selected&&selected<=degree&&degree<=L&&pos<=nallow);
    if(selected==degree || pos==nallow){
        slots=selected;
        if(selected<degree)idx[slots++]=D+(degree-selected)-1;
        Box box{};
        for(int j=0;j<slots;j++){
            box.lo[j]=-R;box.hi[j]=R;
            for(int t=0;t<T;t++){
                cols[t][j]=input[t][idx[j]];
                for(int a=0;a<C;a++)factors[a][j][t]=mul(cols[t][j],ray[t][a]);
            }
        }
        visits=0;depth=0;
        if(!cover(box,0)){
            cerr<<"unresolved: "<<neuron<<" "<<degree<<" "<<visits<<" "<<depth;
            for(int j=0;j<slots;j++)cerr<<" "<<idx[j];
            cerr<<"\n";
            return false;
        }
        checked_supports++;total+=visits;peak=max(peak,visits);deep=max(deep,depth);
        return true;
    }
    insist(selected<L);
    idx[selected]=allow[pos];
    return expand(selected+1,pos+1)&&expand(selected,pos+1);
}

int main(){
    ios_base::sync_with_stdio(false);
    cin.tie(nullptr);
    for(auto& a:values)a=bounded(0,U);
    for(int j=0;j<LEN;j++){
        I w=lengths[j]=bounded(0,R);
        insist(sq(w)>=(Z(j)<<(2*B-G)));
    }
    int groups=int(bounded(1,4096));
    for(int group=0;group<groups;group++){
        for(auto& row:input){
            for(int j=0;j<D;j++)row[j]=bounded(-U,U);
            for(int j=1;j<=L;j++){
                I w=row[D+j-1]=bounded(0,(9*U)/4);
                insist(sq(w)>=Z(j)*U2);
            }
        }
        for(auto& row:offset)for(auto& a:row)a=bounded(-3*U,3*U);
        for(auto& row:old)for(auto& v:row)v=bounded(-U/2,U/2);
        for(auto& v:initial)v=bounded(0,200*U);
        I total_magnitude=0;
        for(auto& row:ray)for(auto& a:row)total_magnitude+=mag(a=bounded(-5*U,5*U));
        insist(total_magnitude<=10*U+40);
        nactive=0;
        for(int a=0;a<C;a++){
            bool nonzero=false;
            for(int t=0;t<T;t++)if(ray[t][a]!=0)nonzero=true;
            if(nonzero)active[nactive++]=a;
        }
        int cases=int(bounded(1,8192));
        for(int item=0;item<cases;item++){
            neuron=int(bounded(0,47));degree=int(bounded(1,5));target=bounded(0,10*U);
            nallow=int(bounded(0,D));
            for(int j=0;j<nallow;j++){
                allow[j]=int(bounded(0,D-1));
                insist(!j||allow[j]>allow[j-1]);
            }
            checked_supports=total=peak=deep=0;
            tight=100*U;
            if(!expand(0,0))return 3;
            cout<<group<<" "<<neuron<<" "<<degree<<" "<<checked_supports<<" "<<total<<" "
                <<peak<<" "<<deep<<" "<<tight<<"\n"<<flush;
        }
    }
}
