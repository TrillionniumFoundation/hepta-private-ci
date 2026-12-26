// Enumerate every distinct action matrix that can still meet both exact-hit floors.
// Only release counts and extrema. No policy is installed from this post-hoc calculation.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <map>
#include <tuple>
#include <vector>

using U=std::uint64_t;
constexpr int MAX_N=63,MAX_M=20,K=5;
static void check(bool x) { if (!x) std::exit(2); }
struct Counts {
    U patterns=0,tables=0;
    void add(U mass) {
        patterns++;
        tables+=mass;
    }
};
std::ostream& operator<<(std::ostream &out,Counts x) {
    return out<<"["<<x.patterns<<","<<x.tables<<"]";
}

struct Option {
    U hit;
    U ones;
    int copies;
};
struct Channel {
    std::vector<Option> values;
    int optimistic=0;
    int slot=0;
};
struct Scan {
    int b=0,c=0,m=0,b_hits=0,c_hits=0,b_score=0;
    U allowed=0,left=0,total=1,patterns=1;
    Channel channels[MAX_M];
    unsigned truth[MAX_N]={};
    int votes[MAX_N][MAX_M]={};
    int base[MAX_N][K]={};
    int scores[MAX_N][MAX_M+1][MAX_M+1]={};
    Counts hit,admitted,better,all;
    int peak=-1,peak_hits=0,peak_after=-1;
    U visited=0;

    void load() {
        std::cin>>b>>c>>m>>b_hits>>c_hits>>b_score;
        check(b>0 && c>0 && b+c<=MAX_N && m>=1 && m<=MAX_M);
        left=(U{1}<<b)-1;
        for(int i=0;i<b+c;i++) {
            std::cin>>truth[i];
            if (truth[i]<(1u<<m)) allowed|=U{1}<<i;
            for (int j=0;j<m;j++) {
                std::cin>>votes[i][j];
                check(votes[i][j]>=0 && votes[i][j]<=16);
            }
            if (i>=b) for (int &q:base[i]) std::cin>>q;
            int need=std::popcount(truth[i]);
            for (int n=0;n<=m;n++) for (int p=0;p<=n;p++) {
                scores[i][n][p]=(n+need)?20000*p/(n+need):10000;
            }
        }
        check(!std::cin.fail());
        for (int j=0;j<m;j++) {
            std::map<U,int> cases;
            U gold=0;
            for (int i=0;i<b+c;i++) if ((truth[i]>>j)&1u) gold|=U{1}<<i;
            for (int t=0;t<=17;t++) {
                U yes=0;
                for (int i=0;i<b+c;i++) if (votes[i][j]>=t) yes|=U{1}<<i;
                cases[yes]++;
            }
            Channel &x=channels[j];
            x.slot=j;
            for (auto [yes,mass]:cases) {
                auto good=allowed&~(yes^gold);
                x.optimistic=std::max(x.optimistic,std::popcount(good));
                x.values.push_back({good,yes,mass});
            }
            check(total<=UINT64_MAX/18);
            total*=18;
            patterns*=cases.size();
        }
        std::sort(channels,channels+m,[](const Channel &x,const Channel &y){
            return std::make_tuple(x.optimistic,x.values.size(),x.slot)<
                   std::make_tuple(y.optimistic,y.values.size(),y.slot);
        });
    }

    U columns[MAX_M]={};
    void finish(U set,U mass) {
        hit.add(mass);
        int a=0,z=0;
        int gains[K]={},balance[K]={};
        for (int i=0;i<b+c;i++) {
            unsigned out=0;
            for (int j=0;j<m;j++) out|=unsigned((columns[j]>>i)&1u)<<j;
            check((out==truth[i])==bool((set>>i)&1u));
            int score=scores[i][std::popcount(out)][std::popcount(out&truth[i])];
            if (i<b) {
                a+=score;
                if (i==b-1 && a<b_score) return;
            } else {
                z+=score;
                for(int k=0;k<K;k++) {
                    int margin=score*16-base[i][k];
                    gains[k]+=margin;
                    balance[k]+=(margin>0)-(margin<0);
                }
            }
        }
        admitted.add(mass);
        peak=std::max(peak,z);
        peak_hits=std::max(peak_hits,std::popcount(set&~left));
        if (*std::min_element(gains,gains+K)<=100*16*c) return;
        better.add(mass);
        if (*std::min_element(balance,balance+K)<=0) return;
        all.add(mass);
        peak_after=std::max(peak_after,z);
    }
    void dfs(int depth,U set,U mass) {
        visited++;
        if (depth==m) return finish(set,mass);
        const auto &x=channels[depth];
        for (auto opt:x.values) {
            U live=set&opt.hit;
            if (std::popcount(live&left)<b_hits || std::popcount(live&~left)<c_hits) continue;
            columns[x.slot]=opt.ones;
            dfs(depth+1,live,mass*opt.copies);
        }
    }
    void print() const {
        std::cout<<"{\"volume\":["<<patterns<<","<<total<<"],\"hits\":"<<hit
                 <<",\"admitted\":"<<admitted<<",\"mean\":"<<better<<",\"all\":"<<all
                 <<",\"highest_score\":"<<peak<<",\"max_hits\":"<<peak_hits
                 <<",\"passing_score\":"<<peak_after<<",\"nodes\":"<<visited<<"}\n";
    }
};
int main() {
    Scan table;
    table.load();
    table.dfs(0,table.allowed,1);
    table.print();
}
