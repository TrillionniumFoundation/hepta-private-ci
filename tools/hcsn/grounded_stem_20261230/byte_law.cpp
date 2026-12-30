// Causal exclusion coder. The model never receives a pointer to the input stream.
#include "byte_law_weights.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstddef>
#include <iomanip>
#include <iostream>
#include <memory>
#include <stdexcept>

namespace {
using std::array;
constexpr int order = 8, limit = 32768;
enum Arm { U, KT0, KT1, C, D, Q, H, TH, HT, EMA, S_HT, S_H, S_TH, S_EMA, S_Q, Total };
constexpr const char *labels[] = {"uniform", "kt0", "kt1", "ppm_c", "ppm_d", "counts",
                                   "h", "theta", "ht", "ema", "share_ht", "share_h",
                                   "share_theta", "share_ema", "share_counts"};
using Row = array<double, 256>;
using Law = array<Row, Total>;
constexpr int first = S_HT, mix_count = Total-first;
static_assert(std::size(labels)==Total && std::size(weights::theta_decay)==15);

struct Reliability {
    int reached = 0, novel = 0;
    double a=.5, b=.5, fast=.5, slow=.5;
    array<double, 15> theta;
    Reliability() { theta.fill(.5); }

    double h() const {
        using namespace weights;
        return std::clamp((b-equilibrium[0]) / (equilibrium[1]-equilibrium[0]), 0., 1.);
    }
    double th() const {
        double y=0;
        for (size_t j=0; j<theta.size(); j++) y+=theta[j]*weights::theta_weight[j];
        return y;
    }
    void step(int r) {
        using namespace weights;
        reached++;
        novel+=r;
        b=decay_b[0]*b+cross_term[r]*a+offset_b[r];
        a=decay_a[r]*a+offset_a[r];
        for (size_t j=0; j<theta.size(); j++) theta[j]=theta_decay[j]*theta[j]+(1-theta_decay[j])*r;
        fast=std::exp(-.15)*fast+(1-std::exp(-.15))*r;
        slow=std::exp(-1./64)*slow+(1-std::exp(-1./64))*r;
    }
};

struct Share {
    int k;
    array<int,4> arms;
    array<double,4> weight;
    explicit Share(int arm): k(arm==Q ? 3:4), arms{C,D,Q,arm} { weight.fill(1./k); }

    void readout(Law& p, int out) const {
        for (int i=0;i<k;i++)
            for (int x=0;x<256;x++) p[out][x]+=weight[i]*p[arms[i]][x];
    }
    void step(const Law& p, int out, int x, int t) {
        double alpha=1./(t+1);
        for (int i=0;i<k;i++)
            weight[i]=(1-alpha)*weight[i]*p[arms[i]][x]/p[out][x]+alpha/k;
    }
};

struct Node { int child=0, sibling=0, key=0, entry=0; };
struct Entry { int next=0, key=0, count=0; };

struct Model {
    // Zero is root and also a null link. Reversed suffixes share trie prefixes.
    array<Node, 1+order*(limit+1)> nodes{};
    array<Entry, 1+(order+1)*limit> entries{};
    int n_nodes=1, n_entries=1, history[order]{}, active[order+1]{};
    int used=0, depth=0;
    Reliability groups[order+1][16][9][2];
    array<Reliability*, order+1> reached{};
    array<int, 256> owner{};
    array<Share, mix_count> mix{Share(HT),Share(H),Share(TH),Share(EMA),Share(Q)};
    Law p{};
    bool pending=false;

    int child(int parent, int key) {
        auto& head=nodes[parent].child;
        for(int j=head;j;j=nodes[j].sibling) if(nodes[j].key==key) return j;
        if(n_nodes>=int(nodes.size())) throw std::length_error("node capacity");
        nodes[n_nodes]={0,head,key,0};
        head=n_nodes++;
        return head;
    }
    void increment(int id, int key) {
        auto& head=nodes[id].entry;
        for(int j=head;j;j=entries[j].next)
            if(entries[j].key==key) { entries[j].count++; return; }
        if(n_entries>=int(entries.size())) throw std::length_error("count capacity");
        entries[n_entries]={head,key,1};
        head=n_entries++;
    }
    void kt(int id, Row& out) const {
        int n=0;
        for(int j=nodes[id].entry;j;j=entries[j].next) n+=entries[j].count;
        out.fill(.5/(n+128));
        for(int j=nodes[id].entry;j;j=entries[j].next)
            out[entries[j].key]=(entries[j].count+.5)/(n+128);
    }

    const Law& predict() {
        if(pending || used>=limit) throw std::logic_error("invalid prediction order");
        pending=true;
        depth=std::min(used,order);
        for(int k=1;k<=depth;k++) active[k]=child(active[k-1],history[k-1]);
        for (auto& row:p) row.fill(0.);
        p[U].fill(1./256);
        kt(0,p[KT0]);
        if(depth) kt(active[1],p[KT1]); else p[KT1]=p[U];
        array<double, first> mass{}, esc{};
        mass.fill(1.);
        reached.fill(nullptr);
        owner.fill(-1);
        int left=256;
        for (int k=depth;k>=0 && left;k--) {
            int head=nodes[active[k]].entry, n=0, types=0;
            for(int j=head;j;j=entries[j].next) if(owner[entries[j].key]<0) {
                n+=entries[j].count;
                types++;
            }
            if(!n) continue;
            left-=types;
            if(left) {
                auto& g=groups[k][std::bit_width(unsigned(n))-1]
                                  [std::bit_width(unsigned(types))-1][n==types];
                reached[k]=&g;
                esc[C]=double(types)/(types+n);
                esc[D]=.5*types/n;
                esc[Q]=(g.novel+8*esc[D])/(g.reached+8);
                esc[H]=.9*esc[Q]+.1*g.h();
                esc[TH]=.8*esc[Q]+.2*g.th();
                esc[HT]=.7*esc[Q]+.1*g.h()+.2*g.th();
                esc[EMA]=.7*esc[Q]+.1*g.fast+.2*g.slow;
            } else esc.fill(0.);
            for(int j=head;j;j=entries[j].next) {
                auto e=entries[j];
                if(owner[e.key]>=0) continue;
                owner[e.key]=k;
                p[C][e.key]=mass[C]*(1-esc[C])*e.count/n;
                double relative=(e.count-.5)/(n-.5*types);
                for(int i=D;i<first;i++) p[i][e.key]=mass[i]*(1-esc[i])*relative;
            }
            for (int i=C;i<first;i++) mass[i]*=esc[i];
        }
        if(left) for (int i=C;i<first;i++)
            for(int x=0;x<256;x++) if(owner[x]<0) p[i][x]=mass[i]/left;
        for(int j=0;j<mix_count;j++) mix[j].readout(p,first+j);
        return p;
    }
    void observe(int x) {
        if(!pending || x<0 || x>255) throw std::logic_error("invalid update order");
        pending=false;
        for(int j=0;j<mix_count;j++) mix[j].step(p,first+j,x,used+1);
        for(int k=depth;k>=0;k--) {
            if(reached[k] && owner[x]<=k) reached[k]->step(owner[x]!=k);
            increment(active[k],x);
        }
        for(int j=order-1;j>0;j--) history[j]=history[j-1];
        history[0]=x;
        used++;
    }
};
static_assert(sizeof(Model)+65536 <= 12u*1024*1024);

struct Audit {
    array<double,Total> bits{};
    array<int,Total> hits{};
    array<int,Total> argmax{};
    double residual=0, variation=0;
    array<double,4> share_weight{};
    void check(const Model& m) {
        for(int j=0;j<Total;j++) {
            const Row& r=m.p[j];
            double sum=0.;
            int best=0;
            for (int i=0;i<256;i++) {
                double prob=r[i];
                if(!(prob>0 && prob<=1 && std::isfinite(prob))) throw std::logic_error("support");
                sum+=prob;
                if(prob>r[best]) best=i;
            }
            residual=std::max(residual,std::abs(sum-1));
            if(residual>1e-10) throw std::logic_error("normalization");
            argmax[j]=best;
        }
    }
    void score(const Model& m,int x) {
        for(int j=0;j<Total;j++) {
            bits[j]-=std::log2(m.p[j][x]);
            hits[j]+=argmax[j]==x;
        }
        for(int i=0;i<256;i++) variation+=std::abs(m.p[HT][i]-m.p[Q][i])*.5;
        for(int j=0;j<4;j++) share_weight[j]+=m.mix[0].weight[j];
    }
    void summary(const Model& m) const {
        int n=m.used;
        if(!n) throw std::logic_error("empty stream");
        std::cout<<std::setprecision(17)<<"{\"n\":"<<n<<",\"model_bytes\":"<<sizeof(Model)
                 <<",\"contexts\":"<<m.n_nodes<<",\"transitions\":"<<m.n_entries-1
                 <<",\"max_mass_error\":"<<residual<<",\"ht_counts_mean_tv\":"<<variation/n
                 <<",\"share_ht_mean_weights\":[";
        for (int j=0;j<4;j++) std::cout<<(j?",":"")<<share_weight[j]/n;
        std::cout<<"],\"arms\":{";
        for(int j=0;j<Total;j++) {
            std::cout<<(j?",":"")<<'"'<<labels[j]<<"\":{\"bits\":"<<bits[j]<<",\"correct\":"<<hits[j];
            if(j>=first) {
                const auto& s=m.mix[j-first];
                double best=1e100;
                for(int k=0;k<s.k;k++) best=std::min(best,bits[s.arms[k]]);
                double bound=std::log2(s.k*n);
                if(bits[j]-best>bound+1e-6) throw std::logic_error("length guarantee");
                std::cout<<",\"excess_bits\":"<<bits[j]-best<<",\"bound_bits\":"<<bound;
            }
            std::cout<<'}';
        }
        std::cout<<"}}\n";
    }
};
}

#ifndef BYTE_LAW_TEST
int main() {
    auto model=std::make_unique<Model>();
    Audit audit;
    // A terminal EOF probe may prepare one unused distribution but never updates weights.
    while(model->used<limit) {
        model->predict();
        audit.check(*model);
        int x=std::cin.get();
        if(x==std::char_traits<char>::eof()) break;
        audit.score(*model,x);
        model->observe(x);
    }
    if(std::cin.bad() || std::cin.peek()!=std::char_traits<char>::eof()) return 2;
    audit.summary(*model);
}
#endif
