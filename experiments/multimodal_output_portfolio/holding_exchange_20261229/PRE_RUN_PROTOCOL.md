# 预声明：residual-aware holding V2 精确资格

V1 完整保留且不执行。V2 是隔离新候选：新增整数费用目标，原 completion/native 源、模型、控制损失门及旧结果都不改。先由 root 全文独审理论、四件新 Python 源、原 contract 副本、metadata、freeze 与 runner，获准后只执行这次 stdlib 资格。不得运行模型、Torch、native、训练或网络请求。

固定 120 条记录。96 条线性独立对照为 Δ∈{1/2,1}、ρ∈{1/2,1}、c_ticks∈{1,100,10001}、m∈{1,256}、V∈{−2,−1}、d∈{0,1/8} 的全笛卡尔积；λ=0、h_after=1/8、h_before=h_after+[ceil(Δρc_ticks)+m]/10¹⁰，prefix 交替为 0 或 3。Oracle 逐次求线性方程，要求两路径真实差恰等于主界，均为正。

7 条阶段记录固定上述七种动作，验证真实 binary64 参数下的 ceil 最小性、常数权重和 phase 次数；1 条目标记录核 m=256 的精确门、初始 holding 5856052 ticks、最大费119113652 ticks及不变 reward bound。原 metadata 必须来自 SHA e54b7f4e… 的固定 contract，原件副本按全 SHA 验证。

3 条图记录通过原 `frozen_contract.py` 的纯元信息函数穷举三预算可达图，必须保持 (states,edges)=(248,521)/(971,2000)/(2187,5584)。全部 WAIT→A 均检查 A→WAIT 合法、共同终点、四轴/owner 守恒、holding 递减与初值界大于实际 ε。所有交换逐行留存且绑定 SHA，不只存挑选案例。此为旧商图元信息评价，不是模型或旧 native 重跑。

13 条边界固定为七项合法性声明逐项未建立时拒绝、正值域拒绝、ρ≤λ 拒绝、零余量下精确平局、旧小 holding 允许 ε 近最优延后的 λ=0 反例、m=1 不满足本 profile 时拒绝、负动作 ticks 拒绝。真实 nonlinear completion 未重新执行，反例不得写成其新结果。

资源：child 1 CPU affinity、128 MiB RLIMIT_AS、10 秒；监督层 1 CPU、256 MiB、20 秒。限制须在科学入口前生效并读回。CLI `/usr/bin/python3 -B qualify_holding.py --output <fresh-directory>`；输出存在即拒绝。全部源/metadata 前后 SHA 一致，恰一次科学启动。

`QUALIFICATION.json` 保留全部记录与 traceback；全部120满足才 passed。`GAIN_TABLE.json` 和三件 `EXCHANGES_<budget>.jsonl` 留全部元信息，失败也保留已写部分。分子分母一律写十进制字符串。包装记录退出码、deadline、实际资源、所有结果字节/hash，不重试或调门。科学成功不意味着新模型策略或完整净效用胜出；后续实际控制与所有基线的新目标值须独立预声明。
