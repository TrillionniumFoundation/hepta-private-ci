// Independent cross-check of all full-interval action bounds.
// Dense rectangular layout; constant term formed at zero continuation, then
// a shifted and clipped continuation. Signed upward division uses floor
// on the opposite sign. The aggregate is a discount from the pure sum.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>
#include <map>
#include <utility>
using Int = std::int64_t;
using Wide = __int128_t;
static constexpr Int MAXU = Int(4) << 24;
static inline Int ceildiv(Wide x, Int d) {
    return x < 0 ? -Int((-x)/d) : Int((x+d-1)/d);
}

struct Location {
    Int bound;
    int first;
    int last;
};

template<bool upper, bool affine=false>
void compute(int horizon, int n, int eps, const int *ptr,
                          const int *next, const Int *cash, Int *out, int right=0) {
    const Int den_e = right ? 1000000 : 10000;
    if (!right) right=n;
    assert(n >= 2 && n <= 16384 && (2*MAXU) % n == 0);
    assert(right >= 2 && n%right==0 && n*right<=1024*1024);
    const int ratio=n/right;
    assert(horizon > 0 && horizon <= 40 && eps >= 0 && eps <= den_e);
    const int side = right+1;
    const int square = (n+1)*side;
    const Int step = 2*MAXU/n;
    std::vector<Int> grid(n+1), zero(square), sums(square), least(square);
    std::vector<Location> pair(n+1), high(side);
    for (int i=0; i<=n; ++i) grid[i] = step*i-MAXU;
    for (int i=0; i<=n; ++i)
        for (int j=(i+ratio-1)/ratio; j<side; ++j)
            zero[i*side+j] = std::clamp(Int(0), grid[i], grid[j*ratio]);
    std::vector<std::vector<Int>> tail(27, zero), cur(27, zero);
    for (int when=horizon; when-->0;) {
        int slot = when%4;
        for (int b=0; b<3; ++b) for (int state=0; state<9; ++state) {
            int row = 9*slot + state;
            int m = ptr[row+1] - ptr[row];
            assert(m >= 1 && m <= 305);
            auto &best = cur[9*b+state];
            // At the last slot, one vs two remaining rights are indistinguishable.
            if (slot==3 && b==2) {
                best = cur[9+state];
                for (int a=0;a<(state?3:1);++a) {
                    int p=81*when+9*state+3*b+a;
                    out[p]=out[p-3];
                }
                continue;
            }
            best = zero;
            for (int action=0; action<3; ++action) {
                if (action!=0 && (state==0 || b==0)) continue;
                int after = slot==3 ? 2 : (b - (action!=0));
                std::fill(sums.begin(), sums.end(), 0);
                std::fill(least.begin(), least.end(), 16*MAXU);
                // Merge identical events for a single action, retaining multiplicity.
                std::map<std::pair<int,Int>,int> atoms;
                for (int e=ptr[row]; e<ptr[row+1]; ++e) {

                    Int r = action==0 ? 0 : cash[2*e+action-1];
                    assert(0 <= next[e] && next[e] < 9 && -2*MAXU <= r && r <= 2*MAXU);
                    ++atoms[{next[e],r}];
                }
                for (const auto &[atom,count] : atoms) {
                    const auto &table = tail[9*after+atom.first];
                    Int r = atom.second;
                    for (int j=0; j<=n; ++j) {
                        const Int a = std::clamp(16*(grid[j]-r), -15*MAXU, 15*MAXU);
                        const Int p = 15*MAXU + a;
                        int u = int(p/(15*step));
                        pair[j] = {a, u, u + (p%(15*step) != 0)};
                    }
                    for (int j=0; j<side; ++j) {
                        Int a=pair[j*ratio].bound;
                        Int p=15*MAXU+a;
                        int u=int(p/(15*step*ratio));
                        high[j]={a,u,u+(p%(15*step*ratio)!=0)};
                    }
                    for (int l=0; l<n; ++l) {
                        auto a=pair[l];
                        // For h<=0, stopping achieves h exactly. No action improves it.
                        for (int h=std::max(right/2,l/ratio)+1; h<side; ++h) {
                            auto d=high[h];
                            Int shift = 16*std::clamp(r, grid[l], grid[h*ratio])
                                - std::clamp(Int(0), a.bound, d.bound);
                            Int f = upper ? d.bound : a.bound;
                            if (d.bound <= 0) f=d.bound;
                            else if (a.bound < d.bound) {
                                for (int i=a.first; i<=a.last; ++i)
                                    for (int j=d.first; j<=d.last; ++j) {
                                        if (i>j*ratio) continue;
                                        if constexpr(affine) {
                                            // Bound C_{A,D}(X) by affine functions of C_{u,v}(X).
                                            // Here u,v,A,D and y use 15 times the integer unit.
                                            Int u=15*grid[i], v=15*grid[j*ratio];
                                            Int p=std::max(a.bound,u), q=std::min(d.bound,v);
                                            Int y=15*table[i*side+j];
                                            if constexpr(upper) {
                                                if (y<q) {
                                                    // q>y>=u and d>=p. Product fits signed 64 bits.
                                                    Int den=q-u;
                                                    Int num=(y-u)*(d.bound-p);
                                                    f=std::min(f,p+(num+den-1)/den);
                                                }
                                            } else {
                                                if (y>p) {
                                                    // v>=y>p and q>=a.
                                                    Int den=v-p;
                                                    Int num=(y-p)*(q-a.bound);
                                                    f=std::max(f,a.bound+num/den);
                                                }
                                            }
                                        } else if constexpr(upper) {
                                            Int penalty=std::max({Int(0),a.bound-15*grid[i],
                                                                  d.bound-15*grid[j*ratio]});
                                            f=std::min(f, 15*table[i*side+j]+penalty);
                                        } else {
                                            Int penalty=std::max({Int(0),15*grid[i]-a.bound,
                                                                  15*grid[j*ratio]-d.bound});
                                            f=std::max(f, 15*table[i*side+j]-penalty);
                                        }
                                    }
                            }
                            Int val = shift+f;
                            assert(16*grid[l] <= val && val <= 16*grid[h*ratio]);
                            int k = l*side+h;
                            sums[k]+=val*count;
                            least[k]=std::min(least[k],val);
                        }
                    }
                }
                for (int l=0; l<n; ++l) for (int h=std::max(right/2,l/ratio)+1; h<side; ++h) {
                    int k=l*side+h;
                    Wide regret=Wide(sums[k])-Wide(m)*least[k];
                    Wide raw = Wide(den_e)*sums[k]-Wide(eps)*regret;
                    Int value=upper ? ceildiv(raw,16LL*den_e*m) : -ceildiv(-raw,16LL*den_e*m);
                    best[k]=std::max(best[k], value);
                    if (l==0 && h==right) out[81*when+9*state+3*b+action]=value;
                }
            }
        }
        tail.swap(cur);
    }
}

extern "C" void verify_dp(int t, int n, int eps, const int *ptr, const int *s, const Int *r, Int *out) {
    compute<true>(t,n,eps,ptr,s,r,out);
}
extern "C" void witness_dp(int t, int n, int eps, const int *ptr, const int *s, const Int *r, Int *out) {
    compute<false>(t,n,eps,ptr,s,r,out);
}
extern "C" void affine_upper(int t, int n, int eps, const int *ptr, const int *s, const Int *r, Int *out) {
    compute<true,true>(t,n,eps,ptr,s,r,out);
}
extern "C" void affine_lower(int t, int n, int eps, const int *ptr, const int *s, const Int *r, Int *out) {
    compute<false,true>(t,n,eps,ptr,s,r,out);
}

extern "C" void sparse_upper(int t, int n, int eps, const int *ptr, const int *s, const Int *r, Int *out, int width) {
    compute<true,true>(t,n,eps,ptr,s,r,out,width);
}
extern "C" void sparse_lower(int t, int n, int eps, const int *ptr, const int *s, const Int *r, Int *out, int width) {
    compute<false,true>(t,n,eps,ptr,s,r,out,width);
}
