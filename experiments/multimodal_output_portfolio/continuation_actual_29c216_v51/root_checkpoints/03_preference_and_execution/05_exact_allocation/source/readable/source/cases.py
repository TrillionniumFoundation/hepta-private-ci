"""Six preregistered equations; not real generator qualities or fitted data.

All objectives are g.r - (r'Mr)/2. M=G'G+diag(d). The expected values are
manual equation consequences used after solving; never supplied to solver.
"""

CASES = (
 {"id": "Q1_INTERIOR_JOINT", "equation": "sum(r)-sum(r_i^2)/2; sum(r)<=1; 0<=r_i<=1",
  "problem": {"g": [[1,1]]*4, "gram": [], "diagonal": [[1,1]]*4,
              "lower": [[0,1]]*4, "upper": [[1,1]]*4, "cost": [[1,1]]*4, "budget": [1,1]},
  "expected": {"optimum": [7,8], "greedy": [1,2], "uniform": [7,8],
               "greedy_gap": [3,8], "uniform_gap": [0,1], "kind": "unique interior on active budget face"}},
 {"id": "Q2_COMMON_RISK_DEGENERATE", "equation": "s-s^2/2; s=sum(r)<=1; 0<=r_i<=1",
  "problem": {"g": [[1,1]]*4, "gram": [[[1,1]]*4], "diagonal": [[0,1]]*4,
              "lower": [[0,1]]*4, "upper": [[1,1]]*4, "cost": [[1,1]]*4, "budget": [1,1]},
  "expected": {"optimum": [1,2], "greedy": [1,2], "uniform": [1,2],
               "greedy_gap": [0,1], "uniform_gap": [0,1], "kind": "rank-one curvature; entire sum=1 face optimal"}},
 {"id": "Q3_RETURN_GAP_BOUNDARY", "equation": "3*r0+r1+r2+r3-sum(r_i^2)/2; sum(r)<=1; 0<=r_i<=1",
  "problem": {"g": [[3,1],[1,1],[1,1],[1,1]], "gram": [], "diagonal": [[1,1]]*4,
              "lower": [[0,1]]*4, "upper": [[1,1]]*4, "cost": [[1,1]]*4, "budget": [1,1]},
  "expected": {"optimum": [5,2], "greedy": [5,2], "uniform": [11,8],
               "greedy_gap": [0,1], "uniform_gap": [9,8], "kind": "single-coordinate optimum despite concavity"}},
 {"id": "Q4_INACTIVE_BUDGET", "equation": "(r0+2*r1+3*r2+4*r3)/4-sum(r_i^2); sum(r)<=2; 0<=r_i<=1",
  "problem": {"g": [[1,4],[1,2],[3,4],[1,1]], "gram": [], "diagonal": [[2,1]]*4,
              "lower": [[0,1]]*4, "upper": [[1,1]]*4, "cost": [[1,1]]*4, "budget": [2,1]},
  "expected": {"optimum": [15,32], "greedy": [1,4], "uniform": [1,4],
               "greedy_gap": [7,32], "uniform_gap": [7,32], "kind": "unconstrained optimum uses only 5/4 of budget 2"}},
 {"id": "Q5_UPPER_ACTIVE", "equation": "2*r0+r1+r2+r3-sum(r_i^2)/2; sum(r)<=1; r0<=1/10; others<=1",
  "problem": {"g": [[2,1],[1,1],[1,1],[1,1]], "gram": [], "diagonal": [[1,1]]*4,
              "lower": [[0,1]]*4, "upper": [[1,10],[1,1],[1,1],[1,1]], "cost": [[1,1]]*4, "budget": [1,1]},
  "expected": {"optimum": [24,25], "greedy": [1,2], "uniform": [24,25],
               "greedy_gap": [23,50], "uniform_gap": [0,1], "kind": "r0 upper bound active, other three interior"}},
 {"id": "Q6_UPPER_AND_LOWER_ACTIVE", "equation": "3*r0+r1-r2-sum(r_i^2)/2; sum(r)<=1; r0<=1/4; others<=1",
  "problem": {"g": [[3,1],[1,1],[-1,1],[0,1]], "gram": [], "diagonal": [[1,1]]*4,
              "lower": [[0,1]]*4, "upper": [[1,4],[1,1],[1,1],[1,1]], "cost": [[1,1]]*4, "budget": [1,1]},
  "expected": {"optimum": [19,16], "greedy": [23,32], "uniform": [5,8],
               "greedy_gap": [15,32], "uniform_gap": [9,16], "kind": "r0 upper and r2/r3 lower active"}}
)

NEGATIVE_CONTROLS = (
 {"id": "V1_WRONG_INTERIOR_MULTIPLIER", "case": "Q1_INTERIOR_JOINT", "change": "lambda_to_zero"},
 {"id": "V2_WRONG_REPORTED_OBJECTIVE", "case": "Q4_INACTIVE_BUDGET", "change": "value_plus_one"}
)
