// All methods share the exact same stream update, cold fallback and integer certificate.
#include "../student_teacher_subspace/grow.cc"

namespace {
constexpr I cache_size=32;
struct Entry {L hint=-1; IV q{},f{};};
using Slots=std::array<Entry,cache_size>;
struct Usage {
    I active,reduced,tested,hit,miss,lines,stored,failed;
    L allocated,peak,cpu,wall;
};
L index_key(const System& z){
    L total=0;
    for(I i=0;i<n;++i) total+=(2*i+1)*(L(z.gram[i*n+i]-4)+3*L(z.rhs[i]));
    return total;
}
struct Coordinate {
    I r=0;
    IV pivot,group;
    V scale,total{};
    void collect(const System& z,bool merge,Usage& u){
        for(I i=0;i<n;++i){
            I size=z.gram[i*n+i]-4;
            group[i]=-1;
            if(size==0) continue;
            ++u.active;
            I j=0;
            if(merge){
                for(;j<r;++j){
                    I k=pivot[j],other=z.gram[k*n+k]-4,link=z.gram[i*n+k];
                    if(L(size)*other==L(link)*link) break;
                }
            } else j=r;
            if(j==r){pivot[r++]=i;scale[i]=1;}
            else {
                I k=pivot[j];
                scale[i]=double(z.gram[i*n+k])/(z.gram[k*n+k]-4);
            }
            group[i]=j;
            total[j]+=scale[i]*scale[i];
        }
        u.reduced=r;
    }
    bool propose(const System& z,V& answer)const{
        answer.fill(0);
        if(!r) return true;
        V rhs;
        A block;
        for(I j=0;j<r;++j){
            I k=pivot[j];
            rhs[j]=z.b[k];
            block[j*r+j]=z.h[k*n+k]-4+4/total[j];
            for(I i=j+1;i<r;++i) block[j*r+i]=z.h[k*n+pivot[i]];
        }
        I info;
        scipy_dpotrf_(&low,&r,block.data(),&r,&info);
        if(info) return false;
        scipy_dpotrs_(&low,&r,&unit,block.data(),&r,rhs.data(),&r,&info);
        if(info) return false;
        for(I i=0;i<n;++i) if(group[i]>=0)
            answer[i]=rhs[group[i]]*scale[i]/total[group[i]];
        return true;
    }
};
struct Fit {
    I method;
    Model baseline;
    std::unique_ptr<Slots> guesses;
    I used=0;
    explicit Fit(I k):method(k),baseline(k==5?2:0){
        require(k>=0&&k<6);
        if(k==3||k==4) guesses=std::make_unique<Slots>();
    }
    I step(const std::int16_t* raw,Report& r,Usage& u){
        if(method==0||method==5){
            Extra meta;
            I status=baseline.step(raw,false,r,meta);
            u.stored=meta.stored;u.hit=meta.hit;
            u.allocated=meta.memory+sizeof(Fit)-sizeof(Model);
            u.peak=meta.peak+sizeof(Fit)-sizeof(Model);
            return status;
        }
        auto& core=baseline.core;
        auto& z=core.system;
        u.allocated=u.peak=sizeof(Fit)+(guesses?sizeof(Slots):0);
        u.lines=used;
        require(!core.waiting&&std::fegetround()==FE_TONEAREST);
        r=Report{};
        std::fill_n(r.code,6,-1);r.rank=-1;
        {
            Measure m(r,apply);
            r.changed=z.advance(raw);
        }
        if(core.started&&!r.changed){
            r.q[5]=core.old;r.f[5]=core.offset;r.code[5]=-2;
            return 0;
        }
        L hint=0;
        if(guesses){
            Measure m(r,reset);
            hint=index_key(z);
            auto& e=(*guesses)[hint%cache_size];
            if(hint==e.hint){
                u.tested=1;
                if(!z.certify(e.q,e.f)){
                    r.q[5]=core.old=e.q;r.f[5]=core.offset=e.f;
                    u.hit=1;r.code[5]=0;
                    return 0;
                }
                u.miss=1;
            }
        }
        V answer;
        bool ok;
        if(method==3){
            Measure m(r,core.started?direct:boot);
            answer=solve(chol(z.h),z.b);
            ok=true;
        } else {
            Coordinate axes;
            {
                Measure m(r,iterative);
                axes.collect(z,method!=1,u);
            }
            {
                Measure m(r,direct);
                ok=axes.propose(z,answer);
            }
        }
        if(ok) ok=core.trial(answer,0,r);
        else {u.failed=1;r.code[0]=106;}
        core.started=true;
        if(!ok&&!core.recover(r)) return 1;
        core.old=r.q[5];core.offset=r.f[5];
        if(guesses){
            Measure m(r,reset);
            auto& e=(*guesses)[hint%cache_size];
            if(e.hint<0) ++used;
            e={hint,core.old,core.offset};
            u.lines=used;
        }
        return 0;
    }
};
struct Group {
    std::vector<std::unique_ptr<Fit>> members;
    Group(I kind,I size){
        require(size>0&&size<=24);
        members.reserve(size);
        for(I i=0;i<size;++i) members.push_back(std::make_unique<Fit>(kind));
    }
};
}

extern "C" void* start_group(I kind,I size){
    try{return new Group(kind,size);}catch(...){return nullptr;}
}
extern "C" void end_group(void* group){delete static_cast<Group*>(group);}
extern "C" std::size_t usage_size(){return sizeof(Usage);}
extern "C" std::size_t cache_bytes(){return sizeof(Slots);}
extern "C" I group_exact(void* ptr,I who,const I* q){
    try{return admit_precise(&static_cast<Group*>(ptr)->members.at(who)->baseline.core,q);}
    catch(...){return -1;}
}
extern "C" I group_batch(void* ptr,I count,const std::int16_t* stream,const std::uint8_t* who,
                         Report* records,Usage* costs){
    try{
        auto& group=*static_cast<Group*>(ptr);
        for(I i=0;i<count;++i){
            auto& u=costs[i];u=Usage{};
            L wall=timestamp(CLOCK_MONOTONIC),cpu=timestamp(CLOCK_THREAD_CPUTIME_ID);
            I status=group.members.at(who[i])->step(stream+packed*i,records[i],u);
            u.cpu=timestamp(CLOCK_THREAD_CPUTIME_ID)-cpu;
            u.wall=timestamp(CLOCK_MONOTONIC)-wall;
            if(status<0) return -1;
            if(status) return i+1;
        }
        return 0;
    }catch(...){return -1;}
}
