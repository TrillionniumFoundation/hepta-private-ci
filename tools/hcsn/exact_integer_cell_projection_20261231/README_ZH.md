# 已资格的 HIA 投影与 alpha 查询组合

```python
runtime_id, implementation = binding.runtime_identity(projection_native, alpha_native, bank)
head = binding.BoundProjectedNDUHead(complete_head_npz, bank, runtime_id)
decision, receipts = head.query(projection_native, alpha_native, exact_state, horizon=2)
```

bank和state使用原R2类型与身份。查询不改变精确状态，不采用host floor商填充查询向量；实际HIA投影输出进入实际HIA alpha评分。host执行准入、返回商不等式检查和精确Fraction误差报告。完整数值与规划边界见 `CONTRACT_ZH.md`。

## Run01实际结果

40次新的owned native调用全部通过：20次投影、18次alpha、2次精确递推。投影包含2次定义拒绝；18次有效查询包含1次独立冷进程查询（投影和alpha各1调用）。11项机械测试与24项preinvoke身份/状态/预算拒绝通过。原状态、投影商、精确值区间和查询不回灌检查均为0失败。两次额外递推分别是新max_steps=1 bank的首次观察，以及既有dense64状态查询后的32→33继续；没有重跑旧113条递推轨迹。

直接编写观察成本F32 gene：1/64→1，精确重新编译11784个F32存储字，其中10241字变化。相同初始状态下，base h2为observe、值47/64；编辑后为terminal、值1/2；重新准入原始完整归档后，整个决策对象与原结果相同。没有修改概率bank、生产active指针或宣称科学质量门禁通过。

冻结协议：`8cb95f1fd5ba2787d8c30dc729eadd5f9ef12014824d113324987a9ba88706ce`。

组合运行时：`a7bef0f4bd7031599dddbdd6703cc0cea24733dbf61a966b9bbcd4806ac8e0e7`。

绑定源码：`108526fa676d9664ad1ce5952b9aa62c4a0837e59b3ad34c4ed9fa25f12df9d5`。

原R2源码仍为：`a08af49442902858ff0bb3c461445e41f9d90a66f94bb7199846a4e3f3a461f7`。

本次资格总壁钟80.916秒，仅报告资格流程耗时，未作性能基准。新科学样本、梯度步骤、优化器步骤、生产采纳均为0。

本接口仍是单次query。它返回child_rows，不保存episode的horizon递减或策略分支承诺，不执行外部动作、不记账环境费用。连续默认query不能解释成原h2 episode的最优任务回报；该缺口需要独立finite-episode模块。
