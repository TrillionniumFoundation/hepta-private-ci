// Fixed 24-peer tree. Each depth assignment is a complete partition into four bit sets.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <ctime>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <unordered_map>
#include <vector>
#include <zlib.h>
#include <sys/resource.h>

using Mask = std::uint32_t;
using Price = std::uint32_t;
constexpr int peers=24, levels=4, sources=3, width=3740;
constexpr int bytes=width*2;
constexpr Mask full=(1U<<peers)-1;
using Slice=std::array<std::uint16_t,sources*width>;
using Order=std::array<std::uint8_t,peers>;
using Shape=std::array<int,levels>;

static void check(bool ok) {
    if(!ok) throw std::runtime_error("fixed tree invariant");
}

static int level(int index) {
    check(index>=1 && index<=peers);
    return int(std::bit_width(unsigned(index+1)))-2;
}

static std::int64_t cpu_ns() {
    timespec ts{};
    check(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts)==0);
    return ts.tv_sec*1000000000LL+ts.tv_nsec;
}

template<class T> void read(T& object) {
    std::cin.read(reinterpret_cast<char*>(&object),sizeof(T));
    check(bool(std::cin));
}

class Aggregates {
    std::array<Slice,peers> rows{};
    Slice scratch{};
    std::unordered_map<Mask,Price> cache;
    std::vector<unsigned char> zipped;
public:
    Aggregates():zipped(compressBound(bytes)) {
        for(auto& row:rows) read(row);
        // All individual entries are unsigned and every complete sum fits a signed 16-bit word.
        for(int i=0;i<sources*width;++i) {
            std::uint32_t total=0;
            for(const auto& row:rows) total+=row[i];
            check(total<=32767);
        }
    }
    std::size_t size() const {return cache.size();}
    Price cost(Mask ids) {
        check(ids && ids<=full);
        auto hit=cache.find(ids);
        if(hit!=cache.end()) return hit->second;
        scratch.fill(0);
        for(auto k=ids;k;k&=k-1) {
            const auto& row=rows[std::countr_zero(k)];
            for(int j=0;j<width*sources;++j) scratch[j]+=row[j];
        }
        Price total=0;
        for(int j=0;j<sources;++j) {
            uLongf len=zipped.size();
            auto data=reinterpret_cast<const Bytef*>(scratch.data()+width*j);
            check(compress2(zipped.data(),&len,data,bytes,1)==Z_OK);
            total+=30+std::min<uLongf>(len,bytes);
        }
        cache.emplace(ids,total);
        return total;
    }
};

struct Value {
    Price price;
    Mask left;
    int index;
};

class Solver {
    Aggregates& data;
    std::array<Shape,2*peers+3> counts{};
    std::array<Mask,levels> bins{};
    std::unordered_map<Mask,Value> memo;
    std::unordered_map<Mask,std::vector<Mask>> picks;
    std::array<std::uint64_t,peers+1> computed{};
    std::uint64_t edges=0;
    const std::vector<Mask>& combinations(Mask pool,int n) {
        check(n>=0 && n<=std::popcount(pool) && n<=peers);
        auto [item,first]=picks.try_emplace((Mask(n)<<peers)|pool);
        if(first) {
            Mask current=pool;
            while(true) {
                if(std::popcount(current)==n) item->second.push_back(current);
                if(!current) break;
                current=(current-1)&pool;
            }
            check(!item->second.empty());
        }
        return item->second;
    }
    Mask holder(int index,Mask set) const {
        if(!index) return 0;
        Mask owner=set&bins[level(index)];
        check(std::has_single_bit(owner));
        return owner;
    }
    Price solve(int i,Mask set) {
        if(i>peers) {
            check(!set);
            return 0;
        }
        auto hit=memo.find(set);
        if(hit!=memo.end()) {
            check(counts[hit->second.index]==counts[i]);
            return hit->second.price;
        }
        for(int j=0;j<levels;++j) check(counts[i][j]==std::popcount(set&bins[j]));
        auto remain=set^holder(i,set);
        Price best=std::numeric_limits<Price>::max();
        Mask selected=0;
        if(!remain) {
            check(i*2+1>peers);
            best=0;
        } else {
            int u=i*2+1,v=i*2+2;
            const auto& x=combinations(remain&bins[0],counts[u][0]);
            const auto& y=combinations(remain&bins[1],counts[u][1]);
            const auto& z=combinations(remain&bins[2],counts[u][2]);
            const auto& w=combinations(remain&bins[3],counts[u][3]);
            // References to mapped vectors survive unordered_map rehash.
            for(Mask a:x) for(Mask b:y) for(Mask c:z) for(Mask d:w) {
                Mask left=a|b|c|d;
                Price head=solve(u,left);
                Price tail=solve(v,remain^left);
                Price trial=head+tail;
                ++edges;
                if(trial<best || (trial==best && left<selected)) {
                    best=trial;
                    selected=left;
                }
            }
        }
        check(best<=peers*sources*(bytes+30));
        auto total=best+(i==0?0:data.cost(set));
        check(total<=peers*sources*(bytes+30));
        check(memo.emplace(set,Value{total,selected,i}).second);
        ++computed[std::popcount(set)];
        return total;
    }
    void collect(int i,Mask set,Order& output) const {
        if(i>peers) return;
        Mask own=holder(i,set);
        if(i) output[i-1]=1+std::countr_zero(own);
        Mask left=memo.at(set).left;
        collect(2*i+1,left,output);
        collect(2*i+2,set^own^left,output);
    }
public:
    Solver(Aggregates& values,const Order& order):data(values) {
        Mask used=0;
        for(int i=peers;i>=0;--i) {
            if(i) {
                auto id=order[i-1];
                check(id>0 && id<=peers);
                auto flag=Mask(1)<<(id-1);
                bins[level(i)]|=flag;
                ++counts[i][level(i)];
                used|=flag;
            }
            for(int j=0;j<levels;++j) counts[i][j]+=counts[2*i+1][j]+counts[2*i+2][j];
        }
        check(used==full);
    }
    void run() {
        auto wall=std::chrono::steady_clock::now();
        auto cpu=cpu_ns();
        auto initial=data.size();
        auto minimum=solve(0,full);
        Order out{};
        collect(0,full,out);
        auto wall_ns=std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now()-wall).count();
        rusage resources{};
        check(getrusage(RUSAGE_SELF,&resources)==0);
        std::cout<<minimum<<' '<<memo.size()<<' '<<edges<<' '<<(data.size()-initial)
                 <<' '<<data.size()<<' '<<(cpu_ns()-cpu)<<' '<<wall_ns<<' '<<resources.ru_maxrss;
        for(auto x:computed) std::cout<<' '<<x;
        for(auto x:out) std::cout<<' '<<unsigned(x);
        std::cout<<std::endl;
    }
};

int main() {
    static_assert(std::endian::native==std::endian::little);
    std::uint16_t count=0;
    read(count);
    check(count>=1 && count<=32);
    Aggregates data;
    for(int i=0;i<count;++i) {
        Order order{};
        read(order);
        Solver(data,order).run();
    }
    check(std::cin.peek()==EOF);
}
