// Local, offline simulator projection. The caller separately checks the fixed input digest and rank.
#include <algorithm>
#include <array>
#include <cstdint>
#include <ctime>
#include <fstream>
#include <iostream>
#include <vector>

extern "C" int project(std::size_t, const std::uint8_t *, const std::uint8_t *, std::uint16_t *);
extern "C" int accumulate(std::size_t, const std::uint16_t *, const std::uint8_t *, std::int64_t *);

using Byte = std::uint8_t;
constexpr int cues[] = {18,32,33,34,46,54,55,58};
constexpr unsigned planes = 16;
constexpr unsigned cells = 65536;

static unsigned read32(const Byte *s) {
    return s[0] | (unsigned(s[1])<<8) | (unsigned(s[2])<<16) | (unsigned(s[3])<<24);
}

static void emit(std::ostream& out, unsigned n) {
    for (int i = 0; i < 4; ++i) out.put(char((n>>(i*8))&255));
}

int main(int argc, char** argv) {
    if (argc != 5 || !argv[3][0] || argv[3][1] || argv[3][0]<'0' || argv[3][0]>'3' ||
        !argv[4][0] || argv[4][1] || (argv[4][0]!='0' && argv[4][0]!='1')) return 2;
    const unsigned rank = argv[3][0]-'0';
    const bool reverse = argv[4][0]=='1';
    std::ifstream f(argv[1],std::ios::binary|std::ios::ate);
    const auto length = f.tellg();
    if (!f || length<272 || length>128*1024*1024) return 3;
    std::vector<Byte> bytes(static_cast<std::size_t>(length));
    f.seekg(0);
    if (!f.read(reinterpret_cast<char *>(bytes.data()),length)) return 4;
    const auto* head = bytes.data();
    if (read32(head)!=0x31305046 || read32(head+4)!=rank) return 5;
    const unsigned fields = read32(head+8);
    const unsigned n = read32(head+12);
    if (!n || !fields || fields>n || n>10000000 || bytes.size()!=272+8*n+4*fields) return 6;
    const auto* map = head+16;
    const std::clock_t start = std::clock();
    std::vector<Byte> packed(12*n);
    std::vector<Byte> label(n);
    unsigned p = 272, first = 0, previous = 0, seen = 0;
    for (unsigned i=0; i<fields; ++i) {
        if (p+4>bytes.size()) return 7;
        const unsigned g = bytes[p]+256*bytes[p+1];
        const unsigned width = bytes[p+2], target = bytes[p+3];
        p += 4;
        if (!width || width>64 || (target!=255 && target>=width) || first+width>n ||
            p+8*width>bytes.size() || g%4!=rank || g<previous) return 8;
        if (i==0 || g!=previous) ++seen;
        previous = g;
        Byte any = 0, many = 0;
        for (unsigned j=0; j<width; ++j) {
            const auto *s = head+p+j*8;
            if (bool(s[0]&1)!=(j==0) || !(s[7]&128)) return 9;
            for (int k=0; k<8; ++k) {
                const int bit = cues[k];
                if ((s[bit/8]>>(bit%8))&1) {
                    many |= any&(1u<<k);
                    any |= 1u<<k;
                }
            }
        }
        for (unsigned j=0; j<width; ++j) {
            const unsigned pos = reverse ? n-1-first-j : first+j;
            auto* dst = packed.data()+12*pos;
            std::copy_n(head+p+j*8,8,dst);
            const unsigned context = j | ((width-1)<<6) | (unsigned(j==1)<<12) |
                (unsigned(j+1==width)<<13) | (unsigned(j<4)<<14) | (unsigned(j+4>=width)<<15);
            dst[8] = context&255;
            dst[9] = context>>8;
            dst[10] = any;
            dst[11] = many;
            label[pos] = target==255 || width==1 ? 2 : unsigned(j==target);
        }
        first += width;
        p += 8*width;
    }
    if (first!=n || p!=bytes.size()) return 10;
    const auto ready = std::clock();
    std::vector<std::uint16_t> ids(planes*n);
    if (project(n,packed.data(),map,ids.data())) return 11;
    std::vector<std::int64_t> counts(planes*cells*2);
    if (accumulate(n,ids.data(),label.data(),counts.data())) return 12;
    const auto done = std::clock();
    unsigned occupied = 0;
    std::ofstream file(argv[2],std::ios::binary);
    for (unsigned i=0; i<planes*cells; ++i) {
        auto a=counts[2*i], b=counts[2*i+1];
        if (!a && !b) continue;
        if (a<0 || b<0 || a+b>n) return 13;
        ++occupied;
        emit(file,i);
        emit(file,unsigned(a));
        emit(file,unsigned(b));
    }
    file.close();
    if (!file) return 14;
    std::cout << fields << ' ' << n << ' ' << seen << ' ' << occupied << ' '
              << ready-start << ' ' << done-ready << ' ' << std::clock()-done << ' ' << CLOCKS_PER_SEC << '\n';
}
