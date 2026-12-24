from dataclasses import dataclass
from itertools import product

@dataclass(frozen=True)
class Result:
    assignment: tuple[int, ...]
    objective: int
    early: bool

def solve(feasible, costs, prediction, radius=1):
    """Finite explicit binary set; exact fallback, not trained ACLAS."""
    n=len(costs)
    if len(prediction)!=n or type(radius) is not int or radius<0 or any(type(v) is not int or v not in (0,1) for v in prediction):
        raise ValueError("invalid prediction/radius")
    F=tuple(tuple(x) for x in feasible)
    if not F or any(len(x)!=n or any(type(v) is not int or v not in (0,1) for v in x) for x in F):
        raise ValueError("invalid or empty feasible set")
    if any(type(c) is not int for c in costs): raise ValueError("integer costs required")
    def cost(x): return sum(a*b for a,b in zip(x,costs))
    G=[x for x in F if sum(a!=b for a,b in zip(x,prediction))<=radius]
    lower=sum(min(0,c) for c in costs)
    if G:
        y=min(G,key=cost)
        if cost(y)==lower: return Result(y,cost(y),True)
    y=min(F,key=cost)
    return Result(y,cost(y),False)
