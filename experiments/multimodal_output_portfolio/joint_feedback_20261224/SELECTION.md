# Fixed subset selection after seeing the mask audit

The intervention showed that removing video improved this reused evaluation partition. This motivates an exploratory test using training data to choose which information to consume. Do not disable video by default. Keep all four outputs. First generate the 14 additional training input masks, then use only training results to seal decisions. No retraining of the underlying checkpoint.

For full inputs compare keeping all, a mask maximizing the training pooled CE, and a mask maximizing training pooled CE subject to preserving mean training G, all four training qualities and full completion against all inputs. For each available nonempty set also evaluate its train-best submask under both criteria against retaining the entire available set. Break ties by more observed modalities then numerical order. The same fixed charges apply without giving credit for skipping a tower.

Compare the root F32 laws and their count16 quantization within each participant. Report the action loss using mean total variation distances to the full mask before and after rounding. These are paired feature interventions on one archive. Retain negative outcomes and report the full-input result even if a different subset performs better on evaluation.
