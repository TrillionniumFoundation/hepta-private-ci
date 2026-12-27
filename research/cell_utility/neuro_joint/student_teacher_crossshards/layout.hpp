// Keep the verified fixture reader and predictor. The renamed old driver is unused.
#pragma once
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreturn-type"
#define main archived_compare_driver
#include "../student_teacher_crossedits/compare.cc"
#undef main
#pragma GCC diagnostic pop
#include <cstring>
#include <type_traits>

namespace split {
using Revision=std::uint16_t;
enum Reply : U { APPLIED=0, REPEAT=1, STALE=2, REJECT=3 };
static_assert(sizeof(Example)==7 && sizeof(Reply)==1);
constexpr int nslots(int f,bool two){return two && f<8?2*f:f;}

template<int F,bool Two> struct Layout {
    static_assert(F==1 || F==2 || F==4 || F==8);
    static constexpr int per=nslots(F,Two),slots=3*per,n=8/per;
    static int map(int part,int row){
        if constexpr(Two && F<8) return (part/F)*4+part%F+row*F;
        else return part+row*F;
    }
    static int owner(int slot){ return slot/per*F+slot%F; }
    static constexpr bool two=Two;
    static constexpr int degree=F;
};

struct Frame {
    // Only bytes below used are delivered. Position, row mapping and round are agreed.
    U used=0;
    std::array<U,60> data;
    int slot() const {return data[0];}
    Revision revision() const {return Revision(data[1]+(data[2]<<8));}
    bool add() const {return data[3]!=0;}
};
template<class L> static void send(Frame& p,const Job& job,int slot,Revision rev,bool add){
    p.used=U(4+7*L::n*int(add));
    p.data[0]=U(slot); p.data[1]=U(rev); p.data[2]=U(rev>>8); p.data[3]=U(add);
    if(add) for(int i=0;i<L::n;++i){
        const Example& x=job.bundle[slot/L::per][L::map(slot%L::per,i)];
        std::memcpy(p.data.data()+4+7*i,&x,7);
    }
}

template<int S> struct Registry {
    static constexpr int n=24/S;
    using Report=std::array<Example,n>;
    static_assert(sizeof(Report)==7*n);
    std::array<Report,S> payload{};
    std::array<Revision,S> version{};
    unsigned active=0;
    bool alive(int slot) const {return (active>>slot)&1U;}
    template<class F> void all(F op) const{
        for(int s=0;s<S;++s) if(alive(s)) for(const auto& row:payload[s]) op(row);
    }
};

template<int S> struct Mask {
    using Unit=std::conditional_t<S==3,U,std::conditional_t<S==6,std::uint16_t,
               std::conditional_t<S==12,std::uint32_t,Word>>>;
    static_assert(2*S<=int(8*sizeof(Unit)));
    std::array<Unit,W> cell{};
    static constexpr Word pair(int slot){ return (1ULL|(1ULL<<S))<<slot; }
    void erase(int slot,const Registry<S>&){
        const auto keep=Unit(~pair(slot));
        for(auto& x:cell) x&=keep;
    }
    void refresh(int slot,const Registry<S>& r){
        if(r.alive(slot)) for(const auto& row:r.payload[slot]){
            Unit bit=Unit(1ULL<<(slot+row.veto*S));
            for(U k:row.ids) cell[k]|=bit;
        }
    }
    int state(U k) const{ return cell[k]>>S?2:(cell[k]!=0); }
};

template<int S> struct Tables {
    std::array<Codes,S> maps{};
    void erase(int slot,const Registry<S>&){maps[slot]={};}
    void refresh(int slot,const Registry<S>& r){
        if(r.alive(slot)) for(const auto& row:r.payload[slot]){
            U bit=U(1U<<row.veto);
            for(U k:row.ids) maps[slot][k]|=bit;
        }
    }
    int state(U k) const{
        int v=0;
        for(const auto& map:maps) v|=map[k];
        return std::min(2,v);
    }
};

template<int S> struct Counts {
    Codes n{},veto{};
    void update(int slot,const Registry<S>& r,int delta){
        for(const auto& row:r.payload[slot]) for(U k:row.ids){
            n[k]=U(int(n[k])+delta);
            veto[k]=U(int(veto[k])+delta*row.veto);
        }
    }
    void erase(int slot,const Registry<S>& r){update(slot,r,-1);}
    void refresh(int slot,const Registry<S>& r){if(r.alive(slot)) update(slot,r,1);}
    int state(U k) const{ return veto[k]?2:(n[k]!=0); }
};

template<int S> struct Rebuild {
    Codes map{};
    void erase(int,const Registry<S>&){}
    void refresh(int,const Registry<S>& r){
        map={};
        r.all([&](const Example& row){
            U bit=U(1U<<row.veto);
            for(U k:row.ids) map[k]|=bit;
        });
    }
    int state(U k) const{return std::min(2,int(map[k]));}
};

// One writer per declared fragment, nonwrapping revisions, within one round only.
template<int S,template<int> class M> struct Receiver : M<S> {
    Registry<S> registry{};
    Reply receive(const Frame& p){
        auto& r=registry;
        if(p.used<4 || p.slot()>=S || !p.revision() || p.data[3]>1 ||
           p.used!=4+int(p.add())*7*r.n) return REJECT;
        const int slot=p.slot();
        if(p.revision()<r.version[slot]) return STALE;
        auto& old=r.payload[slot];
        if(p.revision()==r.version[slot]){
            if(r.alive(slot)!=p.add()) return REJECT;
            return (!p.add() || std::memcmp(&old,p.data.data()+4,sizeof(old))==0)?REPEAT:REJECT;
        }
        if(p.add()) for(int i=0;i<r.n;++i){
            for(int j=0;j<6;++j){
                U k=p.data[4+7*i+j];
                if(!k || k>=W) return REJECT;
            }
            if(p.data[10+7*i]>1) return REJECT;
        }
        if(r.alive(slot)) this->erase(slot,r);
        r.version[slot]=p.revision();
        if(p.add()){
            r.active|=1U<<slot;
            std::memcpy(&old,p.data.data()+4,sizeof(old));
        }else{
            r.active&=~(1U<<slot);
            old={};
        }
        this->refresh(slot,r);
        return APPLIED;
    }
};
}
