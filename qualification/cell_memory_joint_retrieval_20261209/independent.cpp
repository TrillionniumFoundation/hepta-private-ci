#include <algorithm>
#include <cstdint>
#include <iostream>
#include <utility>
#include <vector>

// Dedicated p=3/4, c=1/16, four messages. Split U into two pairs
// of message sets. No primary cost function, cache, ordering or encoding used.
using Cost = std::pair<int,int>;
const Cost bad = {1000000, 1000000};
Cost add(Cost a, Cost b) { return {a.first+b.first, a.second+b.second}; }
int main() {
    constexpr int all = (1<<16)-1;
    std::vector<Cost> single(all+1), two(all+1, bad);
    std::vector<int> witness(all+1);
    for (int subset = 1; subset <= all; ++subset) {
        for (int digit = 0; digit < 4; ++digit) {
            int zero = 0, one = 0;
            for (int word = 0; word < 16; ++word)
                if (subset & (1<<word)) ((word>>digit)&1 ? one : zero)++;
            const int errors = std::min(zero, one);
            const Cost guess = {16*errors,0};
            const Cost request = {4*errors+zero+one,zero+one};
            single[subset] = add(single[subset],std::min(guess,request));
        }
    }
    std::uint64_t pairs=0, joins=0;
    for (int subset = 1; subset <= all; ++subset) {
        for (int left=(subset-1)&subset; left; left=(left-1)&subset) {
            const int right = subset ^ left;
            if (left > right) continue;
            ++pairs;
            const Cost combined=add(single[left],single[right]);
            if (combined < two[subset]) {
                two[subset]=combined;
                witness[subset]=left;
            }
        }
    }
    Cost best=bad;
    int left_pair=0;
    for (int a=1; a<all; ++a) {
        const int b=all^a;
        if (a>b || two[a]==bad || two[b]==bad) continue;
        ++joins;
        const Cost cost=add(two[a],two[b]);
        if (cost<best) {best=cost;left_pair=a;}
    }
    const int other=all^left_pair;
    std::cout << best.first << ' ' << best.second << ' ' << pairs << ' ' << joins
              << ' ' << witness[left_pair] << ' ' << (left_pair^witness[left_pair])
              << ' ' << witness[other] << ' ' << (other^witness[other]) << '\n';
}
