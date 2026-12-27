// Check all committed fragment values, including partial, stale and conflicting states.
#include "layout.hpp"

namespace split {
struct Totals {
    Word bytes=0,applied=0,repeated=0,stale=0,conflicts=0,checks=0,partial=0,restored=0;
    Word questions=0,distinct=0,broken=0,broken_veto=0,wrong=0,wrongout=0;
    Word wrong_yes=0,wrong_no=0,postponed=0,postponed_keys=0;
    void record(const Frame& p,Reply ack){
        bytes+=p.used;
        applied+=ack==APPLIED;
        repeated+=ack==REPEAT;
        stale+=ack==STALE;
        conflicts+=ack==REJECT;
        checks+=W;
    }
    void report() const{
        std::cout<<"{\"request\":"<<bytes<<",\"response\":"<<(applied+repeated+stale+conflicts)
                 <<",\"applied\":"<<applied<<",\"repeat\":"<<repeated<<",\"stale\":"<<stale
                 <<",\"reject\":"<<conflicts<<",\"key_checks\":"<<checks
                 <<",\"partial\":"<<partial<<",\"restored\":"<<restored
                 <<",\"distinct\":"<<distinct<<",\"partial_queries\":"<<questions
                 <<",\"lost_permit\":"<<broken<<",\"lost_veto\":"<<broken_veto
                 <<",\"wrong_keys\":"<<wrong<<",\"wrong_predictions\":"<<wrongout
                 <<",\"false_on\":"<<wrong_yes<<",\"false_off\":"<<wrong_no
                 <<",\"undelivered_impact\":"<<postponed<<",\"undelivered_keys\":"<<postponed_keys<<"}";
    }
};
struct SharedBits {
    // Intentionally erroneous. Both batches of a logical owner occupy one pair.
    std::array<Word,W> flags{};
    int state(U k) const{ return flags[k]>>24?2:(flags[k]!=0); }
    void change(int owner,const Example& x,bool add){
        for(U k:x.ids){
            if(add) flags[k]|=1ULL<<(owner+24*x.veto);
            else flags[k]&=~((1ULL|(1ULL<<24))<<owner);
        }
    }
};
template<class L> static int inverse(int row){
    int formula=row%L::degree;
    if constexpr(L::two && L::degree<8) if(row>=4) formula+=L::degree;
    return formula;
}
template<class L> struct Session {
    static constexpr int S=L::slots,P=L::per;
    const Job& job;
    Totals& stats;
    Receiver<S,Mask> mask{};
    Receiver<S,Tables> tabs{};
    Receiver<S,Counts> count{};
    Receiver<S,Rebuild> cold{};
    SharedBits error{};
    std::array<Revision,S> history{};
    unsigned live=0;
    Truth ref{};

    template<template<int> class M> void validate(const Receiver<S,M>& m) const{
        const auto& r=m.registry;
        require(r.active==live && history==r.version);
        for(int j=0;j<S;++j){
            if(!(live&(1U<<j))){
                typename Registry<S>::Report none{};
                require(std::memcmp(&r.payload[j],&none,sizeof(none))==0);
            }else{
                int i=0;
                for(int row=0;row<8;++row) if(inverse<L>(row)==j%P){
                    require(std::memcmp(&r.payload[j][i],&job.bundle[j/P][row],7)==0);
                    ++i;
                }
                require(i==r.n);
            }
        }
        for(int k=0;k<W;++k) require(m.state(U(k))==ref.state(U(k)));
    }

    void deliver(int j,Revision rev,bool up,Reply expected,bool modify=false){
        Frame p{};
        send<L>(p,job,j,rev,up);
        if(modify){require(up); p.data[10]^=1;}
        require(mask.receive(p)==expected && tabs.receive(p)==expected &&
                count.receive(p)==expected && cold.receive(p)==expected);
        stats.record(p,expected);
        if(expected==APPLIED){
            require(rev>history[j]);
            history[j]=rev;
            if(up) live|=1U<<j;
            else live&=~(1U<<j);
            for(int i=0;i<8;++i) if(inverse<L>(i)==j%P)
                error.change(L::owner(j),job.bundle[j/P][i],up);
        }
        ref={};
        for(int s=0;s<3;++s) for(int i=0;i<8;++i){
            int slot=P*s+inverse<L>(i);
            if(!(live&(1U<<slot))) continue;
            const auto& r=job.bundle[s][i];
            for(U k:r.ids){
                ref.count[k]++;
                ref.neg[k]+=r.veto;
            }
        }
        validate(mask); validate(tabs); validate(count); validate(cold);
        require(ref.count==count.n && ref.neg==count.veto);
    }
    void check_queries(int subset){
        int whole=0;
        for(int s=0;s<3;++s) if(subset&(1<<s)) whole|=((1<<P)-1)<<(s*P);
        require(live==unsigned(whole));
        for(std::size_t i=0;i<job.requests.size();++i){
            const auto& q=job.requests[i];
            bool yes=bool((job.expected[i]>>subset)&1);
            require(yes==predict(mask,q) && yes==predict(ref,q));
            ++stats.distinct;
        }
    }
    void partial(const Truth& before){
        ++stats.partial;
        bool impact=false;
        std::array<Word,W> active{};
        for(int s=0;s<3;++s) for(int i=0;i<8;++i){
            int slot=s*P+inverse<L>(i);
            if(!(live&(1U<<slot))) continue;
            const auto& r=job.bundle[s][i];
            for(U k:r.ids) active[k]|=1ULL<<(s*L::degree+i%L::degree+24*r.veto);
        }
        for(int k=0;k<W;++k){
            Word missing=active[k]&~error.flags[k];
            require(!(error.flags[k]&~active[k]));
            stats.broken+=__builtin_popcountll(missing&((1ULL<<24)-1));
            stats.broken_veto+=__builtin_popcountll(missing>>24);
            stats.wrong+=error.state(U(k))!=ref.state(U(k));
            if(before.state(U(k))!=ref.state(U(k))){impact=true;++stats.postponed_keys;}
        }
        stats.postponed+=impact;
        for(const auto& q:job.requests){
            const bool yes=predict(mask,q),bad=predict(error,q);
            require(yes==predict(ref,q));
            ++stats.questions;
            stats.wrongout+=yes!=bad;
            stats.wrong_yes+=bad&&!yes;
            stats.wrong_no+=!bad&&yes;
        }
    }
};

template<class L> static Totals whole(const Input& input){
    constexpr int P=L::per;
    Totals total{};
    for(const auto& panel:input) for(const auto& job:panel.jobs){
        unsigned visited=0;
        for(const auto& order:orders){
            Session<L> run{job,total};
            unsigned subset=0;
            if(!visited){ run.check_queries(0); visited=1; }
            for(int i=0;i<6;++i){
                bool up=i<3;
                int s=order[up?i:5-i];
                for(int b=0;b<P;++b)
                    run.deliver(s*P+(up?b:P-1-b),up?1:2,up,APPLIED);
                subset^=1U<<s;
                if(!(visited&(1U<<subset))){
                    run.check_queries(int(subset));
                    visited|=1U<<subset;
                }
            }
            require(!run.live && !subset);
        }
        require(visited==255);
    }
    require(total.distinct==30116736 && total.applied==101088*P);
    return total;
}

template<class L> static std::array<Totals,2> partials(const Input& input){
    constexpr int P=L::per;
    static_assert(L::two);
    std::array<Totals,2> results{};
    for(const auto& panel:input) for(const auto& job:panel.jobs) for(auto& order:orders){
        Session<L> run{job,results[0]};
        for(int s:order) for(int i=0;i<P;++i){
            int j=s*P+i;
            run.deliver(j,1,true,APPLIED);
            run.deliver(j,1,true,REPEAT);
        }
        auto frozen=run.mask.cell;
        for(int s:order){
            Truth old=run.ref;
            for(int i=0;i<P/2;++i){
                int j=s*P+i;
                run.deliver(j,2,false,APPLIED);
                run.deliver(j,2,false,REPEAT);
            }
            run.partial(old);
        }
        for(int t=2;t>=0;--t) for(int i=P/2-1;i>=0;--i){
            int j=P*order[t]+i;
            run.deliver(j,3,true,APPLIED);
            run.deliver(j,2,false,STALE);
            run.deliver(j,1,true,STALE);
            run.deliver(j,3,true,REJECT,true);
        }
        require(run.mask.cell==frozen);
        run.check_queries(7);
        ++results[0].restored;
        for(int j=L::slots-1;j>=0;--j) run.deliver(j,4,false,APPLIED);
        require(!run.live);

        Session<L> other{job,results[1]};
        for(int s:order) for(int i=0;i<P;++i){
            int j=s*P+i;
            other.deliver(j,2,false,APPLIED);
            other.deliver(j,1,true,STALE);
            require(!other.live);
        }
        for(int t=2;t>=0;--t) for(int i=P-1;i>=0;--i){
            int j=P*order[t]+i;
            other.deliver(j,3,true,APPLIED);
            other.deliver(j,2,false,STALE);
            other.deliver(j,1,true,STALE);
        }
        require(other.mask.cell==frozen);
        other.check_queries(7);
        ++results[1].restored;
        for(int j=0;j<L::slots;++j) other.deliver(j,4,false,APPLIED);
        require(!other.live);
    }
    if constexpr(L::degree==8) require(!results[0].broken && !results[0].broken_veto &&
                                     !results[0].wrong && !results[0].wrongout);
    return results;
}

template<class L> static void display(const Input& input){
    Timer tick{};
    auto normal=whole<L>(input);
    std::cout<<"{\"f\":"<<L::degree<<",\"two\":"<<int(L::two)<<",\"base\":";
    normal.report();
    std::cout<<",\"base_time\":";
    print_time(tick.delta());
    if constexpr(L::two){
        Timer delta{};
        auto tests=partials<L>(input);
        std::cout<<",\"split\":";
        tests[0].report();
        std::cout<<",\"early\":";
        tests[1].report();
        std::cout<<",\"stress_time\":";
        print_time(delta.delta());
    }
    std::cout<<"}";
}
template<int F> static void both(const Input& input){
    if constexpr(F!=1) std::cout<<",";
    display<Layout<F,false>>(input);
    std::cout<<",";
    display<Layout<F,true>>(input);
}
}

int main(int argc,char** argv){
    require(argc==2);
    auto input=load(argv[1]);
    std::cout<<"[";
    split::both<1>(input);
    split::both<2>(input);
    split::both<4>(input);
    split::both<8>(input);
    std::cout<<"]\n";
}
