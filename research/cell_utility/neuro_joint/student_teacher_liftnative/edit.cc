// Bounded Q24 reference. This binary accepts only the documented small integer system.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <iostream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>
using namespace std;
using I=int64_t;
constexpr int W=85, M=39, D=3, N=5;
constexpr I Q=I(1)<<24, B=8*Q;
using Vec=array<I,W>;
using X=array<I,D>;
using Support=array<int,D>;
struct Row { Vec x; I y; };
using System=array<Row,M>;
void require(bool ok) { if (!ok) throw runtime_error("invalid size, bounds, or solution"); }
I read_int(I low,I high) {
    I x;
    require(bool(cin>>x) && low<=x && x<=high);
    return x;
}
I dot(const Vec &a,const Vec &b) {
    I value=0;
    for (int i=0;i<W;++i) value+=a[i]*b[i];
    return value;
}
I floor_div(I n,I d) {
    require(d!=0);
    return n/d-I(n%d!=0 && ((n<0)!=(d<0)));
}

// All inputs satisfy |x|<=4, |weight|<=2^27, |delta|<=2^28. Dot and interval
// bounds are below 2^38. Multiplication by a step in cyclic() stays below 2^40.
struct Solver {
    const System &a;
    Vec base;
    array<I,M> need{};
    array<uint64_t,W> masks{};
    uint64_t missing=0;
    vector<int> active;
    int depth=0;
    I best=2*B+1;
    Support chosen{},candidate{};
    I nodes=0;
    X witness{};
    Solver(const System &rows,const Vec &w):a(rows),base(w) {
        for (int r=0;r<M;++r) {
            need[r]=a[r].y-dot(a[r].x,base);
            if (need[r]>0) missing|=uint64_t(1)<<r;
            for (int j=0;j<W;++j) if (a[r].x[j]) masks[j]|=uint64_t(1)<<r;
        }
        for (int j=0;j<W;++j) if (masks[j]) active.push_back(j);
    }
    bool feasible(X lo,X hi,int level=0) {
        require(++nodes<=1000000 && level<=96);
        for (int pass=0;pass<8;++pass) {
            bool change=false;
            for (int r=0;r<M;++r) {
                X term{};
                I total=0;
                for (int j=0;j<depth;++j) {
                    I x=a[r].x[candidate[j]];
                    term[j]=x*(x>0 ? hi[j]:lo[j]);
                    total+=term[j];
                }
                if (total<need[r]) return false;
                for (int j=0;j<depth;++j) {
                    I x=a[r].x[candidate[j]];
                    if (!x) continue;
                    I z=need[r]-total+term[j];
                    if (x>0) {
                        I lower=-floor_div(-z,x);
                        if (lower>lo[j]) { change=true; lo[j]=lower; }
                    } else {
                        I upper=floor_div(z,x);
                        if (upper<hi[j]) { change=true; hi[j]=upper; }
                    }
                    if (lo[j]>hi[j]) return false;
                }
            }
            if (!change) break;
        }
        int axis=0;
        for (int j=0;j<depth;++j) {
            witness[j]=clamp(I(0),lo[j],hi[j]);
            if (hi[j]-lo[j]>hi[axis]-lo[axis]) axis=j;
        }
        bool ok=true;
        for (int r=0;r<M;++r) {
            I sum=0;
            for (int j=0;j<depth;++j) sum+=a[r].x[candidate[j]]*witness[j];
            if (sum<need[r]) { ok=false; break; }
        }
        if (ok) return true;
        if (lo[axis]==hi[axis]) return false;
        I split=lo[axis]+(hi[axis]-lo[axis])/2;
        X sub=hi;
        sub[axis]=split;
        if (feasible(lo,sub,level+1)) return true;
        lo[axis]=split+1;
        return feasible(lo,hi,level+1);
    }
    bool inside(I radius) {
        X low{},high{};
        for (int j=0;j<depth;++j) {
            I z=base[candidate[j]];
            low[j]=max(-radius,-B-z);
            high[j]=min(radius,B-z);
        }
        return feasible(low,high);
    }
    void inspect() {
        I min_radius=0;
        for (uint64_t bits=missing;bits;bits&=bits-1) {
            int r=countr_zero(bits);
            I norm=0;
            for (int j=0;j<depth;++j) norm+=abs(a[r].x[candidate[j]]);
            require(norm>0);
            min_radius=max(min_radius,(need[r]+norm-1)/norm);
            if (min_radius>=best) return;
        }
        I low=min_radius-1,high=best-1;
        if (!inside(high)) return;
        while (high-low>1) {
            I mid=(high+low)/2;
            if (inside(mid)) high=mid;
            else low=mid;
        }
        best=high;
        chosen=candidate;
    }
    void walk(int slot,int pos,uint64_t mask) {
        if (slot==depth) {
            if (!(missing&~mask)) inspect();
            return;
        }
        for (int i=pos;i<=int(active.size())-(depth-slot);++i) {
            int j=active[i];
            candidate[slot]=j;
            walk(slot+1,i+1,mask|masks[j]);
        }
    }
    Vec solve() {
        if (!missing) return base;
        for (depth=1;depth<=D;++depth) {
            walk(0,0,0);
            if (best<=2*B) break;
        }
        require(depth<=D);
        candidate=chosen;
        X lo{},hi{};
        for (int j=0;j<depth;++j) {
            I z=base[candidate[j]];
            lo[j]=max(-best,-B-z);
            hi[j]=min(best,B-z);
        }
        // Canonical witness. Minimize consecutive absolute deltas in the chosen support.
        for (int j=0;j<depth;++j) {
            I low=-1,high=best;
            while (high-low>1) {
                I mid=(low+high)/2;
                X l=lo,h=hi;
                l[j]=max(l[j],-mid);
                h[j]=min(h[j],mid);
                if (l[j]<=h[j] && feasible(l,h)) high=mid;
                else low=mid;
            }
            lo[j]=max(lo[j],-high);
            hi[j]=min(hi[j],high);
            require(feasible(lo,hi));
            lo[j]=hi[j]=witness[j];
        }
        Vec result=base;
        for (int j=0;j<depth;++j) result[candidate[j]]+=lo[j];
        for (const auto &row : a) require(dot(row.x,result)>=row.y);
        return result;
    }
};

Vec cyclic(const System &a,Vec base) {
    for (int pass=0;pass<100;++pass) {
        bool done=true;
        for (const auto &row : a) {
            I z=row.y-dot(row.x,base);
            if (z<=0) continue;
            I norm=dot(row.x,row.x);
            require(norm>0);
            I step=(z+norm-1)/norm;
            for (int j=0;j<W;++j) base[j]=clamp(base[j]+step*row.x[j],-B,B);
            done=false;
        }
        if (done) break;
    }
    return base;
}

struct Stats { Vec x; I count,yes; };
using Matrix=array<array<double,W>,W>;
struct Moments {
    Matrix gram{};
    array<double,W> rhs{};
    explicit Moments(const vector<Stats> &data) {
        for (const auto &row : data) {
            for (int j=0;j<W;++j) if (row.x[j]) {
                rhs[j]+=row.x[j]*row.yes;
                for (int k=0;k<=j;++k) gram[j][k]+=row.count*row.x[j]*row.x[k];
            }
        }
        for (int j=0;j<W;++j) gram[j][j]+=4;
    }
    Vec solve(const Vec &base) const {
        Matrix m=gram;
        auto u=rhs;
        for (int i=0;i<W;++i) {
            u[i]+=4.0*base[i]/Q;
            for (int j=0;j<=i;++j) {
                double t=m[i][j];
                for (int k=0;k<j;++k) t-=m[i][k]*m[j][k];
                m[i][j]=(j==i ? sqrt(t):t/m[j][j]);
            }
            for (int j=0;j<i;++j) u[i]-=m[i][j]*u[j];
            u[i]/=m[i][i];
        }
        Vec result{};
        for (int i=W-1;i>=0;--i) {
            for (int j=i+1;j<W;++j) u[i]-=m[j][i]*u[j];
            u[i]/=m[i][i];
            require(isfinite(u[i]) && abs(u[i])<=8.0);
            result[i]=I(nearbyint(u[i]*Q));
        }
        return result;
    }
};

using Clock=chrono::steady_clock;
I cpu() {
    timespec t;
    require(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0);
    return t.tv_sec*1000000000LL+t.tv_nsec;
}
template<typename F>
void bench(const string &name,F fn,int repeat) {
    Vec initial=fn();
    cout<<name;
    for (I part : initial) cout<<' '<<part;
    for (int i=0;i<7;++i) {
        auto start=Clock::now();
        I t0=cpu();
        for (int j=0;j<repeat;++j) {
            asm volatile("" ::: "memory");
            Vec result=fn();
            require(result==initial);
        }
        I elapsed=cpu()-t0;
        auto wall=chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count();
        cout<<' '<<elapsed<<' '<<wall;
    }
    cout<<'\n';
}
int main() {
    System a;
    int repeat=read_int(1,128);
    for (auto &row : a) {
        for (auto &v : row.x) v=read_int(-4,4);
        row.y=read_int(0,1);
    }
    vector<Stats> data(read_int(1,384));
    I total=0;
    for (auto &item : data) {
        for (auto &v : item.x) v=read_int(-4,4);
        item.count=read_int(1,384);
        item.yes=read_int(0,item.count);
        total+=item.count;
    }
    require(total==4224);
    auto moments=Moments(data);
    for (int i=0;i<N;++i) {
        Vec w;
        for (I &v : w) v=read_int(-B,B);
        bench("sparse",[&]{return Solver(a,w).solve();},repeat);
        bench("cyclic",[&]{return cyclic(a,w);},repeat);
        bench("ridge",[&]{return Moments(data).solve(w);},repeat);
        bench("reuse",[&]{return moments.solve(w);},repeat);
    }
}
