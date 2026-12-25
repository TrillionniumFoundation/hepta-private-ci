#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>

using u64=std::uint64_t;
using u16=std::uint16_t;
using u8=std::uint8_t;

static constexpr u64 scale=1ULL<<44;
static constexpr u64 reject=scale+1;

extern "C" u64 online_cdf(u64 old,u64 part,u64 total,u64 prior);

static inline u64 portable(u64 old,u64 part,u64 total,u64 prior) {
    if(old>scale || total>8192 || part>total || prior<1 || prior>262144) return reject;
    const auto den=prior+8*total;
    return (prior*old+(part<<47)+(den>>1))/den;
}

extern "C" int verify_rows(const u64 *input,u64 *out,std::size_t n,int hia){
    if(!input||!out||!n||n>(1ULL<<30)) return -1;
    for(std::size_t j=0;j<n;j++) {
        const auto a=input+4*j;
        out[j]=hia?online_cdf(a[0],a[1],a[2],a[3]):portable(a[0],a[1],a[2],a[3]);
    }
    return 0;
}

// Keep only observed transitions. Low lane is the successor. Older bytes lie in higher lanes.
template<bool hia>
static int process(const u8 *input,const double *base,u64 *out,u64 *summary,
                   std::size_t n,int width,int dim,int offset){
    constexpr u64 mask=(1ULL<<56)-1;
    u64 total_calls=0,nonempty=0,matched=0;
    // Only slots below current time and symbols below dim are touched.
    u64 history[1024];
    u16 prev[1024],head[97];
    u16 frequency[8][97];
    for(std::size_t sample=0;sample<n;++sample){
        u64 context=0;
        std::fill_n(head,dim,0);
        for(int t=0;t<width;++t) {
            const auto pos=sample*width+t;
            const u8 a=input[pos];
            if(a>=dim) return -2;
            if(t){
                const u8 key=input[pos-1];
                history[t-1]=(context<<7)|a;
                prev[t-1]=head[key];
                head[key]=u16(t);
            }
            context=((context<<7)|(a+1))&mask;
            for(auto &h:frequency)std::fill_n(h,dim,0);
            u16 totals[8]={};
            for(int slot=head[a];slot!=0;slot=prev[slot-1]) {
                u64 past=history[slot-1];
                u64 delta=(past>>7)^context;
                int same=delta?int(__builtin_ctzll(delta)/7):8;
                const int y=int(past&127);
                for(int d=0;d<same;d++){
                    frequency[d][y]++;
                    totals[d]++;
                    matched++;
                }
            }
            auto cdf=out+pos*dim;
            double sum=0.;
            for(int j=0;j<dim;++j) {
                double b=base[pos*dim+j];
                if(!(b>=0.&&b<=1.)) return -3;
                sum+=b;
                cdf[j]=std::min(scale,u64(sum*double(scale)+.5));
            }
            if(std::abs(sum-1.)>1.e-10)return -4;
            cdf[dim-1]=scale;
            for(int h=0;h<8 && totals[h];++h) {
                const int step=std::max(0,offset+5-h);
                const u64 weight=1ULL<<step;
                u64 partial=0,previous=0;
                nonempty++;
                for(int j=0;j<dim;++j) {
                    partial+=frequency[h][j];
                    u64 next=hia?online_cdf(cdf[j],partial,totals[h],weight):
                                 portable(cdf[j],partial,totals[h],weight);
                    if(next>scale||next<previous) return -5;
                    previous=next;
                    cdf[j]=next;
                }
                if(previous!=scale || partial!=totals[h]) return -6;
                total_calls+=dim;
            }
        }
    }
    summary[0]=total_calls;
    summary[1]=nonempty;
    summary[2]=matched;
    summary[3]=sizeof(history)+sizeof(prev)+sizeof(head)+sizeof(frequency)+8*sizeof(u16);
    return 0;
}

extern "C" int prefix_cdf(const u8 *input,const double *base,u64 *out,u64 *summary,
                          std::size_t n,int width,int dim,int offset,int hia){
    if(!input||!base||!out||!summary||n==0||n>(1ULL<<24)||width<1||width>1024||
       dim<1||dim>97||offset< -3||offset>13|| (hia!=0 && hia!=1))return -1;
    if(hia) return process<true>(input,base,out,summary,n,width,dim,offset);
    return process<false>(input,base,out,summary,n,width,dim,offset);
}
