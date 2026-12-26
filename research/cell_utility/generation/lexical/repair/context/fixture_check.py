"""Exercise the adapter using a public training identity and artificial settings only."""
from pathlib import Path
import sys

from ....data import require
from .. import fit,simulator as sim
from .adapt import Recipe,extended,Scenario,execute


def test_adapter(repo):
    keys,_ = fit.sources(repo)
    r = sim.inventory(repo,keys)[0]["train"][0]
    lib = extended(repo)
    a = sim.Local(lib,r)
    phone = a.world.user_tools.surroundings.phone_number
    account = a.world.tools.get_customer_by_phone(phone)
    line = a.world.tools._get_line_by_phone(phone)
    actions = (("set_user_location",dict(abroad=True)),("turn_roaming_off",{}),
               ("enable_roaming",dict(customer_id=account.customer_id,line_id=line.line_id)))
    initial = tuple(item for item in r.initial if item[0]=="set_user_info")
    goals = (("assert_mobile_data_status",{"expected_status":True},True),
             ("assert_internet_speed",{"expected_speed":1.},True))
    for restricted in (False,True):
        extra = (("turn_data_saver_mode_on",{}),) if restricted else ()
        u = Scenario(lib,Recipe(initial+actions+extra,True,goals))
        view = u.ask()
        require(view.speed and view.abroad and view.saver==restricted and not view.preference,
                "mock answer")
        require(execute(u,view,fit.hand(view.bits)%16,True)[0],"extended rules")
        require(not execute(u,view,fit.hand(view.bits)%16,False)[0],"omitted extension")
    v = Scenario(lib,Recipe(r.initial+actions,False,((sim.GOAL,dict(expected_status=True),True),)))
    answer = v.ask()
    require(execute(v,answer,fit.hand(answer.bits),True)[0],"mock composite goal")
    require(not execute(v,answer,fit.hand(answer.bits),False)[0],"omitted context")


if __name__=="__main__":
    test_adapter(Path(sys.argv[1]))
    print("Mock training fixture verified")
