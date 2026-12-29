# A directed interval check for the frozen one-row decision

Scope is the exact-decimal example in hepta-private-ci at
0c1a5c11d94818196cf7aa8c506cbd6429f614be under
experiments/multimodal_output_portfolio/robust_joint_20261228.
No changes to the model, scientific runner, decision rules or observed data.
No assertion about general stopping rules or natural generation quality.

Run with the Python 3.12 standard library.

```sh
python3 -ISBO certificate.py | cmp - certificate.json
```

Let p be the probability of the outcome with payoff −8. The other outcome
has payoff 1.5, the comparator pays 0.4 and eta is 1. Equality of the two
exponential moments gives p* = (exp(1.1)−1)/(exp(9.5)−1). The certificate
encloses both exponentials by positive rational Taylor sums with a
geometric bound on the uncomputed tail. All subsequent products round
outwards to integers on the specified decimal grid. Each integer bound in
the JSON is divided by its row's scale. Two grids are checked separately.

The fixed-time residual is 20(1−p*)^n−1. It is strictly decreasing,
positive at 19,966 and negative at 19,967. This is a necessary count
under the stated deterministic all-good rule at a fixed sample count.

For Beta(1/2,1/2), zero bad observations among n trials have mixture
factor C(2n,n)/4^n. The second residual is that factor minus 20(1−p*)^n.
It is negative at 60,471 and positive at 60,472. Divide the factor by
(1−p*)^n to obtain E_n. Consecutive ratios are (2n+1)/((2n+2)(1−p*)),
increasing in n. The maximum of E_n up to 60,471 is therefore attained
at one endpoint. At zero it equals 1. At 60,471 it is strictly less
than 20. The next count is the first strict crossing.

This establishes the signs for the mathematical profile independently of
floating-point endpoints. It does not verify an implementation for all
profiles or equate a sample count with a number of deployed users.
