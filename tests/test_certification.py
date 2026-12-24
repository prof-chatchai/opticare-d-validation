import itertools
import pytest
from opticare.certification import solve

def test_exhaustive():
    X=list(itertools.product((0,1),repeat=3))
    count=0
    for mask in range(1,256):
        F=[x for i,x in enumerate(X) if mask>>i&1]
        for c in itertools.product((-1,0,1),repeat=3):
            optimum=min(sum(a*b for a,b in zip(x,c)) for x in F)
            for p in X:
                r=solve(F,c,p)
                assert r.assignment in F and r.objective==optimum
                count+=1
    assert count==55080

def test_empty():
    with pytest.raises(ValueError): solve([], (1,), (0,))

def test_invalid():
    with pytest.raises(ValueError): solve([(2,)], (1,), (0,))

@pytest.mark.parametrize('prediction,radius', [((0.0,),1),((True,),1),((0,),1.5),((0,),True)])
def test_rr02_invalid_prediction(prediction,radius):
    with pytest.raises(ValueError): solve([(0,)], (1,), prediction,radius)
