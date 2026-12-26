// Exact signed hitting sets on at most 85 coordinates. Consecutive bits are opposite choices.
#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

namespace {
using Word=std::uint64_t;
struct Mask {
    std::array<Word,3> x{};
    bool empty() const { return (x[0]|x[1]|x[2])==0; }
    int size() const {
        return __builtin_popcountll(x[0])+__builtin_popcountll(x[1])+__builtin_popcountll(x[2]);
    }
    bool has(int k) const { return (x[k>>6]>>(k&63))&1; }
    void add(int k) { x[k>>6]|=Word{1}<<(k&63); }
    void merge(const Mask& b) { for(int i=0;i<3;i++) x[i]|=b.x[i]; }
    Mask without(const Mask& b) const {
        return Mask{{x[0]&~b.x[0],x[1]&~b.x[1],x[2]&~b.x[2]}};
    }
    Mask intersect(const Mask& b) const {
        return Mask{{x[0]&b.x[0],x[1]&b.x[1],x[2]&b.x[2]}};
    }
    bool disjoint(const Mask& b) const {
        return !((x[0]&b.x[0])|(x[1]&b.x[1])|(x[2]&b.x[2]));
    }
};
struct Search {
    Word calls=0,limit=0;
    bool capped=false;
    Mask result{};
    std::array<std::vector<Mask>,86> buffers;
    bool dfs(int level,int room,Mask chosen) {
        if(++calls>limit) { capped=true; return false; }
        auto& edges=buffers[level];
        if(edges.empty()) { result=chosen; return true; }
        if(room==0) return false;
        Mask united{},pack{},pivot{};
        int used=0,smallest=171;
        for(auto row:edges) {
            if(row.empty()) return false;
            if(pack.disjoint(row)) {
                if(++used>room) return false;
                pack.merge(row);
            }
            united.merge(row);
            if(row.size()<smallest) { pivot=row; smallest=row.size(); }
        }
        if(used==room) {
            // Every available position must serve a disjoint clause in this packing.
            united=pack;
            for(auto e:edges) {
                auto row=e.intersect(pack);
                if(row.empty()) return false;
                if(row.size()<smallest) { pivot=row; smallest=row.size(); }
            }
        }
        std::array<int,171> candidates{};
        std::array<int,170> freq{};
        int count=0;
        for(int bit=0;bit<170;bit++) if(pivot.has(bit)) {
            candidates[count++]=bit;
            for(const auto& row:edges) freq[bit]+=row.has(bit);
        }
        std::stable_sort(candidates.begin(),candidates.begin()+count,
                         [&freq](int i,int j){return freq[i]>freq[j];});
        Mask previous{};
        for(int k=0;k<count;k++) {
            int col=candidates[k];
            Mask rejected=previous;
            rejected.add(col^1);
            previous.add(col);
            auto& next=buffers[level+1];
            next.clear();
            bool possible=true;
            for(const auto& row:edges) if(!row.has(col)) {
                auto child=row.intersect(united).without(rejected);
                if(child.empty()) { possible=false; break; }
                next.push_back(child);
            }
            if(!possible) continue;
            auto take=chosen;
            take.add(col);
            if(dfs(level+1,room-1,take)) return true;
            if(capped) return false;
        }
        return false;
    }
};
}

extern "C" int find_signed(const Word* input,int n,int k,Word limit,Word* output) {
    if(n<0||k<0||k>85||!input||!output||!limit) return -2;
    Search search;
    search.limit=limit;
    auto& start=search.buffers[0];
    for(int i=0;i<n;i++) {
        const Word* w=input+3*i;
        if(w[2]>>42) return -2;
        start.push_back(Mask{{w[0],w[1],w[2]}});
    }
    std::stable_sort(start.begin(),start.end(),[](Mask a,Mask b){return a.size()<b.size();});
    bool ok=search.dfs(0,k,Mask{});
    for(int i=0;i<3;i++) output[i]=search.result.x[i];
    output[3]=search.calls;
    return search.capped?-1:int(ok);
}
