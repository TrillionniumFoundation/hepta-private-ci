// Fixed-point evaluation of all dense switch hypotheses with exact integer
// accumulators. Exports only the four raw output words and their half-logit tanhs.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
using namespace std;
using I=int64_t;
using Wide=__int128;
constexpr int S=49,K=12;
constexpr I U=I(1)<<S;
static_assert((Wide(-3)>>1)==-2);
I anchors[(4<<K)+1];
I x[3][85],h[48][85],b[48],o[4][48],d[4];
void check(bool ok){if(!ok)abort();}
I read(I bound){I v=0;check(bool(cin>>v));check(v>=-bound&&v<=bound);return v;}
I mul(I a,I b){return I((Wide(a)*b)>>S);}

I th(I a){
    I z=abs(a);
    check(z<=4*U);
    int n=int((z+(U>>(K+1)))>>(S-K));
    I t=anchors[n],r=z-I(n)*(U>>K);
    I t2=mul(t,t);
    I v=t+mul(U-t2,mul(r,U+mul(r,-t+mul(r,t2-U/3))));
    check(abs(v)<=U);
    return a<0?-v:v;
}

int main(){
    ios::sync_with_stdio(false);
    for(auto &v:anchors)v=read(U);
    for(auto &r:x)for(auto &v:r)v=read(U);
    for(auto &r:h)for(auto &v:r)v=read(U);
    for(auto &v:b)v=read(U);
    for(auto &r:o)for(auto &v:r)v=read(U/2);
    for(auto &v:d)v=read(U);
    int n=read(3571);
    for(int row=0;row<n;row++){
        int i=read(84),j=read(84);
        check(0<=i&&i<=j);
        for(auto &r:x){
            swap(r[i],r[j]);
            I v[48],logit[4],t[4];
            for(int a=0;a<48;a++){
                Wide s=0;
                for(int g=0;g<85;g++)s+=Wide(r[g])*h[a][g];
                v[a]=th(b[a]+I(s>>S));
            }
            for(int a=0;a<4;a++){
                Wide s=0;
                for(int g=0;g<48;g++)s+=Wide(v[g])*o[a][g];
                logit[a]=d[a]+I(s>>S);
                check(abs(logit[a])<4*U);
                t[a]=th(logit[a]>>1);
            }
            cout.write((char*)logit,sizeof(logit));
            cout.write((char*)t,sizeof(t));
            swap(r[i],r[j]);
        }
    }
}
