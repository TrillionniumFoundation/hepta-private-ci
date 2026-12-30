# Shared-latent link v1.1：补充源码

原v1包和菜单完整不改。本批source-only，理论见ADDENDUM_ZH.md；新增不除probability floor的log-ratio界、90维固定readout条件定理，以及Root指定C04的严格改进例。源码作者未执行候选。

预冻结菜单6个bound输入、C04两个端点t=1/4→33/128、8 joint atoms/16 components、1 prescribed update。静态预计419 checks；optimizer/training/native调用均为0。C04并非native body或完整STOP递归目标；非零e来自radical区间，而非训练critic误差。

完整审阅并核本批和原v1所有pin后，经Root正常执行：

~~~sh
python3 -B run_v11.py --v1-source /absolute/immutable_v1_source --output /absolute/new_output
~~~

原v1的SOURCE_PINS必须等于SHA256 8b8dc6d080f2c05df34beed71c60bdfe056097fd5a1b5ca18341fdf35ca24fff。原v1与本批各自放独立完整源码目录，不混入额外Python模块。output不存在且在两source目录之外。只用标准库，无安装。沿用120s/CPU100%/1GiB建议，服从正常profile；不自动提高gate。

5个完整产物：PAIRS.jsonl、C04_STEP.json、CHECKS.jsonl、SOURCE_IDENTITY.json、SUMMARY.json。create-only、每件4MiB/总12MiB，原失败与部分产物保留；未检出不调菜单。实际数据到齐后仍需saved-only独立核验，不以候选summary代替。

tight_ten_head_curve_bounds可接Root实际v2的10个同一t的0/1/2 triples；本批菜单不读取或计算784行。native parameter_j的p′=1/16不得重命名成单位方向。90维operator定理有不同且明确的全head单位方向证明，前提是固定body/features、无head反馈、固定payoff/δ/β。

解析常数10557/256是条件定理，不是native训练成功或数值误差已关闭。原v1主定理仍为canonical；本补充只收紧可证明适用的子合同。
