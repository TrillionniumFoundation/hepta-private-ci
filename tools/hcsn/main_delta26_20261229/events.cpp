// Persistent CPU research host. One live budget and one reveal per episode.
// There is no balance field in the reveal or deadline event.
#include <array>
#include <charconv>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
extern "C" uint32_t remaining(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);
using U = std::uint32_t;
using V = std::vector<U>;
struct Host {
    bool active = false;
    const bool intervention;
    U carry = 0;
    std::array<std::array<U, 4>, 4> late{};
    uint64_t calls = 0;
    explicit Host(bool which): intervention(which) {}
    void process(const std::string &s) {
        std::istringstream in(s);
        std::string op, token;
        V args;
        in >> op;
        while (in >> token) {
            U item;
            auto res = std::from_chars(token.data(), token.data()+token.size(), item);
            if (res.ec!=std::errc{} || res.ptr!=token.data()+token.size() || args.size()>=21) {
                reject();
                return;
            }
            args.push_back(item);
        }
        if (op=="open" && !active && args.size()==21) {
            // Guard the C ABI. No untrusted plans reach checked arithmetic on invalid domains.
            uint64_t used = uint64_t(args[1])+args[2]+args[3]+args[4];
            if (used > args[0]) { reject(); return; }
            auto value = remaining(args[0],args[1],args[2],args[3],args[4]);
            ++calls;
            if (intervention && value>0) --value;
            carry = value;
            for (int j=0;j<4;++j) for (int i=0;i<4;++i) late[j][i]=args[5+4*j+i];
            active=true;
            emit("ready",value,carry);
        } else if (op=="reveal" && active && args.size()==1 && args[0]<4) {
            auto &row=late[args[0]];
            uint64_t used=uint64_t(row[0])+row[1]+row[2]+row[3];
            if (used > carry) { reject(); return; }
            auto left = remaining(carry,row[0],row[1],row[2],row[3]);
            ++calls;
            active=false;
            emit("settled",carry,left);
            carry=0;
        } else if (op=="deadline" && active && args.empty()) {
            active=false;
            emit("expired",carry,carry);
            carry=0;
        } else reject();
    }
    void emit(const char *name,U available,U left) const {
        std::cout<<name<<' '<<available<<' '<<left<<' '<<calls<<std::endl;
    }
    void reject() const { emit("rejected",0,0); }
};
int main(int argc,char **argv) {
    if (argc!=2 || (std::string(argv[1])!="real" && std::string(argv[1])!="intervene")) return 3;
    Host session(std::string(argv[1])=="intervene");
    std::string s;
    while (std::getline(std::cin,s)) session.process(s);
    return session.active ? 2 : 0;
}
