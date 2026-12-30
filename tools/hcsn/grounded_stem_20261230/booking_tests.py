from pathlib import Path
import sys,json
import booking_events as model
import booking_slots as lookup
def validate():
    w=model.validate(model.table())
    en=model.classify("Could you confirm two rooms at this hotel for three nights?",w)
    zh=model.classify("请您确认订这家酒店的两间房，住三晚。",w)
    assert en["hotel"] and zh["hotel"] and en["verify"] and zh["verify"]
    assert model.domain((8,8,0))==None
    assert model.domain((8,10,0))=="hotel"
    samples=[("Reservation for two diners at 6:05 PM tomorrow","restaurant",{"people":2,"date":"tomorrow","time":"18:05"}),
             ("明天下午六点零五分，餐馆预订两位","restaurant",{"people":2,"date":"tomorrow","time":"18:05"}),
             ("two rooms at the hotel for three nights starting January 11","hotel",{"rooms":2,"nights":3,"date":"01-11"}),
             ("预定酒店一月十一日两间房住三晚","hotel",{"rooms":2,"nights":3,"date":"01-11"})]
    for a,d,y in samples:
        assert lookup.extract(a,d)==y,(a,lookup.extract(a,d))
    for t in range(256):
        assert model.release(tuple(t>>i&1 for i in range(8)))==(t==255)
    print(len(samples),256)
if __name__=="__main__":
    validate()
