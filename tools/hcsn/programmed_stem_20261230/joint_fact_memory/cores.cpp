// Fixed causal observation models. Every call sees one story as ordered
// (op,subject,object-or-room) commands. No entities or answers embedded.
#include <array>
#include <vector>
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <cstring>
using u=std::uint64_t;
using byte=std::uint8_t;
struct Event {byte op,x,y,pad[5];};
static_assert(sizeof(Event)==8);
struct Counts {u rows=0,reads=0,pairs=0;};
static int prev(int x,int destination){return 11+6*(x-1)+(destination-1);}
struct Direct {
    byte cache[53]={};
    Counts &stats;
    Direct(int,Counts &s):stats(s){}
    int get(int k){++stats.reads;return cache[k];}
    void set(int k,int v){cache[k]=byte(v);stats.rows++;}
};
// The query and every stored address are 6 bipolar bits. The last
// dimension of Q=2 and K=position gives geometric recency.
struct Attention {
    struct Token {byte key,value;};
    std::vector<Token> cache;
    Counts &stats;
    int cap;
    Attention(int n,Counts &s):stats(s),cap(8*n+1){cache.reserve(cap);}
    void set(int k,int v){cache.push_back({byte(k),byte(v)});stats.rows++;}
    int get(int k) {
        stats.reads++;stats.pairs+=1+cache.size();
        double q[6];
        for(int j=0;j<6;j++)q[j]=double((k>>j)&1)*2-1;
        double vote[7]={},normal=0;
        const double scale=cap+4;
        // The sentinel has exactly the query key, position 0, value 0.
        // Process rows by a streaming, stabilized softmax with one-hot V.
        double peak=6*scale;
        vote[0]=normal=1;
        int position=0;
        for(const auto &token:cache){
            double s=2.0*(++position);
            for(int j=0;j<6;j++){
                const double kj=scale*(double((token.key>>j)&1)*2-1);
                s+=q[j]*kj;
            }
            if(s>peak){
                const double r=std::exp(peak-s);
                for(double &v:vote)v*=r;
                normal*=r;peak=s;
            }
            const double r=std::exp(s-peak);
            vote[token.value]+=r;normal+=r;
        }
        for(double &v:vote)v/=normal;
        return int(std::max_element(vote,vote+7)-vote);
    }
};
template<class Memory> struct Graph {
    Memory mem;
    bool failed=false;
    bool allowOrphan=false;
    bool touched[8]={};
    Graph(int n,Counts &s,bool open=false):mem(n,s),allowOrphan(open){}
    void place(int x,int v) {
        int last=mem.get(x);
        if(v && last!=v){
            if(last)mem.set(prev(x,v),last);
            mem.set(x,v);
        }
    }
    u step(Event e) {
        if(failed)return 0;
        int a=e.x,b=e.y;
        if(e.op==4)return mem.get(b?prev(a,b):a);
        if(e.op==1){
            place(a,b);
            for(int k=5;k<=7;k++)if(mem.get(k+3)==a)place(k,b);
        }else{
            int owner=mem.get(b+3), person=mem.get(a),item=mem.get(b);
            const bool valid=e.op==2? (!owner && (!person||!item||item==person))
                        : owner==a || (allowOrphan && !touched[b]);
            if(!valid){failed=true;return 255;}
            touched[b]=true;
            mem.set(b+3,e.op==2?a:0);
            place(b,person);
        }
        return 0;
    }
};
template<class M> void window(const Event *cmd,int n,u *out,Counts &s,bool relax) {
    Event ring[8]={};int total=0;
    for(int i=0;i<n;i++){
        Event e=cmd[i];
        if(e.op==4){
            Graph<M> g(8,s,relax && total>8);
            for(int j=std::max(0,total-8);j<total;j++)g.step(ring[j&7]);
            out[i]=g.step(e);
        }else ring[(total++)&7]=e;
    }
}
template<class M> void full(const Event *cmd,int n,u *out,Counts &s){
    // Scale uses a fixed per-story capacity. No use of later commands.
    Graph<M> g(4096,s);
    for(int i=0;i<n;i++)out[i]=g.step(cmd[i]);
}
extern "C" int contest(int mode,const Event *cmd,int n,u *out,Counts *s){
    if(n<1||n>4096)return 1;
    std::memset(out,0,n*8);
    switch(mode){
    case 0:full<Direct>(cmd,n,out,*s);break;
    case 1:full<Attention>(cmd,n,out,*s);break;
    case 2:window<Direct>(cmd,n,out,*s,true);break;
    case 3:window<Attention>(cmd,n,out,*s,true);break;
    case 4:window<Attention>(cmd,n,out,*s,false);break;
    default:return 1;
    }
    return 0;
}
