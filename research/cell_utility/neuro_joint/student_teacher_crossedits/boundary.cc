// Equal-decision checks for an extremal repeated key and a changed re-enrollment.
// Renaming the unused original main removes C++ implicit return zero from that entry only.
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreturn-type"
#define main archived_compare_driver
#include "compare.cc"
#undef main
#pragma GCC diagnostic pop

template<class M>
static void refresh(const Job& first){
    M receiver{};
    receiver.add(0,first.bundle[0]);
    receiver.add(1,first.bundle[1]);
    require(receiver.state(1)==2);
    receiver.remove(0);
    require(receiver.state(1)==1);
    receiver.add(0,first.bundle[1]);
    require(receiver.state(1)==1);
    receiver.remove(1);
    require(receiver.state(1)==1);
    receiver.remove(0);
    require(receiver.state(1)==0);
}

int main(){
    Job first{};
    first.width=6;
    for(auto& shard:first.bundle) for(auto& row:shard){
        row.ids={1,2,3,4,5,6};
        row.veto=0;
    }
    first.bundle[0][0].veto=1;
    Models state{};
    Audit result{};
    std::get<Cached>(state).prepare(first);
    for(int j=0;j<3;++j){
        each(state,[&](auto& m){m.add(j,first.bundle[j]);});
        verify(state,truth(first.bundle,(2<<j)-1),result,(2<<j)-1);
    }
    require(std::get<Step>(state).w[6]==std::ldexp(1.0,-24));
    require(std::get<WarmMean>(state).w[6]==1.0/24);
    for(const auto& order:orders){
        int mask=7;
        for(int slot:order){
            each(state,[&](auto& m){m.remove(slot);});
            mask^=1<<slot;
            verify(state,truth(first.bundle,mask),result,mask);
        }
        for(int slot:order){
            each(state,[&](auto& m){m.add(slot,first.bundle[slot]);});
            mask^=1<<slot;
            verify(state,truth(first.bundle,mask),result,mask);
        }
    }
    refresh<Edit>(first); refresh<Cold>(first); refresh<Direct>(first); refresh<Step>(first);
    refresh<ColdMean>(first); refresh<WarmMean>(first);
    Cached baseline{};
    baseline.prepare(first);
    baseline.add(0,first.bundle[0]);
    baseline.remove(0);
    require(baseline.state(1)==0 && baseline.map[1]!=0);
    baseline.add(0,first.bundle[1]);
    require(baseline.state(1)==2); // Stale by design until the retained map is rebuilt.
    std::cout<<"{\"normalized_denominator\":24,\"step_denominator\":16777216,"
               "\"last_key_retained\":true,\"refresh_ok\":6,\"stale_cache\":true}\n";
}
