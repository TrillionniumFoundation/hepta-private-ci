"""Independent constructed controls, not derived from external answer keys. No file or network input."""
import json
from collections import Counter
from fractions import Fraction as F
from program import field, Reader, direct


def cases():
    # Vary magnitudes and clause order. All values derived directly from latent causes.
    for j in range(1,13):
        speed,hours=5+2*j,2+j
        d=speed*hours
        yield "motion",f"A rover can travel {d} miles at {speed} miles per hour. How many minutes are needed?",str(60*hours)
        yield "motion",f"A cart travels {speed} miles per hour across a {d} miles stretch. How many minutes will it take?",str(60*hours)
        second=7+3*j
        length=(speed+second)*hours
        yield "meeting",f"From opposite sides two cars go at {speed} mph and {second} mph. On a road of {length} miles how long until they meet?",str(hours)
        yield "meeting",f"On a road {length} miles long cars head for opposite ends at {speed} mph and {second} mph. How long until they meet?",str(hours)
        yield "separation",f"Two drones head in the same direction at {speed} mph and {second} mph. How long until {(second-speed)*hours} miles apart?",str(hours)
        mass,oz=j+7,j
        yield "unit",f"A parcel shows {oz} ounces in addition to {mass} pounds. How many ounces in total?",str(16*mass+oz)
        distance=(hours+3)*speed
        yield "duration",f"How long will cars travel to cover {distance} km at {speed} km per hour?",str(hours+3)
        shipment=3*j+7
        yield "stack",f"每箱有{shipment}块金属片，调来{hours}箱，一共有多少块？",str(shipment*hours)
        yield "sum",f"左边{j+1}台，右边{j+2}台，仓里共有多少台？",str(2*j+3)
        yield "share",f"把{hours*shipment}个纸环平均分给{hours}人，每人有几个？",str(shipment)
        yield "residue",f"桌上有{j+5}支试笔，用去{j}支，还剩多少支？",str(5)
        yield "gcd",f"We need identical sets using {5*j} stones and {7*j} ribbons with no items left. What is the greatest number of sets?",str(j)
        yield "time",f"Two beacons blink every {3*j} minutes and every {4*j} minutes. When will they align again?",str(12*j)
        yield "adverse_rate",f"At {speed} miles per hour a car will travel a route of {d} miles, passing {j} lamps. How many minutes in motion?",str(60*hours)
        yield "adverse_extra",f"主库有{j+1}台，分库有{j+2}台。编号为{j+8}的巡查员想知道，两库一共有多少台？",str(2*j+3)
        # Confounder without another numeral. It changes the requested path.
        yield "adverse_double",f"A cyclist travels {speed} miles per hour on a path of {d} miles, then retraces it. How many minutes in motion?",str(120*hours)
        # Same dimensions and numeric order, but negated extraction of a component.
        yield "adverse_role",f"左边有{j+5}台，右边少了{j}台，两边一共有多少台？",str(j+10)
        yield "unknown",f"One truck travels {speed} km. How long is the stop?",None
        yield "unknown",f"A car travels {speed} mph for an unknown period. What altitude is safest?",None
        yield "unknown",f"墙上标注{j}个标签和{j+7}个序号，是否应当更换？",None
        yield "unknown",f"有{j}个盒子，颜色未知，还有{j+1}个盒子。一共多少个？",None
        yield "unknown",f"For the {hours}th time two numbers appear. What is the missing operation?",None
        yield "unknown",f"Consider {j} pounds and {j+1} feet. How many ounces can travel?",None


def test():
    results={}
    for mode in ["normal","ordered","one","wrong","weak","none","direct"]:
        answer=direct if mode=="direct" else Reader(field(),mode).answer
        data={}
        for group,text,y in cases():
            table=data.setdefault(group,Counter())
            p=answer(text)
            table["n"]+=1
            label=("declined" if y is None else "skip") if p is None else ("right" if p==y else "wrong")
            table[label]+=1
        results[mode]={k:dict(v) for k,v in data.items()}
    assert results["normal"]==results["direct"]
    assert all(Reader(field()).answer(q)==direct(q) for _,q,_ in cases())
    return results


if __name__=="__main__":
    print(json.dumps(test(),sort_keys=True,indent=2))
