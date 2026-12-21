"""Fixed synthetic IEEE words; no actual checkpoint or state inputs."""
F32_WORDS = [0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x807fffff,
             0x00800000, 0x80800000, 0x3f800000, 0xbf800000,
             0x3eaaaaab, 0xbeaaaaab, 0x7f7fffff, 0xff7fffff]
F64_WORDS = [0, 0x8000000000000000, 1, 0x8000000000000001,
             0x000fffffffffffff, 0x800fffffffffffff, 0x0010000000000000,
             0x8010000000000000, 0x3ff0000000000000, 0xbff0000000000000,
             0x3fe0000000000000, 0xbfe0000000000000, 0x3fb999999999999a,
             0xbfb999999999999a, 0x7fefffffffffffff, 0xffefffffffffffff]


def score_cases():
    one = 0x3ff0000000000000
    first = {'name':'finite_max_bound', 'h': [one]*49, 'q': [0x7f7fffff]*147}
    second = {'name':'cancellation', 'h': [one, 0xbff0000000000000]*24+[one],
              'q': [F32_WORDS[i % len(F32_WORDS)] for i in range(147)]}
    q = [1]*49+[0x80000001]*49+[0]*49
    for i in (48, 97, 146): q[i] = 0
    third = {'name':'positive_below_floating_range', 'h':[1]*48+[one], 'q':q}
    fourth = {'name':'mixed_normal_subnormal',
              'h':[0x0010000000000000, 0xbff0000000000000, 0x3fb999999999999a]*16+[one],
              'q':[0x3eaaaaab, 0xbeaaaaab, 0x00800000]*49}
    return [first, second, third, fourth]


ARGMAX_CASES = [
    ([0]*6, [1]*6, 0), ([0]*6, [0,1,1,1,1,1], 1),
    ([100,2,2,-1,2,2], [0,1,1,1,1,1], 1),
    ([0,-2,-1,3,2,3], [1]*6, 3), ([0,1,1,1,5,5], [1,1,1,1,0,1], 5),
    ([-4,-3,-2,-1,0,1], [1,0,0,0,0,0], 0)]
