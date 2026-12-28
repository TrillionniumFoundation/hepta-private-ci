# 原 v5 最终评估入口审阅

仅审阅已冻结源；本审阅未加载最终 test、运行模型或真实校准。原七源、原 selection 未改。

## 结论

- B chosen=parent **允许执行**。natural_evaluate.frozen_delta 返回零更新；parent/D/B/C四臂仍各自实际安装并完成全部推理与审计。
- 九B全收敛 **不是执行前提**。该标志在报告末尾参与 complete_predeclared_grid_converged 和 same_quality_grid_cost_comparison_eligible。目前B回退parent，原D/B完整网格同质量成本资格不成立；补充N不能改写旧B失败。
- C 为同ridge系统的PCG控制：同selected-D的rho/beta（Dparent才用预定0.001/16），同A/R，seed20261217随机顺序15配对，PCG true Frobenius1e−8、cap4096。eval仅读取封存C artifact并检查classes/delta/安装SHA，不重拟合。
- 原入口先核源/环境/selectionSHA/profile/protocol/input，再create-only EVALUATION_STARTED，随后load_split(test)。独立选择审计及新增protocol/new selection先冻结的门须由外围执行回执实现，原CLI没有audit参数。
- 每臂512 adaptation+128 protection、context128、batch16；保护域均匀32条贪心≤12token/EOS；适应域均匀16条独立batch1/batch16/主批次next-token审计。物理FP32安装、不可写参数验证、finally恢复parent。
- 原retention：protection NLL increase≤0.01、mean KL≤0.01、top1 changes≤1；D benefit另需adaptation NLL改善≥0.001。成本门另需九D+九B收敛、全部界通过、D/B非parent、B retention、D benefit与NLL_D≤NLL_B+0.01。
- 原科学预算376832+549120=925952，只属于原profile；新增两臂额外≤274560，累计≤1200512。每次loader32-token探针分列，原fit/eval共64。
- 原evaluate不能直接接受Newton训练seal。它只支持parent/D/B/C，要求installed_delta/installation/calibration/eligible/chosen等；训练seal尚无这些。独立新profile补齐，不能将N重命名B或修改原seal。

## 复用边界

原runtime的ParentIdentity/readout/measures/load_model/Observer，fit的diagnostics（每次一次CE）及eligible，evaluate的uniform_indices/trajectory，objectives的statistics/CrossEntropy/parent oracle可复用。选择排序保持(cal NLL, installed_delta_frobenius, -rho, -beta)。原规则用理想训练收敛与实际FP32校准；installed gradient只报告，不新增≤1e−7门。

| 已逐字审阅源码 | SHA-256 |
| --- | --- |
| natural_evaluate.py | cad4c5f955efc21e4ac8b1f1736ce6a0f25eb94ee86a8e59a366c17561555a20 |
| natural_fit.py | 4383e085391587ce082fd6836aff9de31e9b168303286d9bcf6734e638c90b32 |
| natural_runtime.py | 91f2445dd3ae651906fc6712c3d79895e913bbd8fd47919a4a7a7a6550d9a450 |
| natural_objectives.py | 9932bca4522aa4a36ed5cf0c7846576a413cba46b38eed09ad6869c3eee44c96 |
| natural_protocol.py | 78fea8859fef4acc32dca9cd28a7058ab6a270d7eb8f68aa2b37d7c8ef8b51ad |

原协议Git blob83c79896d3411dfa47125d8ae3e2651ee86d9c48。SOURCE_FREEZE为ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91。环境清理后，根代理从已发布原件恢复七源到 /workspace/scratch/66c09050769a/pft-v5-sources。源码审阅及py_compile不等于模型测试。

## 原入口最短完整命令（未执行）

先决条件：原独立audit c581e783...通过；新增协议与三源先freeze并发布回读；真实NEWTON_SELECTION_FROZEN已经封存；外围门记录其SHA和顺序。输出目录须尚不存在。命令保留原CLI，外围新选择启动门不在原脚本内。

~~~sh
PFT_TASK_ROOT=/home/qian-qi/HeptaRuntimeTasks
env OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 \
  PYTHONPATH="$PFT_TASK_ROOT/pft66c-natural14m-canonical-env-v1/deps" \
  /home/qian-qi/.venvs/rocm10/bin/python -B \
  "$PFT_TASK_ROOT/pft66c-natural14m-worker-qualification-v5/natural_evaluate.py" \
  --model "$PFT_TASK_ROOT/pft-native-transfer-20261214-065e51657624/offline_v2/model.safetensors" \
  --config "$PFT_TASK_ROOT/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json" \
  --inputs "$PFT_TASK_ROOT/pft66c-natural14m-preparation-v1/inputs" \
  --input-manifest-sha256 793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74 \
  --source-manifest "$PFT_TASK_ROOT/pft66c-natural14m-worker-qualification-v5/SOURCE_FREEZE.json" \
  --selection "$PFT_TASK_ROOT/pft66c-natural14m-scientific-fit-v1/fit/SELECTION_FROZEN.json" \
  --selection-sha256 b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8 \
  --out "$PFT_TASK_ROOT/pft66c-natural14m-scientific-evaluation-v1/evaluation"
~~~
