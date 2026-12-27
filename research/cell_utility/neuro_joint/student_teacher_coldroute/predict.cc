// Read one archive order. Emit visible predictions and traffic tallies only.
// No matching of a proposal against its own successor is performed here.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <unordered_map>
#include <vector>
using namespace std;

static void need(bool b) { if(!b) abort(); }
static uint16_t take() {
    int a=getchar(), b=getchar();
    need(a>=0 && b>=0);
    return uint16_t(a|(b<<8));
}
struct Event { uint16_t source,h; bool yes; };
struct Known {
    uint64_t split;
    uint32_t pooled;
    uint16_t h;
    bool yes,active,paid;
};
struct Counts {
    uint32_t yes=0,total=0;
    void insert(bool y) { yes+=y; total++; need(total<65536); }
    uint16_t decisions() const {
        return uint16_t((yes>0 && yes==total)+2*(5*yes>total));
    }
};
struct State {
    uint64_t code=0;
    Counts current;
    int mask=-1;
};
using Trace=vector<vector<Event>>;
template<class K> static Counts get(const unordered_map<K,Counts>& m,K key) {
    auto it=m.find(key);
    return it==m.end()?Counts{}:it->second;
}

static void evaluate(const Trace& trace,const array<int,3>& q,size_t n) {
    vector<Known> prior[3];
    for(auto& v:prior) v.reserve(n);
    unordered_map<uint32_t,Counts> merged;
    unordered_map<uint64_t,Counts> detail;
    Counts role[1440]{};
    vector<uint16_t> output;
    output.reserve(n);
    uint32_t used=0,reads=0,seen=0,linked=0,events=0,role_count=0;
    for(const auto& family:trace) {
        bool live=prior[0].size()>=24 && prior[1].size()>=24 && prior[2].size()>=24;
        used+=live;
        State fields[1440]{};
        if(live) {
            for(int t=0;t<3;t++) {
                const int count=q[t];
                for(int j=0;j<count;j++) {
                    auto& point=prior[t][(2*j+1)*prior[t].size()/(2*count)];
                    auto& a=fields[point.h];
                    a.code+=uint64_t(1)<<(8*t+4*!point.yes);
                    a.current.insert(point.yes);
                    reads++;
                    if(!point.paid) {
                        point.paid=true;
                        seen++;
                        role_count+=role[point.h].total==0;
                        role[point.h].insert(point.yes);
                        if(point.active) {
                            merged[point.pooled].insert(point.yes);
                            detail[point.split].insert(point.yes);
                            linked++;
                        }
                    }
                }
            }
        }
        for(auto e:family) {
            const auto h=e.h;
            auto& a=fields[h];
            auto pooled=(uint32_t(h)<<8)+(a.current.total-a.current.yes)*16+a.current.yes;
            auto split=(uint64_t(h)<<24)+a.code;
            if(live && a.mask<0) {
                Counts x=role[h],y=get(merged,pooled),z=get(detail,split);
                Counts v=y.total?y:x,w=z.total?z:v;
                a.mask=a.current.decisions()+(x.decisions()<<2)+(y.decisions()<<4)
                    +(z.decisions()<<6)+(v.decisions()<<8)+(w.decisions()<<10);
            }
            output.push_back(live?uint16_t(a.mask):0);
            // The prior lanes are read only before the next family's predictions.
            prior[e.source].push_back({split,pooled,h,e.yes,live,false});
            events+=live;
        }
    }
    uint32_t a=role_count,b=merged.size(),c=detail.size();
    uint32_t body=1+trace.size()+5*reads;
    uint32_t ledger[16]={used,reads,body,seen,linked,events,2*events,a,b,c,0,6144+6*a,
        6144+5*events+7*b,6144+7*events+9*c,
        6144+5*events+6*a+7*b,6144+7*events+6*a+7*b+9*c};
    need(output.size()==n);
    need(fwrite(ledger,sizeof(uint32_t),16,stdout)==16);
    need(fwrite(output.data(),sizeof(uint16_t),n,stdout)==n);
}

int main() {
    uint16_t marker=1;
    need(*reinterpret_cast<unsigned char*>(&marker)==1);
    int blocks=take();
    need(blocks>0 && blocks<256);
    Trace trace(blocks);
    size_t n=0;
    for(auto& f:trace) {
        int length=take();
        for(int i=0;i<length;i++) {
            auto t=take(),h=take(),yes=take();
            need(t<3 && h<1440 && yes<2);
            f.push_back({t,h,bool(yes)});
        }
        n+=f.size();
    }
    need(getchar()==EOF && n>0 && n<16384);
    for(int k=1;k<=12;k++) for(int i=0;i<=k;i++) for(int j=0;j<=k-i;j++)
        evaluate(trace,{i,j,k-i-j},n);
    return 0;
}
