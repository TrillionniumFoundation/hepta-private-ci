"""Bind staged CE bytes to already saved finite count tables; no F64 law compiler or exp/log."""
import hashlib
import struct

Q = 1 << 52
Q_SQUARED = 1 << 104
DENOMINATOR = 1 << 208
PRODUCTS_PER_ENDPOINT = 470


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def from_saved_tables(tables, reward, owner):
    need = owner.boot.need
    need(type(reward) is bytes and len(reward) == 2560, "complete_saved_reward_payload")
    owner.bump("saved_CE_payloads_checked", 1)
    before = owner.actual["saved_law_integer_products"]
    def mul(a, b):
        need(type(a) is int and type(b) is int and 0 <= a <= DENOMINATOR
             and 0 <= b <= DENOMINATOR, "saved_count_product_domain")
        owner.bump("saved_law_integer_products", 1)
        value = a * b
        need(0 <= value <= DENOMINATOR, "saved_count_product_bound")
        return value
    p0 = tables["physical_p0"][0]
    a0, a1, a2 = (tables["actor_" + str(i)] for i in range(3))
    pt, pit = tables["physical_pt"], tables["physical_pit"]
    n = [None] * 320
    for i in range(10):
        n[i] = mul(mul(p0[i], a0[i][0]), Q_SQUARED)
        text, image = mul(p0[i], a0[i][1]), mul(p0[i], a0[i][2])
        continuation = mul(image, a2[i][1])
        n[210+i] = mul(mul(image, a2[i][0]), Q)
        for j in range(10):
            prefix = mul(text, pt[i][j])
            n[10+10*i+j] = mul(prefix, a1[10*i+j][0])
            n[110+10*i+j] = mul(prefix, a1[10*i+j][2])
            n[220+10*i+j] = mul(continuation, pit[i][j])
    need(owner.actual["saved_law_integer_products"] - before == PRODUCTS_PER_ENDPOINT
         and all(type(v) is int for v in n) and sum(n) == DENOMINATOR,
         "complete_saved_count_law_word_binding")
    mask = (1 << 64) - 1
    raw = b"".join(struct.pack("<4Q", *((v >> (64*j)) & mask for j in range(4))) for v in n)
    need(len(raw) == 10240, "complete_saved_four_limb_law")
    return dict(reward=identity(reward), numerators=identity(raw))
