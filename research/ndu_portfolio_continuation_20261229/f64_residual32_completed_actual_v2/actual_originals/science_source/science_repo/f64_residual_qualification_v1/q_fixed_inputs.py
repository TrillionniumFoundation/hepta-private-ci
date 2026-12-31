"""Independent fixed typed-input descriptions; never call either fixture factory."""


def expected_input(cid, name, a):
    a.tick("fixed_input_blueprint")
    zero, one = 0x0, 0x3ff0000000000000
    half, quarter = 0x3fe0000000000000, 0x3fd0000000000000
    neg_one, neg_half, neg_quarter = 0xbff0000000000000, 0xbfe0000000000000, 0xbfd0000000000000
    fields = [one, one, zero, zero, one, zero]
    atoms, reward, point, container = [(1, zero)], zero, zero, "tuple"
    if cid == "P01":
        fields[0] = fields[4] = 0x3e45798ee2308c3a
        atoms = [(0, 0xbe45798ee2308c3a), (1, zero)]
    elif cid == "P02":
        fields[5] = half
        atoms, reward, point = [(1, neg_half)], neg_half, neg_half
    elif cid == "P03":
        atoms = [(1, neg_one), (2, neg_half), (3, neg_quarter), (4, 0x8000000000000000)]
        point = 0xbfc0000000000000
    elif cid == "P04":
        atoms, point = [(1, 0x8000000000000001), (1, zero)], 0x8000000000000000
    elif cid == "P05":
        atoms = [(1, neg_one), (999999999, zero)]
    elif cid == "P06":
        fields[3] = half
        atoms, point = [(1, neg_one), (1, zero)], neg_quarter
    elif cid in ("P07", "P08", "P09"):
        fields[2], fields[4] = half, 0x4010000000000000 if cid == "P09" else 0x4000000000000000
        point = {"P07": 0xbe70000000000000, "P08": 0xbe70000000000001,
                 "P09": 0xc010000000000000}[cid]
    elif cid == "P10":
        fields[2], fields[3], fields[4] = half, quarter, 0x4010000000000000
        atoms, point = [(1, 0xc000000000000000), (1, zero)], neg_one
    elif cid == "R02":
        container = "list"
    elif cid == "R03":
        atoms = []
    elif cid == "R04":
        atoms = [(1, zero)] * 5
    elif cid in ("R05", "R06", "R07", "R08"):
        atoms = [({"R05": True, "R06": 1 << 32, "R07": 0, "R08": 1000000001}[cid], zero)]
    elif cid in ("R09", "R10", "R14"):
        fields[0] = {"R09": True, "R10": 1 << 64, "R14": zero}[cid]
    elif cid == "R11":
        fields[1] = 0x7ff0000000000000
    elif cid == "R12":
        point = 0x7ff8000000000001
    elif cid == "R13":
        fields[3] = neg_one
    elif cid == "R15":
        fields[4] = 0x4020000000000000
    elif cid == "R16":
        fields[2] = one
    elif cid == "R17":
        fields[3] = 0x4000000000000000
    elif cid == "R18":
        fields[5] = one
    elif cid == "R19":
        atoms = [(0, one), (1, zero)]
    elif cid == "R20":
        point = one
    else:
        a.check(cid in ("R01", "R21", "R22"), "FIXED_INPUT_CASE")
    def scalar(value):
        a.tick("fixed_input_scalar")
        return {"type": "bool", "value": value} if type(value) is bool else {
            "type": "int", "hex": format(value, "x")}
    problem = {"type": "bool", "value": True} if cid == "R01" else {
        "type": "WordProblem", "profile": {"type": "ProfileWords", "fields": {
            key: scalar(value) for key, value in zip(
                ("delta", "rho", "lam", "beta", "bound", "reward_bound"), fields)}},
        "atoms": {"type": container, "items": [
            {"type": "CountAtomWords", "count": scalar(n), "value": scalar(w)} for n, w in atoms]},
        "reward": scalar(reward), "candidate": scalar(point)}
    overrides = [["operation_limit", scalar(1)]] if cid == "R21" else (
                 [["deadline_ns", scalar(0)]] if cid == "R22" else [])
    return problem, overrides
