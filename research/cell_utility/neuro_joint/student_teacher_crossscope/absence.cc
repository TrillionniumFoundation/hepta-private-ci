// Necessity and sufficiency of one-sided per-slot absence statements.
#include "../student_teacher_crossshards/layout.hpp"

struct Set {
    Codes status{};
    void put(const Keys& keys,bool veto){
        for(U k:keys) status[k]=std::max(status[k],U(veto?2:1));
    }
    int state(U k) const{return status[k];}
};
struct Stats {
    Word asks=0,proved=0,minima=0,negative=0,excluded=0,pairs=0,records=0;
    std::array<Word,6> depth{};
    void show() const{
        std::cout<<"{\"requests\":"<<asks<<",\"settled\":"<<proved<<",\"witnesses\":"<<minima
                 <<",\"absent\":"<<negative<<",\"excluded\":"<<excluded
                 <<",\"slots_with_key_counted_once\":"<<pairs<<",\"models\":"<<records<<",\"by_layer\":[";
        for(int i=0;i<6;++i) std::cout<<(i?",":"")<<depth[i];
        std::cout<<"]}";
    }
};

static int infer(const Keys& keys,const Set& known,int unknown,const Codes& excluded){
    for(int layer=5;layer>=0;--layer){
        int k=keys[layer];
        if(!k) continue;
        if(known.state(U(k))==2) return 0;
        if(unknown&~excluded[k]) return 2;
        if(known.state(U(k))==1) return 1;
    }
    return 0;
}

static void certify(const Job& job,const Slots& route,int half,int step,
                    std::ifstream& input,Stats& total,Codes& union_certificate){
    int source=route[step==3?1:0];
    int pending=(step==3?3:1<<half)<<(2*source);
    Set known;
    Codes forbidden{};
    for(int k=1;k<=job.width;++k) forbidden[k]=U(pending);
    for(int s=0;s<3;++s) for(int i=0;i<8;++i){
        const auto& row=job.bundle[s][i];
        int slot=s*2+i/4;
        if((pending>>slot)&1){
            for(U k:row.ids) forbidden[k]&=U(~(1U<<slot));
        }else if(step!=3 || i/4!=half) known.put(row.ids,row.veto);
    }
    Codes need{};
    std::vector<U> fixed(job.requests.size()*3);
    consume(input,fixed.data(),fixed.size());
    for(std::size_t i=0;i<job.requests.size();++i){
        const auto& q=job.requests[i];
        int answer=fixed[3*i+2];
        require(infer(q,known,pending,forbidden)==answer);
        ++total.asks;
        if(answer==2) continue;
        ++total.proved;
        require(bool(answer)==predict(known,q));
        for(int d=5;d>=0;--d){
            U k=q[d];
            if(!k) continue;
            if(known.state(k)==2) break;
            require(forbidden[k]==pending);
            if(!need[k]){
                ++total.pairs;
                for(int slot=0;slot<6;++slot) if((pending>>slot)&1){
                    // Keep the chosen slot active. Optional other slots may
                    // stay inactive. Change only this formerly absent fact.
                    Set changed=known;
                    int offset=4*(slot%2);
                    for(int j=0;j<4;++j){
                        auto ids=job.bundle[slot/2][offset+j].ids;
                        if(!j){ require(ids[d]!=k); ids[d]=k; }
                        changed.put(ids,!j && answer==1);
                    }
                    require(predict(changed,q)!=bool(answer));
                    Codes less=forbidden;
                    less[k]&=U(~(1U<<slot));
                    require(infer(q,known,pending,less)==2);
                    ++total.minima;
                    ++total.depth[d];
                }
                need[k]=U(pending);
            }
            if(known.state(k)==1) break;
        }
    }
    for(std::size_t i=0;i<job.requests.size();++i){
        require(infer(job.requests[i],known,pending,need)==fixed[3*i+2]);
    }
    for(int k=1;k<=job.width;++k){
        total.negative+=__builtin_popcount(unsigned(forbidden[k]));
        total.excluded+=__builtin_popcount(unsigned(need[k]));
        union_certificate[k]|=need[k];
    }
    ++total.records;
    require(total.minima==total.excluded);
}

int main(int argc,char** argv){
    require(argc==3);
    auto dataset=load(argv[1]);
    std::ifstream input(argv[2],std::ios::binary);
    require(bool(input));
    Stats three,five;
    Word rank=0,lower=0,global=0;
    for(const auto& panel:dataset) for(const auto& job:panel.jobs){
        Codes needed{},membership{};
        for(int s=0;s<3;++s) for(int i=0;i<8;++i)
            for(U k:job.bundle[s][i].ids)
                membership[k]|=U(1U<<(2*s+i/4));
        const auto& route=orders[rank%6];
        certify(job,route,(rank/6)%2,3,input,three,needed);
        certify(job,route,(rank/6)%2,5,input,five,needed);
        for(int k=1;k<=job.width;++k){
            require(membership[k] && !(needed[k]&membership[k]));
            lower+=__builtin_popcount(unsigned(needed[k]));
            global+=6-__builtin_popcount(unsigned(membership[k]));
        }
        ++rank;
    }
    require(rank==2808 && input.peek()==EOF && lower==three.minima+five.minima);
    std::cout<<"{\"three\":";
    three.show();
    std::cout<<",\"five\":";
    five.show();
    std::cout<<",\"observed\":"<<lower<<",\"all\":"<<global<<"}\n";
}
