"""Authored differential stress, generated after the role reader was fixed. Evaluation only."""
from random import Random

def cases():
    rng=Random(3389071)
    rows=[]
    def add(family,lang,text,expected):
        rows.append((family,lang,text,None if expected is None else str(expected)))
    names=[("Anya","Otis"),("Dora","Inez"),("Wen","Rob"),("Finley","Niall"),("Asha","Cam"),("Luz","Ren")]
    zones=[("晴区","雨区"),("北园","南园"),("荷塘","柳林"),("红场","紫场"),("前台","后台"),("金队","木队")]
    for i,((x,y),(u,v)) in enumerate(zip(names,zones)):
        n=rng.randrange(17,70)
        d=rng.randrange(2,14)
        for j in (0,1):
            a,b=(x,y)[j],(u,v)[j]
            add("individual","e",f"{x} keeps {n} flags. {y} keeps {d} flags. How many flags does {a} keep?",(n,d)[j])
            add("individual","z",f"{u}现有{n}面旗，{v}现有{d}面旗。{b}现有多少面旗？",(n,d)[j])
            add("reverse","e",f"{x} has {n} kites. {x} has {d} more kites than {y}. How many kites does {a} have?",(n,n-d)[j])
            add("reverse","z",f"{u}有{n}个灯笼，{u}比{v}少{d}个。{b}有多少个灯笼？",(n,n+d)[j])
            add("synonym","e",f"{x} is the owner of {n} medals and {y} is the owner of {d} medals. How many medals does {a} own?",(n,d)[j])
            add("synonym","z",f"{u}分得了{n}枚奖章，{v}分得了{d}枚奖章。{b}分得了多少枚？",(n,d)[j])
        add("ambiguous","e",f"{x} has {n} pears and {y} has {d} pears. How many pears does Reyna have?",None)
        add("ambiguous","z",f"{u}有{n}个轮子，{v}有{d}个轮子。新仓库有多少个轮子？",None)
        add("impossible","e",f"{x} and {y} together have {n} bowls. {x} has {n+2*d} more than {y}. How many bowls does {x} have?",None)
        add("impossible","z",f"{u}与{v}共有{n}个花盆。{u}比{v}多{n+2*d}个。{u}有几盆？",None)
        add("mixed_objects","e",f"{x} owns {n} notebooks and {y} owns {d} balls. How many notebooks belong to {y}?",None)
        add("mixed_objects","z",f"{u}有{n}个水壶，{v}有{d}个水桶。{v}有几个水壶？",None)
        c=rng.randrange(2,12)
        used=rng.randrange(120,670)
        saved=rng.randrange(30,90)
        gone=rng.randrange(12,30)
        free=1000*c-used
        after=used+saved-gone
        for k,(en,cn,result) in enumerate([("free","可用",1000*c-after),("occupied","已用",after)]):
            add("storage_chain","e",f"The disk capacity is {c} GB. It has {used} MB in use. A process writes {saved} MB and deletes {gone} MB. How many MB are {en} now?",result)
            add("storage_chain","z",f"设备容量{c} GB，空闲{free} MB。先删除{gone} MB，再写入{saved} MB。现在{cn}多少 MB？",result)
            add("storage_alt","e",f"The memory capacity is {c} GB. Initially {used} MB are occupied. A file of {saved} MB is copied. Then {gone} MB are erased. How many MB are {en}?",result)
            add("storage_alt","z",f"内存总量{c} GB，已占用{used} MB。暂时预留{saved} MB，释放{gone} MB。还剩多少 MB？" if not k else f"内存总量{c} GB，已占用{used} MB。暂时预留{saved} MB，释放{gone} MB。已用多少 MB？",result)
        add("unobserved","e",f"A disk has capacity {c} GB. It stores {saved} MB of new files. How much free space is now available in MB?",None)
        add("unobserved","z",f"机器共有{c} GB 存储容量，刚删除{gone} MB。现在还有多少 MB 可用空间？",None)
        add("impossible","e",f"A disk has {saved} MB free. A process writes {saved+gone} MB, then deletes {saved} MB. How many MB are free?",None)
        add("impossible","z",f"当前已用{used} MB，随后删除{used+gone} MB，再写入{saved} MB。已用多少 MB？",None)
        add("two_devices","e",f"Device X has {free} MB free. Device Y saves {saved} MB. How many MB are free on device X?",free)
        add("two_devices","z",f"甲盘有{free} MB 可用，乙盘写入{saved} MB。甲盘可用空间有多少 MB？",free)
        for err in (0,1):
            add("inventory_consistency","e",f"The capacity is {c} GB. Exactly {used} MB are occupied. Exactly {free+err} MB are free. How many MB are occupied?",None if err else used)
            add("inventory_consistency","z",f"磁盘容量{c} GB，已用{used} MB，剩余{free+err} MB。可用多少 MB？",None if err else free)
    rows=list(dict.fromkeys(rows))
    assert len(rows)==len({row[2] for row in rows})
    return rows
