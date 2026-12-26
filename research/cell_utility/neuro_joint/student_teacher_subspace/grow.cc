// Share the frozen update, exact-bound arithmetic, common fallback and direct baselines.
#include "../student_teacher_onlinefit/kernel.cc"
#include <cstring>
#include <memory>
#include <vector>

namespace {
constexpr I width=n+1,packed=n*(n+1)/2+n;
using Key=std::array<std::int16_t,packed>;
struct Memo {Key key; IV q,f;};
struct Extra {
    I prior,rank,gained,hit,stored,full,invalid,frozen;
    L memory,peak;
};
struct Anchor {
    A h{},factor{},u{},k{},lift{};
    V b{},x{},rhs{},shift{};
    IV rows{};
    I rank=0;
    bool ready=true;
    void init(const System& z,bool prior){
        if(prior) {
            for(I i=0;i<n;++i) h[i*n+i]=4;
        } else {h=z.h;b=z.b;}
        factor=chol(h);
        shift=x=solve(factor,b);
    }
    bool grow(const System& z){
        std::array<double,n*width> r;
        for(I j=0;j<n*n;++j) r[j]=z.h[j]-h[j];
        for(I i=0;i<n;++i) r[n*n+i]=z.b[i]-b[i];
        // Remove the image of earlier columns, keeping the old pivots fixed.
        for(I j=0;j<width;++j){
            V piv;
            for(I k0=0;k0<rank;++k0) piv[k0]=r[j*n+rows[k0]];
            for(I k0=0;k0<rank;++k0) if(piv[k0]!=0){
                for(I i=0;i<n;++i) r[j*n+i]-=u[k0*n+i]*piv[k0];
            }
            for(I k0=0;k0<rank;++k0) r[j*n+rows[k0]]=0;
        }
        I before=rank;
        while(rank<n){
            I largest=0;
            for(I k0=1;k0<n*width;++k0) if(std::abs(r[k0])>std::abs(r[largest])) largest=k0;
            double divisor=r[largest];
            if(std::abs(divisor)<=1e-8) break;
            I picked=largest%n;
            rows[rank]=picked;
            for(I i=0;i<n;++i) u[rank*n+i]=r[largest-picked+i]/divisor;
            for(I j=0;j<rank;++j){
                double reduce=u[j*n+picked];
                for(I i=0;i<n;++i) u[j*n+i]-=reduce*u[rank*n+i];
            }
            for(I j=0;j<width;++j){
                double remove=r[j*n+picked];
                for(I i=0;i<n;++i) r[j*n+i]-=remove*u[rank*n+i];
                r[j*n+picked]=0;
            }
            ++rank;
        }
        if(before==rank) return false;
        for(I j=0;j<rank;++j) for(I i=0;i<rank;++i) require(u[j*n+rows[i]]==double(i==j));
        rebuild();
        return true;
    }
    void rebuild(){
        ready=false;
        I info;
        A w=u;
        scipy_dpotrs_(&low,&n,&rank,factor.data(),&n,w.data(),&n,&info);
        if(info) return;
        scipy_dgemm_(&transpose,&normal,&rank,&rank,&n,&one,u.data(),&n,w.data(),&n,&zero,k.data(),&rank);
        scipy_dpotrf_(&low,&rank,k.data(),&rank,&info);
        if(info) return;
        scipy_dpotri_(&low,&rank,k.data(),&rank,&info);
        if(info) return;
        for(I i=0;i<rank;++i) for(I j=0;j<i;++j) k[i*rank+j]=k[j*rank+i];
        scipy_dgemm_(&normal,&normal,&n,&rank,&rank,&one,w.data(),&n,k.data(),&rank,&zero,lift.data(),&n);
        V origin;
        scipy_dgemv_(&transpose,&n,&rank,&one,u.data(),&n,x.data(),&unit,&zero,origin.data(),&unit);
        scipy_dgemv_(&normal,&rank,&rank,&one,k.data(),&rank,origin.data(),&unit,&zero,rhs.data(),&unit);
        shift=x;
        scipy_dgemv_(&normal,&n,&rank,&minus,lift.data(),&n,origin.data(),&unit,&one,shift.data(),&unit);
        ready=true;
    }
    bool candidate(const System& z,V& result)const{
        if(!ready) return false;
        result=shift;
        if(rank==0) return true;
        A small;
        V v;
        for(I j=0;j<rank;++j){
            v[j]=rhs[j]+z.b[rows[j]]-b[rows[j]];
            for(I i=j;i<rank;++i) {
                I idx=rows[j]*n+rows[i];
                small[j*rank+i]=k[j*rank+i]+z.h[idx]-h[idx];
            }
        }
        I info;
        scipy_dpotrf_(&low,&rank,small.data(),&rank,&info);
        if(info) return false;
        scipy_dpotrs_(&low,&rank,&unit,small.data(),&rank,v.data(),&rank,&info);
        if(info) return false;
        scipy_dgemv_(&normal,&n,&rank,&one,lift.data(),&n,v.data(),&unit,&one,result.data(),&unit);
        return true;
    }
};

struct Model {
    I kind;
    Algorithm core;
    std::unique_ptr<Anchor> anchor;
    std::vector<Memo> cache;
    L peak=0;
    explicit Model(I mode):kind(mode),core(mode==1?1:0){
        require(kind>=0&&kind<=5);
        if(kind>=3) anchor=std::make_unique<Anchor>();
        peak=memory();
    }
    L memory()const{return sizeof(Model)+(anchor?sizeof(Anchor):0)+cache.capacity()*sizeof(Memo);}
    bool project(Report& r,Extra& extra,I stage){
        V output;
        bool ok;
        {
            Measure event(r,direct);
            ok=anchor->candidate(core.system,output);
        }
        if(!ok) {++extra.invalid;r.code[stage]=106;return false;}
        return core.trial(output,stage,r);
    }
    void remember(const Key& current,Report& r,Extra& extra){
        Measure event(r,reset);
        bool growing=cache.size()==cache.capacity();
        L old=growing?L(cache.capacity()*sizeof(Memo)):0;
        cache.push_back({current,r.q[5],r.f[5]});
        peak=std::max(peak,memory()+old);
        extra.stored=I(cache.size());
    }
    I step(const std::int16_t* raw,bool freeze,Report& r,Extra& extra){
        extra=Extra{};
        extra.memory=memory();extra.peak=peak;
        if(kind<=1) return core.next(raw,r);
        require(!core.waiting&&std::fegetround()==FE_TONEAREST);
        r=Report{};
        std::fill_n(r.code,6,-1);r.rank=-1;
        bool first=!core.started;
        bool growing=kind==3||(kind==4&&!freeze);
        extra.frozen=!growing;
        extra.prior=extra.rank=anchor?anchor->rank:-1;
        extra.stored=I(cache.size());
        auto& z=core.system;
        {
            Measure event(r,apply);
            r.changed=z.advance(raw);
        }
        if(!first&&!r.changed){
            r.q[5]=core.old;r.f[5]=core.offset;r.code[5]=-2;
            return 0;
        }
        bool ok=false;
        Key current;
        if(kind==2){
            {
                Measure event(r,reset);
                I pos=0;
                for(I i=0;i<n;++i) for(I j=i;j<n;++j)
                    current[pos++]=std::int16_t(z.gram[i*n+j]-4*(i==j));
                for(I i=0;i<n;++i) current[pos++]=std::int16_t(z.rhs[i]);
                require(pos==packed);
                for(const auto& entry:cache) if(std::memcmp(entry.key.data(),current.data(),sizeof(Key))==0){
                    r.q[5]=core.old=entry.q;r.f[5]=core.offset=entry.f;
                    extra.hit=1;r.code[5]=-4;
                    return 0;
                }
            }
            V x;
            {
                Measure event(r,first?boot:direct);
                x=solve(chol(z.h),z.b);
            }
            ok=core.trial(x,0,r);
        } else {
            if(first){
                Measure event(r,boot);
                anchor->init(z,kind==5);
                if(kind==5) anchor->grow(z);
            }
            ok=project(r,extra,0);
            if(!ok && growing){
                bool built;
                {
                    Measure event(r,iterative);
                    built=anchor->grow(z);
                }
                if(built) ok=project(r,extra,1);
            }
            extra.rank=anchor->rank;extra.gained=extra.rank-extra.prior;
        }
        core.started=true;
        if(!ok&&!core.recover(r)) return 1;
        core.old=r.q[5];core.offset=r.f[5];
        if(kind==2) remember(current,r,extra);
        extra.memory=memory();extra.peak=peak;
        return 0;
    }
};
}

extern "C" void* start_model(I kind){
    try {return new Model(kind);} catch(...){return nullptr;}
}
extern "C" void finish_model(void* state){delete static_cast<Model*>(state);}
extern "C" I replace_exact(void* state,const I* q){
    return admit_precise(&static_cast<Model*>(state)->core,q);
}
extern "C" std::size_t extra_size(){return sizeof(Extra);}
extern "C" std::size_t entry_size(){return sizeof(Memo);}
extern "C" I process(void* state,I count,const std::int16_t* raw,I freeze,Report* records,Extra* detail){
    try{
        auto& model=*static_cast<Model*>(state);
        for(I i=0;i<count;++i){
            I stop=model.step(raw+i*packed,freeze!=0,records[i],detail[i]);
            if(stop<0) return -1;
            if(stop) return i+1;
        }
        return 0;
    } catch(...){return -1;}
}
