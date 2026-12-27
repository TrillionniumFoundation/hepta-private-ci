// Exhaustive latent completion checks over the agreed fixed row keys.
#include "../student_teacher_crossshards/layout.hpp"

struct FullVotes {
    Codes flags{};
    void row(const Example& x, U no){
        for(U id:x.ids) flags[id]|=U(1U<<no);
    }
    int state(U k) const{return std::min(2,int(flags[k]));}
};

struct Checks {
    Word labels=0,requests=0,ones=0,zeros=0,open=0,flips=0,fail_no=0;
    Word packed=0,plain=0,unions=0;
    void report() const{
        std::cout<<"{\"labels\":"<<labels<<",\"requests\":"<<requests
                 <<",\"ones\":"<<ones<<",\"zeros\":"<<zeros<<",\"pending\":"<<open
                 <<",\"changed_binding\":"<<flips<<",\"changed_to_no\":"<<fail_no
                 <<",\"packed\":"<<packed<<",\"plain\":"<<plain<<",\"unions\":"<<unions<<"}";
    }
};
struct Incidence {
    // Six bits for each key. Key 0 is never present.
    std::array<U,108> bytes{};
    void mark(int k,int slot){
        int pos=(k-1)*6+slot;
        bytes[pos/8]|=U(1U<<(pos%8));
    }
    bool intersects(int k,int subset) const{
        if(!k) return false;
        for(int slot=0;slot<6;++slot){
            int pos=(k-1)*6+slot;
            if((subset&(1<<slot)) && (bytes[pos/8]&(1U<<(pos%8)))) return true;
        }
        return false;
    }
};

static void examine(const Job& j,const Slots& order,int h,int step,
                    std::ifstream& actions,Checks& c){
    const int s=order[step==3?1:0];
    int missing=(step==3?3:1<<h)<<(2*s);
    FullVotes evidence{};
    Incidence support{};
    for(int actor=0;actor<3;++actor) for(int i=0;i<8;++i){
        const auto& x=j.bundle[actor][i];
        const int part=2*actor+i/4;
        for(U k:x.ids) support.mark(k,part);
        if(missing&(1<<part)) continue;
        if(step==3 && i/4==h) continue;
        evidence.row(x,x.veto);
    }
    c.plain+=144;
    c.packed+=(6*int(j.width)+7)/8;
    auto n=j.requests.size();
    std::vector<std::uint16_t> positive(n);
    std::vector<U> early(n*3);
    consume(actions,early.data(),early.size());
    const int first=step==3?0:h;
    int trials=0;
    for(int a=0;a<(step==3?17:16);++a) for(int b=0;b<(step==3?17:1);++b){
        auto model=evidence;
        for(int half=0;half<(step==3?2:1);++half){
            int mask=half?b:a;
            if(mask==16) continue; // inactive
            for(int r=0;r<4;++r)
                model.row(j.bundle[s][4*(first+half)+r],U((mask>>r)&1));
        }
        for(std::size_t i=0;i<n;++i) positive[i]+=predict(model,j.requests[i]);
        ++trials;
    }
    require(trials==(step==3?289:16));
    c.labels+=trials*n;
    c.requests+=n;
    for(std::size_t i=0;i<n;++i){
        U status=positive[i]==0?0:positive[i]==trials?1:2;
        U broad=early[3*i+1];
        const auto& q=j.requests[i];
        require(early[3*i+2]==status && early[3*i]==U(predict(evidence,q)));
        c.ones+=status==1;
        c.zeros+=status==0;
        c.open+=status==2;
        int top=5;
        while(top>=0 && !q[top]) --top;
        require(broad==U(top<0 || evidence.state(q[top])==2?0:2));
        U result=0;
        for(int layer=5;layer>=0;--layer){
            int k=q[layer];
            if(!k) continue;
            bool extra=support.intersects(k,missing);
            int visible=evidence.state(U(k));
            if(visible || extra){
                result=U(visible==2?0:extra?2:1);
                break;
            }
        }
        require(result==status);
        ++c.unions;
        // A change to just one admissible registered key can invalidate every
        // extra conclusion. All unknown labels are free to vary by assumption.
        if(broad==2 && status!=2){
            auto unbound=evidence;
            auto row=j.bundle[s][4*first];
            require(row.ids[top]!=q[top]);
            row.ids[top]=q[top];
            unbound.row(row,U(status==1));
            for(int r=1;r<4;++r) unbound.row(j.bundle[s][4*first+r],0);
            require(predict(unbound,q)!=bool(status));
            ++c.flips;
            c.fail_no+=status==1;
        }
    }
}

int main(int argc,char** argv){
    require(argc==3);
    auto all=load(argv[1]);
    std::ifstream actions(argv[2],std::ios::binary);
    std::size_t j=0;
    Checks withdrawn{},recovery{};
    for(const auto& panel:all) for(const auto& job:panel.jobs){
        int half=int(j/6%2);
        examine(job,orders[j%6],half,3,actions,withdrawn);
        examine(job,orders[j%6],half,5,actions,recovery);
        ++j;
    }
    require(j==2808 && actions.peek()==EOF);
    std::cout<<"{\"three\":";
    withdrawn.report();
    std::cout<<",\"five\":";
    recovery.report();
    std::cout<<"}\n";
}
