// Rebuild the 29 action counts from slot bitsets and direct H components.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using u8=std::uint8_t;
using U=std::uint32_t;
template<class T, size_t n> using Arr=std::array<T,n>;
void test(bool pass){ if(!pass) throw std::runtime_error("invalid action record"); }

struct Stream {
    std::ifstream inp;
    Stream(const char *f, const char *tag) : inp(f,std::ios::binary){
        char b[4];
        inp.read(b,4);
        test(inp.good() && std::string(b,4)==tag);
    }
    U num(int bytes=1){
        U value=0;
        for(int i=0;i<bytes;i++){
            int v=inp.get();
            test(v>=0);
            value|=U(v)<<(8*i);
        }
        return value;
    }
    void discard(U n){ inp.ignore(n); test(inp.gcount()==n); }
};

struct Snapshot {
    Arr<U,145> index{};
    Arr<int,24> code{};
    U yes=0,no=0;
    U mask(int actor,int half)const{ return U(15)<<(8*actor+4*half); }

    void load(Stream &input,Stream &roles){
        int count=roles.num();
        test(count>0 && count<=24);
        Arr<int,145> small{},raw{};
        small.fill(-1); raw.fill(-1);
        for(int i=0;i<count;i++){
            int k=roles.num(),coarse=roles.num();
            test(k>=1 && k<=144 && coarse<180 && small[k]<0);
            small[k]=coarse;
        }
        test(roles.num()==U(count));
        for(int i=0;i<count;i++){
            int k=roles.num(),state=roles.num(2);
            test(k>=1 && k<=144 && state<1440 && state/8==small[k] && raw[k]<0);
            raw[k]=state;
        }
        U width=input.num();
        test(width>=1 && width<=144);
        for(int i=0;i<24;i++){
            for(int j=0;j<6;j++){
                U id=input.num();
                test(id>=1 && id<=width);
                if(j==0){ code[i]=raw[id]; test(code[i]>=0); }
                index[id]|=U(1)<<i;
            }
            int sign=input.num();
            test(sign<=1);
            (sign?no:yes)|=U(1)<<i;
        }
    }

    bool pure(U m)const{ return m && !(m&no); }
    bool priced(U m)const{ return 4*std::popcount(m&yes)>std::popcount(m&no); }
    static int distance(int a,int b){
        return (a/144%2!=b/144%2)+(a/48%3!=b/48%3)+(a/8%6!=b/8%6)
            +std::popcount(U((a^b)&7));
    }
    using Level=Arr<U,10>;
    U top(const Level &available,U live,int max_level)const{
        for(int j=0;j<max_level;j++) if(available[j]&live) return available[j]&live;
        return 0;
    }

    void pred(const Level &available,int query,U live,u8 *out)const{
        U primary=top(available,live,6);
        out[0]=pure(primary);
        if(primary){
            for(int j=1;j<6;j++) out[j]=out[0];
            return;
        }
        U last=available[9]&live;
        U close=0;
        int d=20;
        for(U rows=last;rows;rows&=rows-1){
            int i=std::countr_zero(rows);
            int step=distance(code[i],query);
            if(step<d){ d=step; close=0; }
            if(step==d) close|=U(1)<<i;
        }
        out[1]=pure(top(available,live,10));
        out[2]=pure(last); out[3]=priced(last);
        out[4]=pure(close); out[5]=priced(close);
    }

    int guard(const Level &available,U live,U gap,int size)const{
        U m=top(available,live|gap,size);
        if(!m || (m&live&no)) return 0;
        return m&gap ? 2 : 1;
    }

    Level candidates(const Arr<U,6> &keys,int query) const{
        Level v{};
        for(int j=0;j<6;j++) v[j]=index[keys[5-j]];
        for(int i=0;i<24;i++){
            test(((v[5]>>i)&1u)==(code[i]==query));
            int divisors[]={8,48,144,288};
            for(int j=0;j<4;j++) if(code[i]/divisors[j]==query/divisors[j]) v[j+6]|=U(1)<<i;
        }
        return v;
    }

    Arr<u8,29> decisions(const Level &v,int query,int bucket,int parity)const{
        Arr<u8,29> out{};
        constexpr U all=(U(1)<<24)-1;
        U gap,late;
        if(bucket<3){
            late=mask(0,!parity)|mask(1,!parity)|mask(2,!parity);
            gap=U(255)<<(8*bucket);
        }else{
            late=all;
            gap=U(15)<<(4*(bucket-3));
        }
        U now=late & ~gap;
        pred(v,query,now,out.data());
        pred(v,query,late,out.data()+6);
        for(int j=0;j<6;j++) out[j+12]=out[j]!=out[j+6];
        int hard=guard(v,now,gap,10),prior=guard(v,now,gap,6);
        int bare=guard(v,now,all,10),wide=guard(v,now,all,6);
        test((hard==2 || hard==out[7]) && (prior==2 || prior==out[6]) && bare!=1);
        out[18]=hard==1;out[19]=hard==2;out[20]=prior==1;out[21]=prior==2;
        out[22]=bare==1;out[23]=bare==2;out[24]=wide==2;
        out[25]=bool(v[5]&now); out[26]=!out[25] && (v[9]&now);
        out[27]=bool(v[5]&late); out[28]=!out[27] && (v[9]&late);
        return out;
    }
};

int main(int argc,char **argv){
    test(argc==4);
    Stream data(argv[1],"HED1"),roles(argv[2],"MKR1");
    std::ofstream output(argv[3],std::ios::binary);
    output<<"HBR1";
    int serial=0;
    Arr<int,3> route{0,1,2};
    for(int group=0;group<6;group++){
        U n=data.num(4), r=data.num(4), jobs=data.num(2);
        test(roles.num(4)==n && roles.num(4)==r && roles.num(2)==jobs && jobs==468 && r<=1789);
        data.discard(4*n);
        std::vector<int> query(r);
        for(auto &h:query){ h=roles.num(2); test(h<1440); }
        std::vector<u8> counts(r*9*29);
        for(U i=0;i<jobs;i++){
            Snapshot model;
            model.load(data,roles);
            int parity=serial/6%2;
            for(U j=0;j<r;j++){
                Arr<U,6> ids{};
                for(auto &k:ids){ k=data.num(); test(k<=144); }
                auto state=model.candidates(ids,query[j]);
                for(int slot:{route[1],3+route[0]*2+parity}){
                    auto row=model.decisions(state,query[j],slot,parity);
                    for(U p=0;p<row.size();p++){
                        auto &value=counts[(j*9+slot)*29+p];
                        value+=row[p];
                        test(value<=156);
                    }
                }
            }
            data.discard(r);
            std::next_permutation(route.begin(),route.end());
            serial++;
        }
        output.write(reinterpret_cast<const char*>(counts.data()),counts.size());
        test(output.good());
    }
    test(serial==2808 && data.inp.get()<0 && roles.inp.get()<0);
}
