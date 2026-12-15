// Exact enumeration of the first choices and the price-constrained future rule.
// The two four-request parts are temporary computation tables, not hard budgets.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <vector>

namespace {
constexpr int K = 48;
constexpr int N = 17;
constexpr int T = N*N*N*N;
constexpr int G = 625;
constexpr double neg = -std::numeric_limits<double>::infinity();
using Code = std::int64_t;
struct Route { int index[4]; int id; };
struct Menu { int cost, first; std::vector<Route> paths; };
struct alignas(64) Choice {
    double x[K], y[K];
    int code[K];
    double fixed;
    int fixed_code;
};
struct alignas(64) Plan {
    double x[K], y[K];
    Code code[K];
    int stamp;
};
struct Input {
    double x[4*N][K], y[4*N][K], mid[4*N];
};

void enter(Input& a, const double* mid, const double* forecast,
           const double* realized, int off) {
    for (int i=0; i<4*N; ++i) {
        a.mid[i]=mid[off+i];
        for (int k=0; k<K; ++k) {
            int j=k*8*N+off+i;
            a.x[i][k]=a.mid[i]+forecast[j];
            a.y[i][k]=a.mid[i]+realized[j];
        }
    }
}

inline void evaluate(Choice& c, const Menu& m, const Input& a) {
    c.fixed=neg;
    std::fill_n(c.x, K, neg);
    for (const auto& r: m.paths) {
        int i=r.index[0], j=r.index[1], l=r.index[2], t=r.index[3];
        double fixed=(a.mid[i]+a.mid[j])+(a.mid[l]+a.mid[t]);
        if (fixed>c.fixed) {
            c.fixed=fixed;
            c.fixed_code=r.id;
        }
        for (int k=0; k<K; ++k) {
            double u=(a.x[i][k]+a.x[j][k])+(a.x[l][k]+a.x[t][k]);
            if (u>c.x[k]) {
                c.x[k]=u;
                c.y[k]=(a.y[i][k]+a.y[j][k])+(a.y[l][k]+a.y[t][k]);
                c.code[k]=r.id;
            }
        }
    }
}

struct Engine {
    std::vector<Menu> menus;
    std::array<std::vector<int>,G> firsts;
    std::map<int,std::vector<int>> prices;
    std::vector<Choice> left, right;
    std::array<Plan,G> buffer;
    Engine(const int* cost, const int* first) {
        std::map<std::pair<int,int>,std::vector<Route>> data;
        for (int t=0; t<T; ++t) {
            Route r;
            r.id=t;
            int price=0, a=0, d=t;
            for (int i=3; i>=0; --i) {
                int p=d%N;
                d/=N;
                r.index[i]=i*N+p;
                price+=cost[p];
                a=5*a+first[p];
            }
            data[{price,a}].push_back(r);
        }
        for (auto& it: data) {
            int price=it.first.first, a=it.first.second, id=int(menus.size());
            firsts[a].push_back(id);
            prices[price].push_back(id);
            menus.push_back({price,a,std::move(it.second)});
        }
        left.resize(menus.size());
        right.resize(menus.size());
    }

    int serve(int price, const double* mid, const double* forecast, const double* realized,
              int* locked, int* initial, double* value, Code* stats) {
        Input a, b;
        enter(a,mid,forecast,realized,0);
        enter(b,mid,forecast,realized,4*N);
        std::vector<const std::vector<int>*> other(menus.size(), nullptr);
        for (auto& row: prices) {
            auto complement=prices.find(price-row.first);
            if (complement==prices.end()) continue;
            for (int id: row.second) {
                other[id]=&complement->second;
                evaluate(left[id],menus[id],a);
                evaluate(right[id],menus[id],b);
            }
        }
        for (auto& plan: buffer) plan.stamp=-1;
        double best=neg, best_realized=neg;
        Code path=-1, candidates=0, frontiers=0, complete=0;
        int head_left=-1, head_right=-1;
        int touched[G];
        for (int l=0; l<G; ++l) {
            int count=0;
            for (int i: firsts[l]) {
                if (!other[i]) continue;
                const Choice& x=left[i];
                for (int j: *other[i]) {
                    const Choice& y=right[j];
                    int r=menus[j].first;
                    ++frontiers;
                    complete+=Code(menus[i].paths.size())*menus[j].paths.size();
                    double fixed=x.fixed+y.fixed;
                    Code tag=Code(x.fixed_code)*T+y.fixed_code;
                    if (fixed>best || (fixed==best && tag<path)) {
                        best=fixed;
                        path=tag;
                    }
                    Plan& z=buffer[r];
                    if (z.stamp!=l) {
                        z.stamp=l;
                        touched[count++]=r;
                        for (int k=0;k<K;++k) {
                            z.x[k]=x.x[k]+y.x[k];
                            z.y[k]=x.y[k]+y.y[k];
                            z.code[k]=Code(x.code[k])*T+y.code[k];
                        }
                    } else {
                        for (int k=0;k<K;++k) {
                            double u=x.x[k]+y.x[k];
                            Code key=Code(x.code[k])*T+y.code[k];
                            if (u>z.x[k] || (u==z.x[k] && key<z.code[k])) {
                                z.x[k]=u;
                                z.y[k]=x.y[k]+y.y[k];
                                z.code[k]=key;
                            }
                        }
                    }
                }
            }
            for (int t=0; t<count; ++t) {
                ++candidates;
                int r=touched[t];
                const Plan& z=buffer[r];
                double reward=0.;
                for (int k=0; k<K; ++k) reward+=z.y[k];
                if (reward>best_realized) {
                    best_realized=reward;
                    head_left=l;
                    head_right=r;
                }
            }
        }
        if (path<0 || head_left<0) return 1;
        for (int t=7; t>=0; --t) {
            locked[t]=int(path%N);
            path/=N;
        }
        for (int t=0; t<4; ++t) {
            initial[t]=head_left%5;
            initial[t+4]=head_right%5;
            head_left/=5;
            head_right/=5;
        }
        value[0]=best;
        value[1]=best_realized/K;
        stats[0]=complete;
        stats[1]=frontiers;
        stats[2]=candidates;
        return 0;
    }
};
}

extern "C" int eight(int count, const int* cost, const int* first, const int* prices,
                     const double* mid, const double* forecast, const double* realized,
                     int* locked, int* initial, double* value, Code* stats) {
    Engine engine(cost,first);
    for (int n=0; n<count; ++n) {
        int rc=engine.serve(prices[n],mid+n*8*N,forecast,realized,
                            locked+n*8,initial+n*8,value+n*2,stats+n*3);
        if (rc) return rc;
    }
    return 0;
}
