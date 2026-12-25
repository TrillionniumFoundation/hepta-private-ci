"""Only the separately frozen robust-first-feasible successor uses this parent."""
def check(boot,output,plan,phase,root):
    boot.need(phase=="science" and plan["schema"]=="hepta.e96.robust-first-feasible.work.v1",
              "only_fixed_new_nine_gate_successor_science")
    original=boot.load("e96_original_saved_arithmetic",root/"execution/saved_outputs.py")
    checker=boot.load("robust_backtrack_saved",root/"execution/robust_backtrack_saved.py")
    return checker.check(boot,output,plan,root,
                         (original.fraction,original.interval,original.minus,original.over))
