// Integer branch filtering for one energy checksum per state.
#include <array>
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <vector>
using namespace std;
using I=int64_t;
using Wide=__int128;
constexpr int F=54, H=48;
constexpr I U=I(1)<<F;
static_assert((Wide(-3)>>1)==-2);
I w[H][86],x[8][86];
I base[H][8],h[H][8];
Wide total[8],target[8],eps;
I get(I maxabs){I r=0;if(!(cin>>r)||r< -maxabs||r>maxabs)abort();return r;}
struct Term{int col,m;I a[8];};
vector<Term> words;
struct Item{I value;int key;};
vector<Item> sorted_delta[8];
Wide sq(I r){return Wide(r)*r;}
int n,errors,kept[8],active;
bool fit(int s,int j,int k){
    Wide r=total[s]-sq(h[j][s])+sq(h[j][s]+words[k].a[s])-target[s];
    return -eps<=r&&r<=eps;
}
uint64_t scanned=0,solutions=0,possible=0;
void trial(int left,int right,int j,int k,int anchor){
    if(!k&&j)return;
    for(int i=0;i<anchor;i++)if(fit(kept[i],j,k))return;
    ++scanned;
    int bad=0;
    for(int i=0;i<active;i++)
        if(!fit(kept[i],j,k)&&++bad>errors)return;
    if(++solutions<=2)cout<<"p "<<left<<' '<<right<<' '<<j<<' '<<words[k].col<<' '<<words[k].m<<'\n';
}
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    n=int(get(8));int bits=int(get(36));errors=int(get(3));
    int tolerance=int(get(6));int sparse=int(get(1));
    if(n<7||bits<20||errors<0||tolerance<1||sparse<0)abort();
    Wide step=Wide(1)<<(2*F-bits);eps=step*tolerance;
    for(int s=0;s<n;s++){
        int in=int(get(1));
        if(in)kept[active++]=s;
        target[s]=Wide(get(I(1)<<(bits+12)))*step;
        for(auto& a:x[s])a=get(U);
    }
    if(active<=errors)abort();
    for(auto& a:w)for(auto& v:a)v=get(U);
    words.push_back(Term{});
    if(sparse)for(int k=0;k<86;k++)for(int m=-8;m<=8;m++){
        if(m==0||(k==6&&m%2==0))continue;
        Term t{k,m,{}};
        for(int s=0;s<n;s++)t.a[s]=(x[s][k]*m)>>5;
        words.push_back(t);
    }
    if(words.size()!=(sparse?1369:1))abort();
    for(int s=0;s<n;s++){
        auto& list=sorted_delta[s];
        for(size_t k=0;k<words.size();k++)list.push_back({words[k].a[s],int(k)});
        sort(list.begin(),list.end(),[](auto a,auto b){return a.value<b.value;});
        for(int j=0;j<H;j++){
            Wide v=0;
            for(int k=0;k<86;k++)v+=Wide(w[j][k])*x[s][k];
            base[j][s]=I(v>>F);
        }
    }
    for(int a=0;a<85;a++)for(int b=a+(a!=0);b<85;b++){
        possible+=1+(words.size()-1)*H;
        for(int s=0;s<n;s++){
            total[s]=0;
            for(int j=0;j<H;j++){
                Wide inc=Wide(w[j][b]-w[j][a])*(x[s][a]-x[s][b]);
                h[j][s]=base[j][s]+I(inc>>F);
                if(abs(h[j][s])>8*U)abort();
                total[s]+=sq(h[j][s]);
            }
        }
        if(!sparse){trial(a,b,0,0,0);continue;}
        for(int j=0;j<H;j++)for(int i=0;i<=errors;i++){
            const int s=kept[i];
            const I old=h[j][s];
            const Wide z=target[s]-total[s]+sq(old);
            const auto& list=sorted_delta[s];
            const auto mid=partition_point(list.begin(),list.end(),[&](auto r){return r.value< -old;});
            const auto lt=[&](auto r){return sq(old+r.value)<z-eps;};
            const auto gt=[&](auto r){return sq(old+r.value)>z+eps;};
            // On the negative half the square decreases, then increases.
            for(auto p=partition_point(list.begin(),mid,gt);p!=mid&&!lt(*p);++p)
                trial(a,b,j,p->key,i);
            for(auto p=partition_point(mid,list.end(),lt);p!=list.end()&&!gt(*p);++p)
                trial(a,b,j,p->key,i);
        }
    }
    cout<<"n "<<possible<<' '<<scanned<<' '<<solutions<<'\n';
}
