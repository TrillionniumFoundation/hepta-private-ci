// Two paid, valid cycle-neighborhood moves. Every metric call is explicitly counted.
#include <algorithm>
#include <array>
#include <cstdint>
using U = std::uint64_t;
static U draw(U& seed) {
    U x=(seed+=0x9e3779b97f4a7c15ULL);
    x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x=(x^(x>>27))*0x94d049bb133111ebULL;
    return x^(x>>31);
}
// Work array: proposal slots, distance queries, evaluated 2-opt, evaluated relocate,
// accepted 2-opt, accepted relocate, strict bests, sum of affected permutation-span lengths,
// random draws, fixed kicks, neighborhood repairs, dual-positive proposals.
static int edge(const int* d,int n,int a,int b,int* work) {
    ++work[1];return d[n*a+b];
}
static U take(U& seed,int* work) {++work[8];return draw(seed);}
static int two_gain(int n,const int* d,const int* t,int i,int j,int* w) {
    if(i>j)std::swap(i,j);
    ++w[2];
    const int a=t[i],b=t[(i+1)%n],c=t[j],e=t[(j+1)%n];
    return edge(d,n,a,b,w)+edge(d,n,c,e,w)-edge(d,n,a,c,w)-edge(d,n,b,e,w);
}
static int relocate_gain(int n,const int* d,const int* t,int i,int j,int* w) {
    ++w[3];const int a=t[(i+n-1)%n],x=t[i],b=t[(i+1)%n],u=t[j],v=t[(j+1)%n];
    return edge(d,n,a,x,w)+edge(d,n,x,b,w)+edge(d,n,u,v,w)
         -edge(d,n,a,b,w)-edge(d,n,u,x,w)-edge(d,n,x,v,w);
}
static void apply_move(int* t,int op,int i,int j,int* w) {
    if(op==1){
        if(i>j)std::swap(i,j);
        std::reverse(t+i+1,t+j+1);w[7]+=j-i;++w[4];
    }else{
        const int x=t[i];
        if(i<j){std::move(t+i+1,t+j+1,t+i);t[j]=x;w[7]+=j-i+1;}
        else{std::move_backward(t+j+1,t+i,t+i+1);t[j+1]=x;w[7]+=i-j;}
        ++w[5];
    }
}
extern "C" int move_witness(int n,const int* d,int* t,int op,int i,int j,int* w) {
    if(n<4||n>96||i<0||j<0||i>=n||j>=n||(i+1)%n==j||(j+1)%n==i||i==j||(op!=1&&op!=2))return -2147483647;
    int gain=op==1?two_gain(n,d,t,i,j,w):relocate_gain(n,d,t,i,j,w);
    apply_move(t,op,i,j,w);return gain;
}
static int choose(int mode,int q,int gain_two,int gain_reloc,int stale,int n) {
    if(mode==1)return gain_two>0?1:0;
    if(mode==2)return gain_reloc>0?2:0;
    if(gain_two<=0)return gain_reloc>0?2:0;
    if(gain_reloc<=0)return 1;
    if(mode==3)return stale>=n?2:1;
    // For two simultaneously improving proposals: relocate if weighted ratio strict.
    const int setting=q/5;
    if(setting==0)return 2;
    if(setting==4)return 1;
    const int nr[5]={0,1,1,2,1},dr[5]={1,2,1,1,0};
    return gain_reloc*dr[setting]>gain_two*nr[setting]?2:1;
}
extern "C" int search_moves(int n,const int* d,const int* near,int* state,int mode,int q,U seed,int slots,int* w) {
    if(n<8||n>96||q<0||q>24||mode<0||mode>3||slots<0)return 1;
    int* t=state;int* best=t+96;int& value=t[192];int& incumbent=t[193];int& stale=t[194];
    int pos[96];auto positions=[&](){for(int k=0;k<n;++k)pos[t[k]]=k;};positions();
    const int K[5]={4,8,12,20,n-1};const int width=std::min(n-1,K[q%5]);
    for(int s=0;s<slots;++s){
        ++w[0];++stale;const int x=take(seed,w)%n;
        const int other=near[(n-1)*x+take(seed,w)%width];int i=pos[x],j=pos[other];
        if(i==j||(i+1)%n==j||(j+1)%n==i){j=(i+2+take(seed,w)%(n-3))%n;++w[10];}
        int a=0,b=0;
        if(mode!=2)a=two_gain(n,d,t,i,j,w);
        if(mode!=1)b=relocate_gain(n,d,t,i,j,w);
        if(a>0&&b>0)++w[11];
        const int op=choose(mode,q,a,b,stale,n);
        if(!op)continue;
        apply_move(t,op,i,j,w);positions();value-=op==1?a:b;stale=0;
        if(value<incumbent){incumbent=value;std::copy_n(t,n,best);++w[6];}
    }
    return 0;
}
extern "C" int fixed_kick(int n,const int* d,int* state,U seed,int* w) {
    if(n<8||n>96)return 1;
    int* t=state;const int* best=t+96;std::array<int,4> cut{};
    for(int j=0;j<4;++j){int pos;do{pos=1+take(seed,w)%(n-1);}while(std::find(cut.begin(),cut.begin()+j,pos)!=cut.begin()+j);cut[j]=pos;}
    std::sort(cut.begin(),cut.end());int p=0;
    auto copy=[&](int a,int b){for(;a<b;++a)t[p++]=best[a];};
    copy(0,cut[0]);copy(cut[2],cut[3]);copy(cut[1],cut[2]);copy(cut[0],cut[1]);copy(cut[3],n);
    int v=0;for(int i=0;i<n;++i)v+=edge(d,n,t[i],t[(i+1)%n],w);
    ++w[9];w[7]+=n;state[192]=v;state[194]=0;
    if(v<state[193]){state[193]=v;std::copy_n(t,n,state+96);++w[6];}
    return 0;
}
