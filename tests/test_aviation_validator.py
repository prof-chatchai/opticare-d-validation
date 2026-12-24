import copy, pytest
from opticare.aviation_validator import validate, objectives

BASE = {"teams": ["a", "b"], "tasks": ["t1", "t2", "t3"],
        "tasks_data": {"t1": {"duration": 4}, "t2": {"duration": 4}, "t3": {"duration": 2}},
        "start_window": {"t1": [0, 10], "t2": [0, 10], "t3": [0, 10]},
        "end_window": {"t1": [0, 10], "t2": [0, 10], "t3": [0, 10]},
        "calendar": {"a": [[0, 10]], "b": [[0, 6]]},
        "compatible_teams": {"t3": ["a"]}, "successors": {"t1": ["t2"]}, "same_allocation": [["t2", "t3"]]}
GOOD = {"t1": ("a", 0, 4), "t2": ("a", 4, 8), "t3": ("a", 8, 10)}

def test_valid_schedule():
    assert validate(BASE, GOOD) == []
    assert objectives(BASE, GOOD) == (1, 0)

@pytest.mark.parametrize("mut,frag", [
    ({"t3": None}, "unallocated"),
    ({"t3": ("b", 0, 2)}, "incompatible"),
    ({"t2": ("a", 4, 9)}, "duration"),
    ({"t2": ("a", 8, 12)}, "outside"),
    ({"t2": ("b", 4, 8)}, "unavailable"),
    ({"t2": ("a", 2, 6)}, "overlap"),
    ({"t1": ("a", 5, 9), "t2": ("a", 0, 4)}, "precedence"),
    ({"t2": ("b", 0, 4), "t3": ("a", 8, 10)}, "same_allocation"),
    ({"t1": ("zz", 0, 4)}, "unknown team"),
])
def test_invalid_schedules_rejected(mut, frag):
    s = copy.deepcopy(GOOD)
    for k, val in mut.items(): s[k] = (None, 0, 0) if val is None else val
    assert any(frag in m for m in validate(BASE, s)), validate(BASE, s)

def test_unallocated_allowed_flag():
    s = dict(GOOD); s["t3"] = (None, 0, 0)
    assert validate(BASE, s, allow_unalloc=True) == []
