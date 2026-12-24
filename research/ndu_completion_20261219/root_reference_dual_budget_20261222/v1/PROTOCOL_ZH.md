# 固定六原件的有限参考核算（尚未运行）

只执行 dual_budget.py，三个 seed 按7103/8207/9301顺序；只读 INPUTS.json 六个固定文件，完整前后两次，共553730 B主输入。所有原文件只读，0新LP/AD/Hessian/模型/NPZ/exp/log，不导入原solver/slot模块。

入口 __main__ 直接将完整JSON写stdout；Root保存完整H stdout/stderr与终态。run()可被Root已有有限执行器直接调用。不得把源冻结动作当成科学执行，也不得在发表/授权之前调用run。

H60s/256MiB/CPU100%；算术50s，每次checked结果检截止，最后stdout成功要求55s。最多40000显式Fraction返回检查、16384位；输出1MiB上限，零重试。失败保留partial seed结果、真实failure、已读身份、费用；complete=false不升级通过。最后必须实际H0+完整持久确认+双EOF且result.complete=true方可采用。

输出每seed四行L1范数、U/V、最优dual残差范数、加权约束范数和抵消比；旧weak原始点、实际s、s/t三个域的root预测/boxloss/三margin收费/精确残差；四缩放残差与乘法分解残差。每个残差需精确0。实际s从保存binary64字值解析后的Fraction相减，不新形成字值；s/t不是新模型更新。归因只限冻结参考向量，不替代五真实门或全局NDU桥。
