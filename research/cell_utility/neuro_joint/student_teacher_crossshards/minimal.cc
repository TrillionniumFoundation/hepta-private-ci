#include "layout.hpp"

namespace split {
template<template<int> class M> static void test(int first_veto){
    using L=Layout<1,true>;
    Receiver<6,M> m{};
    Job job{};
    job.width=6;
    Keys q{{1,2,3,4,5,6}};
    for(int i=0;i<8;++i) job.bundle[0][i]=Example{q,U(i<4?first_veto:!first_veto)};
    Frame p{};
    send<L>(p,job,0,1,true);
    require(m.receive(p)==APPLIED && predict(m,q)==!first_veto);
    send<L>(p,job,1,1,true);
    require(m.receive(p)==APPLIED && !predict(m,q));
    send<L>(p,job,0,2,false);
    // Not delivered yet. The receiver cannot observe the first withdrawal.
    require(!predict(m,q) && m.registry.active==3);
    require(m.receive(p)==APPLIED && m.registry.active==2);
    require(m.state(6)==(first_veto?1:2) && predict(m,q)==bool(first_veto));
    send<L>(p,job,0,1,true);
    require(m.receive(p)==STALE && m.registry.active==2);
    send<L>(p,job,0,3,true);
    require(m.receive(p)==APPLIED && !predict(m,q));
    send<L>(p,job,0,3,false);
    require(m.receive(p)==REJECT && !predict(m,q));
    for(int i=0;i<4;++i) job.bundle[0][i].veto=U(!first_veto);
    send<L>(p,job,0,3,true);
    require(m.receive(p)==REJECT && !predict(m,q));
    send<L>(p,job,0,4,true);
    require(m.receive(p)==APPLIED && predict(m,q)==bool(first_veto));
    send<L>(p,job,0,5,true);
    p.data[4]=0;
    require(m.receive(p)==REJECT);
    send<L>(p,job,0,5,true);
    p.data[10]=2;
    require(m.receive(p)==REJECT);
    send<L>(p,job,0,5,true);
    --p.used;
    require(m.receive(p)==REJECT);
    send<L>(p,job,0,65535,false);
    require(m.receive(p)==APPLIED && m.receive(p)==REPEAT);
    send<L>(p,job,0,0,true);
    require(m.receive(p)==REJECT && m.registry.active==2);
    send<L>(p,job,0,1,true);
    require(m.receive(p)==STALE);
    send<L>(p,job,1,2,false);
    require(m.receive(p)==APPLIED && !m.registry.active && m.state(6)==0);
}
}

int main(){
    using namespace split;
    for(int i:{0,1}){
        test<Mask>(i);
        test<Tables>(i);
        test<Counts>(i);
        test<Rebuild>(i);
    }
    std::cout<<"{\"two_directions\":true,\"receivers\":4,\"version_limit\":65535}\n";
}
