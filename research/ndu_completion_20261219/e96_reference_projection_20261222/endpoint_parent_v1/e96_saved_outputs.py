"""Route only mixed96 science to its join; retain original saved interval primitives."""
def check(boot,output,plan,phase,root):
    boot.need(phase=="science" and plan["schema"]=="hepta.e96.finite-backtrack-work.v1",
              "only_fixed_mixed96_actual_science")
    original=boot.load("e96_original_saved_arithmetic",root/"execution/saved_outputs.py")
    checker=boot.load("e96_backtrack_saved",root/"execution/e96_backtrack_saved.py")
    return checker.check(boot,output,plan,root,
                         (original.fraction,original.interval,original.minus,original.over))
