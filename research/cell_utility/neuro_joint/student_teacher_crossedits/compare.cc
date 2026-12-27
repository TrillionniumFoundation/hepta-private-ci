// Seven equal-decision local receivers. No external operations, SDK or target outcome input.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

using U = std::uint8_t;
using Word = std::uint64_t;
using Keys = std::array<U,6>;
struct Example { Keys ids; U veto; };
using Shard = std::array<Example,8>;
using Batch = std::array<Shard,3>;
static_assert(sizeof(Keys)==6 && sizeof(Batch)==168);
constexpr int W=145;
using Codes = std::array<U,W>;
using Means = std::array<double,W>;
using Slots = std::array<int,3>;
constexpr Slots orders[]={{0,1,2},{0,2,1},{1,0,2},{1,2,0},{2,0,1},{2,1,0}};

static void require(bool ok){
    if (!ok) throw std::runtime_error("inconsistent stream or model state");
}
static Word nanos(clockid_t source){
    timespec v{};
    require(clock_gettime(source,&v)==0);
    return 1000000000ULL*Word(v.tv_sec)+Word(v.tv_nsec);
}
struct Timer {
    Word cpu=nanos(CLOCK_PROCESS_CPUTIME_ID),wall=nanos(CLOCK_MONOTONIC);
    std::array<Word,2> delta() const{
        return {nanos(CLOCK_PROCESS_CPUTIME_ID)-cpu,nanos(CLOCK_MONOTONIC)-wall};
    }
};
static void print_time(std::array<Word,2> pair){
    std::cout<<"["<<pair[0]<<","<<pair[1]<<"]";
}

struct Job {
    U width;
    Batch bundle;
    std::vector<Keys> requests;
    std::vector<U> expected;
};
struct Panel {
    std::array<std::vector<std::uint16_t>,2> queues;
    std::vector<Job> jobs;
};
using Input = std::array<Panel,6>;

static void consume(std::ifstream& file,void* dst,std::size_t n){
    require(bool(file.read(static_cast<char*>(dst),n)));
}
static std::uint32_t number(std::ifstream& file,int width){
    U b[4]{};
    consume(file,b,width);
    return b[0]+(unsigned(b[1])<<8)+(unsigned(b[2])<<16)+(unsigned(b[3])<<24);
}
static Input load(const char* path){
    std::ifstream file(path,std::ios::binary);
    char header[4];
    consume(file,header,4);
    require(std::string(header,4)=="HED1");
    Input all{};
    int seen=0;
    for(auto& p:all){
        const auto n=number(file,4),u=number(file,4),m=number(file,2);
        require(n>0 && n<=20332 && u>0 && u<=n && m==468);
        seen+=int(n);
        for(auto& q:p.queues){
            q.reserve(n);
            for(unsigned i=0;i<n;++i){
                auto key=number(file,2);
                require(key<u);
                q.push_back(std::uint16_t(key));
            }
        }
        require(std::is_permutation(p.queues[0].begin(),p.queues[0].end(),p.queues[1].begin()));
        p.jobs.resize(m);
        for(auto& job:p.jobs){
            job.width=U(number(file,1));
            require(job.width>0 && job.width<W);
            consume(file,&job.bundle,sizeof(Batch));
            for(auto& source:job.bundle) for(auto& row:source){
                require(row.veto<=1);
                for(U key:row.ids) require(key && key<=job.width);
            }
            job.requests.resize(u);
            consume(file,job.requests.data(),sizeof(Keys)*u);
            for(auto& request:job.requests) for(U key:request) require(key<=job.width);
            job.expected.resize(u);
            consume(file,job.expected.data(),u);
        }
    }
    require(file.peek()==EOF && seen==20332);
    return all;
}

struct Fresh {
    static constexpr bool cache=false;
    void prepare(const Job&){}
};
static inline int decode(int entry){
    return entry>=8?2:(entry!=0);
}

struct Edit : Fresh {
    Codes cell{};
    std::array<std::array<Keys,8>,3> index{};
    void add(int j,const Shard& shard){
        for(int i=0;i<8;++i){
            const auto& row=shard[i];
            index[j][i]=row.ids;
            const auto bit=U(1U<<(j+3*row.veto));
            for(U k:row.ids) cell[k]|=bit;
        }
    }
    void remove(int j){
        const auto keep=U(~(9U<<j));
        for(const auto& ids:index[j]) for(U k:ids) cell[k]&=keep;
        index[j]={};
    }
    int state(U k) const{ return decode(cell[k]); }
};

struct Direct : Fresh {
    std::array<Codes,3> map{};
    void add(int j,const Shard& shard){
        for(const auto& row:shard){
            const auto bit=U(1U<<row.veto);
            for(U k:row.ids) map[j][k]|=bit;
        }
    }
    void remove(int j){ map[j]={}; }
    int state(U k) const{
        return std::min(2,map[0][k]|map[1][k]|map[2][k]);
    }
};

// Cold rebuilding always starts from the currently enrolled shards.
struct Live : Fresh {
    Batch stored{};
    unsigned live=0;
    void retain(int j,const Shard& shard){
        stored[j]=shard;
        live|=1U<<j;
    }
    void release(int j){
        stored[j]={};
        live&=~(1U<<j);
    }
    template<class Procedure>
    void visit(Procedure apply) const{
        for(int j=0;j<3;++j) if(live&(1U<<j))
            for(const auto& row:stored[j]) apply(row);
    }
};
struct Cold : Live {
    Codes cell{};
    void rebuild(){
        cell={};
        visit([&](const Example& row){
            const auto bit=U(1U<<row.veto);
            for(U k:row.ids) cell[k]|=bit;
        });
    }
    void add(int j,const Shard& s){ retain(j,s); rebuild(); }
    void remove(int j){ release(j); rebuild(); }
    int state(U k) const{ return std::min(2,int(cell[k])); }
};

struct Mean : Live {
    Codes count{},neg{};
    Means w{};
    void gradient(U k){
        if(!count[k]){
            w[k]=0;
            return;
        }
        // One-hot linear output and mean half-squared loss, unit step.
        double backward=w[k]-double(neg[k])/count[k];
        w[k]-=backward;
    }
    int state(U k) const{
        return count[k]?1+(w[k]>1.0/48):0;
    }
};
struct ColdMean : Mean {
    void rebuild(){
        count={};
        neg={};
        w={};
        visit([&](const Example& row){
            for(U k:row.ids){ count[k]++; neg[k]+=row.veto; }
        });
        for(int k=1;k<W;++k) if(count[k]) gradient(U(k));
    }
    void add(int j,const Shard& s){ retain(j,s); rebuild(); }
    void remove(int j){ release(j); rebuild(); }
};
struct WarmMean : Mean {
    void adjust(const Shard& shard,int sign){
        for(const auto& row:shard) for(U k:row.ids){
            count[k]=U(count[k]+sign);
            neg[k]=U(neg[k]+sign*row.veto);
            gradient(k);
        }
    }
    void add(int j,const Shard& s){ retain(j,s); adjust(s,1); }
    void remove(int j){ adjust(stored[j],-1); release(j); }
};
struct Step : Live {
    Codes exists{};
    Means w{};
    void rebuild(){
        exists={};
        w={};
        visit([&](const Example& row){
            for(U k:row.ids){
                exists[k]=1;
                w[k]-=0.5*(w[k]-row.veto);
            }
        });
    }
    void add(int j,const Shard& s){ retain(j,s); rebuild(); }
    void remove(int j){ release(j); rebuild(); }
    int state(U k) const{ return exists[k]?1+(w[k]>0):0; }
};

// Extra retention. Retiring a slot closes its visibility, but its labels remain recoverable.
struct Cached {
    static constexpr bool cache=true;
    Codes map{};
    unsigned mask=0;
    void prepare(const Job& job){
        for(int j=0;j<3;++j) for(auto& row:job.bundle[j]){
            U bit=U(1U<<(j+3*row.veto));
            for(U k:row.ids) map[k]|=bit;
        }
    }
    void add(int j,const Shard&){ mask|=9U<<j; }
    void remove(int j){ mask&=~(9U<<j); }
    int state(U k) const{ return decode(int(mask&map[k])); }
};

template<class Model>
inline bool predict(const Model& m,const Keys& request){
    for(int i=5;i>=0;--i){
        const int group=m.state(request[i]);
        if(group) return group==1;
    }
    return false;
}

struct Truth {
    Codes count{},neg{};
    int state(U k) const { return count[k]?1+int(neg[k]!=0):0; }
};
static Truth truth(const Batch& input,int mask){
    Truth result{};
    for(int j=0;j<3;++j) if(mask&(1<<j)){
        for(const auto& row:input[j]) for(U k:row.ids){
            ++result.count[k];
            result.neg[k]+=row.veto;
        }
    }
    return result;
}

struct Audit {
    Word transitions=0,opportunities=0,queries=0,status=0,flips=0;
    double mean_error=0;
    double min_step=1;
};
using Models=std::tuple<Edit,Cold,Direct,ColdMean,WarmMean,Step,Cached>;
template<class F>
static void each(Models& set,F action){
    std::apply([&](auto& ...m){(action(m),...);},set);
}
static void verify(Models& set,const Truth& expected,Audit& a,int mask){
    auto& warm=std::get<WarmMean>(set);
    auto& cold=std::get<ColdMean>(set);
    auto& step=std::get<Step>(set);
    require(cold.live==unsigned(mask) && warm.live==unsigned(mask));
    for(int key=0;key<W;++key){
        U k=U(key);
        int decision=expected.state(k);
        each(set,[&](const auto& m){ require(m.state(k)==decision); });
        ++a.status;
        for(const Mean* model:{static_cast<Mean*>(&warm),static_cast<Mean*>(&cold)}){
            require(model->neg[k]==expected.neg[k] && model->count[k]==expected.count[k]);
            double correct=expected.count[k]?double(expected.neg[k])/expected.count[k]:0.0;
            double error=std::abs(model->w[k]-correct);
            require(error<2e-15);
            a.mean_error=std::max(a.mean_error,error);
        }
        if(decision==2){
            require(step.w[k]>=std::ldexp(1.0,-24));
            a.min_step=std::min(a.min_step,step.w[k]);
        }
    }
    if(!mask){
        require(!std::get<Cold>(set).live && !step.live);
        for(auto& records:std::get<Edit>(set).index) for(auto& keys:records)
            for(U k:keys) require(k==0);
        for(const Live* model:{static_cast<Live*>(&cold),static_cast<Live*>(&warm),
                               static_cast<Live*>(&step),static_cast<Live*>(&std::get<Cold>(set))}){
            for(const auto& shard:model->stored) for(const auto& row:shard){
                for(U k:row.ids) require(k==0);
                require(!row.veto);
            }
        }
    }
}

static Audit correctness(const Input& input){
    Audit audit{};
    for(const auto& panel:input){
        for(const auto& job:panel.jobs){
            Models set{};
            std::get<Cached>(set).prepare(job);
            std::array<Truth,8> states{};
            for(int mask=0;mask<8;++mask){
                states[mask]=truth(job.bundle,mask);
                for(std::size_t i=0;i<job.requests.size();++i){
                    const bool vote=predict(states[mask],job.requests[i]);
                    require(vote==bool((job.expected[i]>>mask)&1U));
                    ++audit.queries;
                }
                audit.opportunities+=panel.queues[0].size();
            }
            int mask=0,covered=1;
            verify(set,states[mask],audit,mask);
            for(auto& order:orders){
                for(int pos=0;pos<6;++pos){
                    const int j=order[pos<3?pos:5-pos];
                    if(pos<3) each(set,[&](auto& m){m.add(j,job.bundle[j]);});
                    else each(set,[&](auto& m){m.remove(j);});
                    const int old=mask;
                    mask^=1<<j;
                    for(int k=1;k<=job.width;++k){
                        audit.flips+=states[old].state(k)!=states[mask].state(k);
                    }
                    verify(set,states[mask],audit,mask);
                    covered|=1<<mask;
                    ++audit.transitions;
                }
                require(mask==0);
            }
            require(covered==255);
        }
    }
    require(audit.transitions==101088 && audit.opportunities==20332ULL*468*8);
    return audit;
}

struct Measurement {
    Word digest=13,read=0,edits=0;
    std::array<Word,2> time{};
};
static inline void guard(const void* model){
    // GCC optimization barrier. Zero-query runs must retain the actual state writes.
    asm volatile("" : : "g"(model) : "memory");
}
template<class Model>
[[gnu::noinline]] Measurement sample(const Input& input,int queue,int copies){
    Timer clock{};
    Measurement result;
    std::size_t jobno=0;
    for(const auto& panel:input){
        const auto& events=panel.queues[queue];
        for(const auto& job:panel.jobs){
            Model m{};
            if constexpr(Model::cache) m.prepare(job);
            guard(&m);
            const unsigned span=copies>0?unsigned(copies)*36U:0U;
            require(span<=events.size());
            std::size_t k=(jobno*17)%(events.size()-span+1);
            int shift=int(jobno%6);
            ++jobno;
            if(copies==-2) continue;
            if(copies==-1){
                const int j=orders[shift][0];
                m.add(j,job.bundle[j]);
                guard(&m);
                ++result.edits;
                continue;
            }
            unsigned mask=0;
            for(int i=0;i<6;++i){
                const auto& route=orders[(i+shift)%6];
                for(int pos=0;pos<6;++pos){
                    const int j=route[pos<3?pos:5-pos];
                    if(pos<3) m.add(j,job.bundle[j]);
                    else m.remove(j);
                    guard(&m);
                    mask^=1U<<j;
                    ++result.edits;
                    for(int copy=0;copy<copies;++copy){
                        const auto id=events[k];
                        bool output=predict(m,job.requests[id]);
                        require(output==bool((job.expected[id]>>mask)&1U));
                        result.digest=result.digest*65599U+output;
                        ++result.read;
                        ++k;
                    }
                }
            }
        }
    }
    result.time=clock.delta();
    return result;
}

using Runner = Measurement (*)(const Input&,int,int);
struct Candidate {
    const char* name;
    std::size_t bytes;
    Runner call;
};
constexpr Candidate methods[] = {
    {"edit",sizeof(Edit),sample<Edit>},{"cold",sizeof(Cold),sample<Cold>},
    {"direct",sizeof(Direct),sample<Direct>},{"cold_mean",sizeof(ColdMean),sample<ColdMean>},
    {"warm_mean",sizeof(WarmMean),sample<WarmMean>},{"step",sizeof(Step),sample<Step>},
    {"cached",sizeof(Cached),sample<Cached>}
};
static void print_metric(const Measurement& r){
    std::cout<<"["<<r.edits<<","<<r.read<<","<<r.digest<<","<<r.time[0]<<","<<r.time[1]<<"]";
}
int main(int argc,char** argv){
    try{
        require(argc==2);
        Timer t{};
        auto input=load(argv[1]);
        std::cout<<"{\"read\":";
        print_time(t.delta());
        Timer test{};
        Audit a=correctness(input);
        std::cout<<",\"test\":";
        print_time(test.delta());
        std::cout.precision(17);
        std::cout<<",\"transitions\":"<<a.transitions<<",\"status\":"<<a.status
                 <<",\"distinct_queries\":"<<a.queries<<",\"opportunities\":"<<a.opportunities
                 <<",\"changed\":"<<a.flips<<",\"max_error\":"<<a.mean_error
                 <<",\"min_step\":"<<a.min_step<<",\"sizes\":{";
        for(int i=0;i<7;++i){
            if(i) std::cout<<",";
            std::cout<<"\""<<methods[i].name<<"\":"<<methods[i].bytes;
        }
        std::cout<<"},\"runs\":[";
        bool comma=false;
        for(int queue:{0,1}) for(int copies:{-2,-1,0,1,16,64}){
            Word digest=0;
            for(int pass=0;pass<3;++pass) for(int rev:{0,1}){
                for(int n=0;n<7;++n){
                    const auto& method=methods[rev?6-n:n];
                    const auto sample=method.call(input,queue,copies);
                    if(pass==0 && rev==0 && n==0) digest=sample.digest;
                    require(digest==sample.digest);
                    if(comma) std::cout<<",";
                    comma=true;
                    std::cout<<"["<<queue<<","<<copies<<","<<pass<<","<<rev
                             <<",\""<<method.name<<"\",";
                    print_metric(sample);
                    std::cout<<"]";
                }
            }
        }
        std::cout<<"]}\n";
    }catch(const std::exception& e){
        std::cerr<<e.what()<<"\n";
        return 1;
    }
}
