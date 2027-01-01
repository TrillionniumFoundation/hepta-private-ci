# Negative-Brier Q32：未执行的独立组件包

本包绑定四份原始源，证明在固定负 Brier 量化包络内投影恒不触发，并给出相对已量化线性折扣和的严格误差界。它还用 N=1 的三条精确路径说明“期望标量 utility 相同”不等于“完整 law 的全局均值—方差 NDU 相同”。

当前状态：仅原字读取、源保存与 2 个新 Python 文件 AST 检查；checker 尚未导入或执行，actual_once 不存在，所有执行模板 false。Root 独立审查后才可单次派发。

阅读顺序：SOURCE_ORIGINS.json → PROOF_ZH.md → CASE_SPEC.json → PROTOCOL_ZH.md → SOURCE_FREEZE.json → ROOT_REQUEST.template.json。

预定 512 个整数包络、512 个本机最大 loss 入口端点、24 个确定性路径、6 个 signed tie、3 个反例路径。2359 Q32 steps、2365 独立 round(Fraction(...)) 比较；512 次主机 float round 另计。全部 I/D/W、精确线性值/误差/界使用 hex 整数或分子分母对保存，共 3444 行。

source/check_once.py 是唯一单进程入口。10 秒墙时、5/6 秒 CPU、256 MiB、每个输出文件不超过 4 MiB；没有额外失败宽限或自动重试。原 Rust/HIA/SDK/模型/forward/梯度/RNG 算法/网络调用均不允许。COST_SCOPE.json 只报告已测区间，完整端到端总成本未知。

原入口到整数包络的联系仍以正常 binary64、JSON roundtrip、Rust ties-even 为条件；本机 Python 端点检查不认证实际部署 Rust binary。Python laya_proposal 与所给 reference proposal dispatcher 的接口差异已保留，不把四份来源冒称完整当前部署闭包。receipt digest 和当前组件结果都不授予候选选择、正向接受、交易或生产权限。
