# 预算入参的复数拒绝修补

## 改动与原因

在 25 维实验冻结源的独立静审中发现，`certify(..., budget)` 没有把 budget 放入已有的复数输入拒绝列表。NumPy 复数标量转成 float 会产生 ComplexWarning 并丢弃虚部；在本环境中 `np.complex128(4+1j)` 因而被旧入口作为预算 4 接受。

本提交在 `guard.py`（24 维）与 `belief_guard.py`（25 维）各改一行：在任何数值转换前，把 budget 加入 `np.iscomplexobj` 检查。复数类型即使虚部为零也拒绝，统一抛 ValueError。不修改成本、边际、字段、约束或误差界算法。

## 独立合同检查

`verify_budget_contract.py` 只构造三条人工读出行检查接口，不导入求解器、不执行神经核心或真实任务。执行身份 `3bc478df-9490-43fd-b51c-24c825ab8660`，UTC `2026-12-31T07:38:37.713462+00:00`；HeptaRuntime ROG CPU，Python 3.14.4 / NumPy 2.3.5，用时 0.012650606 秒。

- 两个旧入口都复现了 NumPy 复数预算被错误接受，均记录三次 ComplexWarning。
- 两个新入口各拒绝 8 类复数输入和 7 类既有非法实数/布尔输入：合计 30 个拒绝用例，全为 ValueError，转换警告为 0。
- 两个入口各检查 Python int/float 与 NumPy float32/float64 四种合法预算：合计 8 组，完整返回字典与原版本逐项相同。
- 本次 0 LP、0 神经核心调用、0 新种子、0 真实任务评估。没有重跑或覆盖历史资格。

| 文件 | 原 SHA256 | 修补后 SHA256 |
|---|---|---|
| guard.py | 659271be82a7ffb67e86a9c332b2a18900e68e75233b1192e484e3db4cc82563 | 5e835467570ed66e52395d3f8d1c0e049a6c3e9f151fa555ca15a8fada505409 |
| belief_guard.py | c014f90eb00505c7a6b61c5fcdfe8c8d7461e33bdce4be702e21f40ded86e9aa | af68e7e465938d5ff218b62b022aa4127ebfbcfbde78a36c406df703d8ee6351 |

完整的准确 SHA 以 [BUDGET_CONTRACT_RESULTS.json](results/BUDGET_CONTRACT_RESULTS.json) 为机器可核来源。检查脚本 SHA256 为 `816bf3376fda38b0708604d0fe49da20e2b1be38121c0fd0b7c2bef868fec52e`。

## 历史身份保持

25 维科学实验使用冻结提交 `285f79710d6ed52b0ee62b9026c35ff61e470a9a`，明确传入 Python 实数 4.0；结果已先发布于 `d356a5e2f821c57d9fafcd925b7c9d5dc9f99244`。该执行不受此复数入口缺口影响，原始包内仍保留原 guard 字节。此次补丁不是新的科学执行，不把新 hash 回写旧资格，也不把两个预算拒绝改为成功。

复核合同变更时，将冻结提交中的两个原 guard 放在同一 original 目录，运行：

    python -B tools/hcsn/task_margin_edit_20261230_r3/verify_budget_contract.py \
      --original-directory /path/to/frozen/tools/hcsn/task_margin_edit_20261230_r3 \
      --output-file /new/BUDGET_CONTRACT_RESULTS.json

该检查要求输出路径尚不存在，保留每次独立执行身份。此修补只声明复数预算及所列合法/非法类别的合同，不把它扩大为对所有自定义 Python 数值对象的审计。
