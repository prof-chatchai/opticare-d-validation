import copy
from opticare.nurse_validator import parse, validate

TXT = """SECTION_HORIZON
14
SECTION_SHIFTS
D,480,
N,480,D
SECTION_STAFF
A,D=7|N=3,4800,1440,4,2,2,1
SECTION_DAYS_OFF
A,0
SECTION_SHIFT_ON_REQUESTS
A,1,D,5
SECTION_SHIFT_OFF_REQUESTS
A,2,D,7
SECTION_COVER
1,D,1,100,1
"""
INST = parse(TXT)
GOOD = {"A": {1: "D", 2: "D", 3: "D", 4: "D", 9: "D", 10: "D", 11: "D"}}

def test_objective_and_feasibility():
    v, o = validate(INST, GOOD)
    assert v == [] or all("min" in x for x in v)  # min-minutes may bind; no hard error of other kinds
    assert o == 7  # off-request on day 2 violated; on-request day 1 met; cover day 1 met

def _viol(mut):
    r = copy.deepcopy(GOOD); r["A"].update(mut); return validate(INST, r)[0]

def test_invalid_rosters_rejected():
    assert any("fixed day off" in x for x in _viol({0: "D"}))
    assert any("forbidden succession" in x for x in validate(INST, {"A": {3: "N", 4: "D"}})[0])  # D may not follow N
    assert not any("forbidden succession" in x for x in validate(INST, {"A": {3: "D", 4: "N"}})[0])
    assert any("consecutive" in x for x in _viol({5: "D", 6: "D"}))
    assert any("below min" in x for x in validate(INST, {"A": {1: "D"}})[0])
    assert any("too many weekends" in x for x in validate(INST, {"A": {5: "D", 12: "D"}})[0])
    assert any("unknown shift" in x for x in _viol({4: "X"}))
    assert any("unknown employee" in x for x in validate(INST, {"Z": {}})[0])
    assert any("outside horizon" in x for x in _viol({20: "D"}))


def test_roster_conflicts_detects_double_booking_and_ignores_identical_duplicates():
    from opticare.nurse_validator import roster_conflicts
    dbl = '<Employee ID="A"><Assign><Day>3</Day><Shift>D</Shift></Assign><Assign><Day>3</Day><Shift>N</Shift></Assign></Employee>'
    assert roster_conflicts(dbl) == ["A: day 3 assigned both D and N"]
    same = '<Employee ID="A"><Assign><Day>3</Day><Shift>D</Shift></Assign></Employee><Employee ID="A"><Assign><Day>3</Day><Shift>D</Shift></Assign></Employee>'
    assert roster_conflicts(same) == []
