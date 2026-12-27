// All products of a true input transposition and a proposed correction.
// Quantized dyadic centers, exact integer comparisons. One thread.
#include <algorithm>
#include <array>
#include <cstdlib>
#include <iostream>
#include <cstdint>
using namespace std;
using I=int64_t;
using Wide=__int128;
constexpr int S=49;
constexpr I U=I(1)<<S;
constexpr int M=3571, L=48;
static_assert((Wide(-3)>>1)==-2);
struct Pair { int i,j; };
struct Vec { I x[8]; };
I w[48][86],X[8][86];
Pair pairs[M];
Vec raw[L];
uint8_t hit[8][65536];
constexpr int SHIFT=S-12;
int n;
I tol;
I get(I m){I x; if(!(cin>>x)||x>m||x< -m)abort();return x;}
int bin(I x){return int(min<I>(65535,abs(x)>>SHIFT));}
uint64_t examined,refined;
void check(int row,int a,int b,const Vec& v){
    ++refined;
    for(int k=0;k<L;k++){
        if(a==b&&row==k)continue;
        int mistakes=0;
        for(int s=0;s<n;s++){
            mistakes+=int(abs(abs(v.x[s])-abs(raw[k].x[s]))>tol);
            if(mistakes==4)break;
        }
        if(mistakes<4){
            cout<<"collision "<<row<<' '<<a<<' '<<b<<' '<<k<<' '<<mistakes<<endl;
            exit(1);
        }
    }
}
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    n=int(get(8));
    int bits=int(get(40));
    if(n<7||bits<20)abort();
    tol=5*(U>>bits)+1000;
    for(int s=0;s<n;s++)for(auto& r:X[s])r=get(U);
    for(auto& line:w)for(auto& r:line)r=get(U);
    int pos=1;
    for(int i=0;i<85;i++)for(int j=i+1;j<85;j++)pairs[pos++]={i,j};
    if(pos!=M)abort();
    for(int j=0;j<L;j++)for(int s=0;s<n;s++){
        Wide a=0;
        for(int k=0;k<86;k++)a+=Wide(X[s][k])*w[j][k];
        raw[j].x[s]=I(a>>S);
        I center=abs(raw[j].x[s]);
        for(int b=bin(max<I>(0,center-tol));b<=bin(center+tol);b++)hit[s][b]=1;
    }
    for(int j=0;j<L;j++){
        Vec deltas[M]{};
        for(int a=1;a<M;a++){
            auto [i,k]=pairs[a];
            for(int s=0;s<n;s++)
                deltas[a].x[s]=I((Wide(w[j][i]-w[j][k])*(X[s][k]-X[s][i]))>>S);
        }
        check(j,0,0,raw[j]);
        for(int a=0;a<M;a++){
            int u=pairs[a].i,v=pairs[a].j;
            I base[8];
            for(int s=0;s<n;s++)base[s]=raw[j].x[s]+deltas[a].x[s];
            auto link=[&](int i){return i==u?v:i==v?u:i;};
            for(int b=0;b<M;b++){
                if(a==b)continue;
                auto [i,k]=pairs[b];
                bool shared=a&&b&&(u==i||u==k||v==i||v==k);
                if(!shared&&a>b)continue;
                ++examined;
                Vec q;
                int misses=0;
                if(shared){
                    I wa=w[j][link(i)]-w[j][link(k)];
                    for(int s=0;s<n;s++){
                        q.x[s]=base[s]+I((Wide(wa)*(X[s][k]-X[s][i]))>>S);
                        if(!hit[s][bin(q.x[s])]&&++misses==4)break;
                    }
                } else {
                    for(int s=0;s<n;s++){
                        q.x[s]=base[s]+deltas[b].x[s];
                        if(!hit[s][bin(q.x[s])]&&++misses==4)break;
                    }
                }
                if(misses<4)check(j,a,b,q);
            }
        }
    }
    cout<<"separated "<<examined<<' '<<refined<<' '<<tol<<endl;
}
