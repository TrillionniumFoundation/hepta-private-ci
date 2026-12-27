// Only whole-source checkpoints have the original reference decision.
#include "layout.hpp"

namespace split {
template<class L,template<int> class Method>
[[gnu::noinline]] static Measurement sample_layout(const Input& input,int queue,int reads){
    Timer timer{};
    Measurement r{};
    std::size_t ordinal=0;
    for(const auto& panel:input){
        const auto& events=panel.queues[queue];
        const auto volume=36U*unsigned(reads);
        require(volume<=events.size());
        for(const auto& job:panel.jobs){
            std::size_t pos=(17*ordinal)%(events.size()-volume+1);
            int start=int(ordinal++%6);
            for(int turn=0;turn<6;++turn){
                const auto& route=orders[(turn+start)%6];
                Receiver<L::slots,Method> model{};
                unsigned subset=0;
                for(int i=0;i<6;++i){
                    bool up=i<3;
                    int s=route[up?i:5-i];
                    for(int j=0;j<L::per;++j){
                        int slot=s*L::per+(up?j:L::per-1-j);
                        Frame p;
                        send<L>(p,job,slot,up?1:2,up);
                        guard(&p);
                        auto ack=model.receive(p);
                        guard(&model);
                        guard(&ack);
                        require(ack==APPLIED);
                        ++r.edits;
                    }
                    subset^=1U<<s;
                    for(int k=0;k<reads;++k){
                        const unsigned id=events[pos++];
                        bool output=predict(model,job.requests[id]);
                        require(output==bool((job.expected[id]>>subset)&1U));
                        r.digest=r.digest*65599U+output;
                        ++r.read;
                    }
                }
                require(!model.registry.active);
            }
        }
    }
    r.time=timer.delta();
    return r;
}
template<class L> static void timings(const Input& input){
    constexpr int S=L::slots;
    constexpr Candidate suite[]={
        {"mask",sizeof(Receiver<S,Mask>),sample_layout<L,Mask>},
        {"counts",sizeof(Receiver<S,Counts>),sample_layout<L,Counts>},
        {"tables",sizeof(Receiver<S,Tables>),sample_layout<L,Tables>},
        {"cold",sizeof(Receiver<S,Rebuild>),sample_layout<L,Rebuild>}
    };
    std::cout<<"{\"f\":"<<L::degree<<",\"two\":"<<int(L::two)
             <<",\"registry\":"<<sizeof(Registry<S>)<<",\"sizes\":{";
    for(int i=0;i<4;++i){
        if(i) std::cout<<",";
        std::cout<<"\""<<suite[i].name<<"\":"<<suite[i].bytes;
    }
    std::cout<<"},\"runs\":[";
    bool comma=false;
    for(int queue:{0,1}) for(int reads:{0,16}){
        Word trace=0;
        for(int trial=0;trial<3;++trial) for(int rev:{0,1}) for(int k=0;k<4;++k){
            const auto& entry=suite[rev?3-k:k];
            const auto result=entry.call(input,queue,reads);
            if(!trial && !rev && !k) trace=result.digest;
            require(result.digest==trace && result.edits==101088*L::per &&
                    result.read==101088ULL*reads);
            if(comma) std::cout<<",";
            comma=true;
            std::cout<<"["<<queue<<","<<reads<<","<<trial<<","<<rev<<",\""<<entry.name<<"\",";
            print_metric(result);
            std::cout<<"]";
        }
    }
    std::cout<<"]}";
}
template<int F> static void paired(const Input& input){
    if constexpr(F!=1) std::cout<<",";
    timings<Layout<F,false>>(input);
    std::cout<<",";
    timings<Layout<F,true>>(input);
}
}

int main(int argc,char** argv){
    require(argc==2);
    auto input=load(argv[1]);
    std::cout<<"[";
    split::paired<1>(input);
    split::paired<2>(input);
    split::paired<4>(input);
    split::paired<8>(input);
    std::cout<<"]\n";
}
