# Fixed public physics weight-patch replay

This evidence is a readback of the one already completed CPU experiment from source `12f8288394a1dfc904c383c684b659234aaf804e`. It does not run a model again. The four JSON files preserve all semantic fields; `ORIGINAL_BYTES.json` preserves the exact original file bytes and their hashes in base64. Whole ZIP, all 97 members, CRC and every member SHA256 were checked. Feature and logit arrays are not copied to this public metadata branch.

The frozen small/run2 author patch was evaluated on 640 fixed historical test jets, each original/edited and clean/soft1e-3: 2,560 jet evaluations in 80 batches of 32. The soft-response ratio is 0.06054741546451953 of the parent. Clean accuracy is 0.8296875 for both; NLL changes from 0.46754342495769086 to 0.46868471516469096. This is a partial fixed-patch mechanism replay. It is not a fresh holdout, all-perturbation or generator qualification, an agent rediscovery, or evidence of improved Hepta checkpoints.

The original checkpoint and complete archive members were authenticated. Whole multi-gigabyte containers were not downloaded or claimed verified. The original 570,150 changed parameter words and the full audit remain recorded, without confusing effective degrees of freedom with the literal edit count. No gradients or optimizer calls occurred in this replay.
