// Same rounded dynamics as adaptive/learned_home, specialized for binary input.
// Public ABI takes checked element counts. No persistent native allocations.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>

namespace {
using I = std::int32_t;
using Byte = std::uint8_t;
using Row = std::array<I,64>;
constexpr int D=64, K=12, Q=1<<24, W=4*D, LIMIT=16384;
enum {EMA=0, A=D, RATE=2*D, THRESH=3*D};
constexpr std::array<I,W> empty{};
enum Mode {Full=0, Patch=1, Shortcut=2};

I even(I x, I divisor) {
    I z=std::abs(x);
    I q=z/divisor;
    I r=z%divisor;
    q+=(2*r>divisor || (2*r==divisor && (q&1)));
    return x<0 ? -q : q;
}

bool graph(const I* g) {
    for(int j=0;j<D;++j)
        if(g[j]<-1 || g[j]>=D || g[j]==j) return false;
    return true;
}

I penalty(const I* prev, int src) {
    return src<0 ? 0 : even(prev[A+src],2);
}

bool beats(I a, int i, I b, int j) {
    return a>b || (a==b && i<j);
}

void tick(const Byte* x,const I* g,const I* prev,I* out) {
    Row value{};
    std::array<int,K> top{};
    int k=0;
    for (int j=0;j<D;++j) {
        out[j]=even(prev[j],2)+x[j]*(Q/2);
        value[j]=out[j]-penalty(prev,g[j])-prev[THRESH+j];
        if(value[j]<=0) continue;
        if(k==K && !beats(value[j],j,value[top[K-1]],top[K-1])) continue;
        int a=std::min(k,K-1);
        for(;a>0 && beats(value[j],j,value[top[a-1]],top[a-1]);--a)
            top[a]=top[a-1];
        top[a]=j;
        if(k<K) ++k;
    }
    std::fill(out+A,out+RATE,0);
    for(int a=0;a<k;++a) out[A+top[a]]=value[top[a]];
    for(int j=0;j<D;++j) {
        I r=even(3*prev[RATE+j],4)+(out[A+j]>0 ? Q/4 : 0);
        out[RATE+j]=r;
        out[THRESH+j]=std::clamp(prev[THRESH+j]+even(r-K*Q/D,4),0,Q);
    }
}

// Preconditions: prev is unchanged and old state is the true output for g0.
// All channels not in changed[] have exactly the old score.
bool affected(const I* row,const I* prev,const I* g0,const I* g1,const Row& changed,int n) {
    int at=-1, count=-1;
    for(int j=0;j<n;++j) {
        int i=changed[j];
        I p0=penalty(prev,g0[i]), p1=penalty(prev,g1[i]);
        if(p1==p0) continue;
        if(row[A+i]>0) return true;
        if(p1>p0) continue;
        I v=row[EMA+i]-prev[THRESH+i]-p1;
        if(v<=0) continue;
        if(count<0) {
            count=0;
            for(int z=0;z<D;++z) if(row[A+z]>0) {
                ++count;
                if(at<0 || beats(row[A+at],at,row[A+z],z)) at=z;
            }
        }
        if(count<K || beats(v,i,row[A+at],at)) return true;
    }
    return false;
}

bool valid_state(const I* row) {
    int active=0;
    for(int i=0;i<W;++i) {
        if(row[i]<0 || row[i]>Q) return false;
        if(i>=A && i<RATE && row[i]) ++active;
    }
    return active<=K;
}
} // namespace

extern "C" int replay(const Byte* raw,int raw_n,const I* lengths,int episodes,
                      const I* g0,int d0,const I* g1,int d1,I* data,int count,
                      int mode,I* stats,int fields) noexcept {
    if(!raw || !lengths || !g0 || !g1 || !data || !stats ||
       fields!=6 || d0!=D || d1!=D || raw_n<=0 || raw_n>LIMIT*D ||
       raw_n%D || count!=4*raw_n || episodes<=0 || episodes>raw_n/D ||
       mode<Full || mode>Shortcut || !graph(g0) || !graph(g1)) return 1;
    int rows=0;
    for(int e=0;e<episodes;++e) {
        if(lengths[e]<=0 || lengths[e]>512 || lengths[e]>raw_n/D-rows) return 2;
        rows+=lengths[e];
    }
    if(rows!=raw_n/D) return 3;
    for(int i=0;i<raw_n;++i) if(raw[i]>1) return 4;
    Row changed{};
    int n=0;
    for(int j=0;j<D;++j) if(g0[j]!=g1[j]) changed[n++]=j;
    std::fill(stats,stats+fields,0);
    if(mode!=Full && !n) return 0; // no old numerical cells accessed
    if(mode!=Full) for(int i=0;i<rows;++i)
        if(!valid_state(data+i*W)) return 5;
    int first=0;
    for(int e=0;e<episodes;++e) {
        const I* prev=empty.data();
        std::array<I,W> old{};
        bool dirty=false;
        int end=first+lengths[e];
        for(int i=first;i<end;++i) {
            I* row=data+i*W;
            if(mode==Shortcut) {
                // Deliberately stale. Recompute only the affected score, with old
                // previous state, no competing channels and no propagation.
                std::array<I,W> original;
                std::copy_n(row,W,original.data());
                for(int j=0;j<n;++j) {
                    int c=changed[j];
                    if(penalty(prev,g1[c])!=penalty(prev,g0[c]))
                        row[A+c]=std::max(0,row[c]-penalty(prev,g1[c])-prev[THRESH+c]);
                }
                old=original;
                prev=old.data();
                continue;
            }
            if(mode==Full) {
                tick(raw+i*D,g1,prev,row);
                stats[1]++;
            } else {
                bool need=dirty;
                if(!dirty) {
                    stats[0]++;
                    need=affected(row,prev,g0,g1,changed,n);
                    stats[2]+=need;
                }
                if(need) {
                    std::array<I,W> next;
                    tick(raw+i*D,g1,prev,next.data());
                    stats[1]++;
                    bool changed_output=!std::equal(next.begin()+A,next.begin()+RATE,row+A);
                    if(!dirty && !changed_output) return 6;
                    stats[3]+=changed_output;
                    dirty=!std::equal(next.begin()+A,next.end(),row+A);
                    stats[4]+=!dirty;
                    std::copy_n(next.data(),W,row);
                }
            }
            prev=row;
        }
        if(dirty) stats[5]++;
        first=end;
    }
    return 0;
}
