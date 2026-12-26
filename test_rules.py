from datetime import date
from rules import adjudicate

def claim(adm=date(2027,1,1), dis=None, amount=50000, **kw):
    return {"plan":"senior","age":65,"sum_insured":500000,"policy_start":date(2020,1,1),
            "admission":adm,"discharge":dis or date(adm.year,adm.month,adm.day+2),
            "diagnosis":"Pneumonia","network":True,
            "lines":[{"desc":"Pharmacy","category":"pharmacy","amount":amount}], **kw}

def test_brief_example_cap():
    assert adjudicate(claim(network=False))["payable_amount"] == 35000

def test_cutoff():
    old = adjudicate(claim(date(2026,12,28), date(2026,12,28), network=False))
    assert (old["claim_type"], old["payable_amount"]) == ("inpatient", 40000)
    assert adjudicate(claim(dis=date(2027,1,1)))["claim_type"] == "daycare"

def test_daycare_skips_room_cap():
    room = [{"desc":"Room","category":"room","amount":8000,"days":1}]
    r = adjudicate(claim(summary="Day-care", plan="family", lines=room))
    assert r["payable_amount"] == 8000

def test_daycare_cataract_non_network():
    r = adjudicate(claim(dis=date(2027,1,1), diagnosis="Cataract", network=False))
    assert r["payable_amount"] == 21000   # 30,000 sub-limit, then 30% co-pay

def test_daycare_keeps_waiting_period():
    r = adjudicate(claim(summary="day care", diagnosis="Cataract", policy_start=date(2026,1,1)))
    assert r["decision"] == "reject"

def test_unknown_network_goes_to_officer():
    assert adjudicate(claim(network=None))["decision"] == "query"
