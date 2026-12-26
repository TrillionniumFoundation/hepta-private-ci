// Full information after settlement. Commit the proposed first actions and the active
// controller before receiving the first result. Do not expose the final pair until q.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

using I = std::int32_t;
using S = std::int64_t;
using W = std::int16_t;
using U = std::uint64_t;
using Byte = std::uint8_t;
constexpr U offset = U{1} << 46;
constexpr U unit = U{1} << 24;
constexpr U family = 7*20*2048*unit;
constexpr U solo = 20*2048*unit;
extern "C" U tandem_margin(U,U,U,U);
extern "C" U tandem_initial(U,U);
extern "C" U tandem_final(U,U,U);
extern "C" U solvency_step(U,U,U,U);

static void require(bool ok) {
    if (!ok) std::exit(2);
}

enum { SHARED, EARLY, LATE, FULL, BUY, REVERSE, LEADER, NONE, OPTIONS };
enum { ADMIT, MATCHED, SINGLE, SAME_LIMIT, DIRECT, DIRECT_FULL, DIRECT_LEADER, IDLE, RUNS };
using Wire = std::array<Byte,int(OPTIONS)+int(RUNS)>;
using Totals = std::array<I,2*RUNS+10>;

struct Row {
    S m=0,n=0,z=0,p=0;
    U margin() const {
        U value=tandem_margin(offset+m,offset+n,offset+z,offset+p);
        require(value<=8*offset);
        return value;
    }
    bool last(int u) const {
        U value=tandem_final(u,offset+n,offset+p);
        require(value<=1);
        return value;
    }
    void update(int c,int d,int e) {
        m+=c;
        if (d>0) p+=e;
        else if (d<0) n+=e;
        else z+=e;
    }
};

struct Item {
    int x=0,y=0,z=0;
    int result(int u) const { return u?z:y; }
};

struct Account {
    int funds=4096,first=0,u=0,q=0,recent=0,count=0;
    int open(Item policy) {
        first=(funds>=2176 && policy.x);
        return first;
    }
    int next(Item policy,int b,int c) {
        u=first*b;
        funds+=c*u;
        recent=c*u;
        require(funds>=1088*u);
        q=(funds>=1088 && policy.result(u));
        return q;
    }
    int close(int d,int e) {
        int v=((q-u)*d>0)?q:u;
        funds+=e*v;
        recent+=e*v;
        count+=v+u;
        require(funds>=0);
        return recent;
    }
};

struct Series {
    Row track[4][2][2][2];
    Item menu[OPTIONS];
    Account actual[RUNS],paper[OPTIONS];
    I selected[RUNS]={NONE,NONE,NONE,NONE,BUY,FULL,LEADER,NONE};
    U evidence[NONE],single=unit;
    I cumulative[OPTIONS]={};
    I leader=SHARED,a=0,b=0,c=0;
    I when=-1,alone=-1,high=-1,index=0;
    I delayed=0,earned=0,waiting=0;
    I crossed=0;

    Series() {
        for (U &v:evidence) v=unit;
        menu[BUY]={1,1,1};
        menu[REVERSE]={1,1,0};
    }

    Wire start(int signal) {
        require(signal==0 || signal==1);
        a=signal;
        Wire wire{};
        for (int k=0;k<4;k++) {
            auto &r=track[k][k&1?a:0][1];
            U x=tandem_initial(r[0].margin(),r[1].margin());
            require(x<=1);
            menu[k].x=static_cast<int>(x);
        }
        menu[LEADER]=menu[leader];
        for (int k=0;k<OPTIONS;k++) {
            paper[k]=Account{};
            wire[k]=paper[k].open(menu[k]);
        }
        for (int j=0;j<RUNS;j++) wire[OPTIONS+j]=actual[j].open(menu[selected[j]]);
        return wire;
    }

    Wire advance(int valid,int value) {
        require((valid==0 || valid==1) && -1088<=value && value<=960);
        b=valid;
        c=value;
        Wire wire{};
        for (int k=0;k<4;k++) {
            auto &r=track[k][k&1?a:0][b][k&2?(c>0):0];
            menu[k].y=r.last(0);
            menu[k].z=r.last(1);
        }
        menu[LEADER]=menu[leader];
        for (int k=0;k<OPTIONS;k++) wire[k]=paper[k].next(menu[k],b,c);
        for (int j=0;j<RUNS;j++) wire[OPTIONS+j]=actual[j].next(menu[selected[j]],b,c);
        return wire;
    }

    void settle(int d,int e) {
        require(-1<=d && d<=1 && -1088<=e && e<=960);
        for (int j=0;j<RUNS;j++) actual[j].close(d,e);
        if (when<0) waiting+=actual[DIRECT].recent;
        else {
            delayed+=actual[DIRECT].recent;
            earned++;
        }
        int winner=NONE;
        for (int k=0;k<OPTIONS;k++) {
            int gain=paper[k].close(d,e);
            cumulative[k]+=gain;
            if (k==NONE) continue;
            U updated=solvency_step(evidence[k],2176+gain,4096,family);
            require(updated<=family);
            evidence[k]=updated;
            if (updated==family) {
                if (winner==NONE || cumulative[k]>cumulative[winner]) winner=k;
                if (k==BUY && high<0) {
                    high=index+1;
                    selected[SAME_LIMIT]=BUY;
                }
            }
        }
        if (winner!=NONE && when<0) {
            when=index+1;
            selected[ADMIT]=winner;
            selected[MATCHED]=BUY;
            for (U score:evidence) crossed+=score==family;
        }
        single=solvency_step(single,2176+paper[BUY].recent,4096,solo);
        require(single<=solo);
        if (single==solo && alone<0) {
            alone=index+1;
            selected[SINGLE]=BUY;
        }
        // Search over six behavior rules and skip, excluding the selector itself.
        int candidate=SHARED;
        for (int k=1;k<OPTIONS;k++) {
            if (k!=LEADER && cumulative[k]>cumulative[candidate]) candidate=k;
        }
        if (cumulative[candidate]>cumulative[leader]) leader=candidate;
        for (int k=0;k<4;k++) track[k][k&1?a:0][b][k&2?(c>0):0].update(c,d,e);
        index++;
    }

    Totals finish() const {
        Totals out{};
        for (int j=0;j<RUNS;j++) {
            out[j]=actual[j].funds-4096;
            out[RUNS+j]=actual[j].count;
        }
        auto x=out.begin()+2*RUNS;
        *x++=when;
        *x++=alone;
        *x++=high;
        *x++=selected[ADMIT];
        *x++=crossed;
        *x++=waiting;
        *x++=delayed;
        *x++=earned;
        *x++=cumulative[BUY];
        *x++=cumulative[FULL];
        require(x==out.end());
        return out;
    }
};

int main() {
    std::uint32_t shape[2];
    require(std::fread(shape,sizeof(shape),1,stdin)==1);
    unsigned count=shape[0],steps=shape[1];
    require(count>=1 && count<=1024 && steps>=1 && steps<=32768);
    std::vector<Series> series(count);
    std::vector<W> input(2*count);
    std::vector<Wire> output(count);
    static_assert(sizeof(Wire)==int(OPTIONS)+int(RUNS));
    auto read=[&](unsigned size) {
        require(std::fread(input.data(),sizeof(W),size,stdin)==size);
    };
    auto emit=[&]() {
        require(std::fwrite(output.data(),sizeof(Wire),count,stdout)==count);
        require(std::fflush(stdout)==0);
    };
    for (unsigned t=0;t<steps;t++) {
        read(count);
        for (unsigned j=0;j<count;j++) output[j]=series[j].start(input[j]);
        emit();
        read(2*count);
        for (unsigned j=0;j<count;j++) output[j]=series[j].advance(input[2*j],input[2*j+1]);
        emit();
        read(2*count);
        for (unsigned j=0;j<count;j++) series[j].settle(input[2*j],input[2*j+1]);
    }
    require(std::fgetc(stdin)==EOF && std::feof(stdin));
    for (auto &s:series) {
        auto out=s.finish();
        require(std::fwrite(out.data(),sizeof(I),out.size(),stdout)==out.size());
    }
    return 0;
}
