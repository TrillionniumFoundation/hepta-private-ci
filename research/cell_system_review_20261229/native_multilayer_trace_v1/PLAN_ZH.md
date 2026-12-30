# 新的小型多层数值合同轨迹：执行前计划

状态：准备源码与输入；尚未执行。此身份不复用旧两层 Colab 对照。

## 固定实验

- Request key: `cell-rsi-bready-multilayer-1596-v1`。
- 同一份未训练 HCSNStem 权重的原 float32 与 Q24/HIA 两路径。
- B=1、T=8、input_dim=4、width=4、layers=2；CE head `audit_logits` 3维、MSE head `audit_regression` 1维。
- 模型种子 2026122901，独立输入 Generator 种子 2026122902；输入为 `2*rand([1,8,4])-1`。
- dt_min=.05、dt_max=1、rms_eps=1e-6、initial_boundary=.5、initial_ready=.5；residual_scale=None，由实际配置计算并保存其 binary64。
- CPU、float32、sequential、eval/inference mode、单线程，保存实际 Python/Torch/平台与构建信息。
- 预计200个参数、22个 state_dict tensor；两层64个通道状态对，共128次真实已证明 HIA 标量调用。
- 使用冻结 managed API v2 与 integer-domain admission。实际系数非法或非有限时保留失败，不改种子、缩放或钳系数。

## 数值与来源

原模型/config、现有 driver/domain_v2/managed_session 与合格 ELF 均逐SHA绑定。新脚本只替换 flow 的状态递推；标准 HCSNBlock 的 normalize、Linear、sigmoid gate、mix、out、residual 和 heads 保持实际源码执行。实际函数调用的六ABI参数由转发记录器写下，仍调用同一原生函数。

所有 state_dict、输入与浮点中间 tensor 用dtype、shape、连续C序 little-endian原字节hex表示，附同字节.bin及SHA。配置和channel常数保存binary64原字节及Python hex。两路径完整保存embedding、每层cache、hidden、所有8token的heads及最终状态。整数初态、全部64个转换和128次FFI参数/返回分别保存。

NATIVE_CALLS.jsonl与TRANSITIONS.jsonl逐条flush；若进程在原生调用处退出，已落盘的前缀仍可收集。成功时TRACE.json为完整结构，RESULT.json仅报告capture完成与观测差异，不能将其称为全网区间认证。

## 一次执行与收集

先由根代理审阅并冻结plan/schema/trace.py/bundle.py及生成的输入manifest、submitted source身份。之后优先走既有HeptaRuntime Colab plan/execute/collect，CPU profile `public-ml-600s-work1g-art32m-v1`，短timeout；collect后释放。若Colab无ready资源，保留真实原因再采用ROG，以独立实际环境身份报告。

外层执行器保存stdout/stderr原字节、return code、完整输入源快照与环境，然后生成唯一结果归档。公开保存submitted source的精确gzip及其原SHA，原base64载荷不作拼写修改。不会追加旧qualification调用数，也不执行新的HIA proof、训练、owner adoption或生产发布。

## 独立检查分工

根代理从TRACE的精确字节重建Fraction，独立计算有方向保证的权重范数、局部RMS常数、各token的eta与算术缺陷，检验逐层传播界和head margin。capture脚本不填写这些缺陷为零，不以观测最大误差代替数学上界。原float32路径是观测对照；理想实数网络由独立检查器解释。

两条已冻结的全局定理审阅保持原字节，局部RMS改进另列。
