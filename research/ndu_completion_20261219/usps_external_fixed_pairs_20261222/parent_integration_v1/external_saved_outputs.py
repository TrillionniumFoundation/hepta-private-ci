"""Route the fixed external comparison; retain the original saved arithmetic."""
def check(boot,output,plan,phase,root):
    boot.need(phase=="science" and plan["schema"]=="ndu.external-fixed-three-work.v1",
              "only_fixed_external_three_pair_evaluation")
    original=boot.load("e96_original_saved_arithmetic",root/"execution/saved_outputs.py")
    checker=boot.load("external_saved_pairs",root/"execution/external_saved_pairs.py")
    return checker.check(boot,output,plan,root,
                         (original.fraction,original.interval,original.minus,original.over))
