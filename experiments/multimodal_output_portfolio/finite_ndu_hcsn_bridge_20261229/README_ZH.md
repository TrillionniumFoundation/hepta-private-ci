# HCSN 与非 entropic NDU 的有限事件桥接

本阶段把固定四过程 HCSN、两日期预算结转和随机截止接到未知 U/Z 求解器。主 driver 对 U/Z 全局凹，完整七维创新覆盖八个 (截止,目标) 事件；早期/晚期预算动作完整枚举。定义、单调门、有限最优反馈证明与保守连续份额 O(1/K) 界见 [THEORY_ZH.md](THEORY_ZH.md)。

## 运行

NumPy/SciPy 数值资格：

```bash
python3 -m experiments.multimodal_output_portfolio.finite_ndu_hcsn_bridge_20261229.qualify --output-dir FRESH_DIRECTORY
```

实际 Torch 流另用 torch_bridge 模块，参数为 --upstream-dir PINNED_MODEL_CONFIG_DIR --output-dir FRESH_DIRECTORY。它校验 commit 1466940 的 model/config SHA，调用实际 affine_coefficients 与 renewal_scan，生成全部整数输出表并重新解 NDU；不训练网络参数。结果必须来自独立 TORCH_QUALIFICATION.json，不能以 NumPy 资格代替。

6 件科学源在 [SOURCE_FREEZE.json](SOURCE_FREEZE.json) 中冻结；初次 NumPy 资格实际完成约 5.93 秒。当前该报告明确标记未在其执行中调用 Torch。

## 已观察到的数值结果

| 资格 | 结果 |
|---|---:|
| 256 个独立 Brent 根 | 最大差 7.99e-14 |
| 3072 个逐坐标导数 | 最大差 2.23e-11 |
| 384 组单步及固定策略凹性 | 全部通过 |
| K2/3/4 的独立完整动作树 | 最大动作价值差 4.56e-14 |
| 完整七维投影 | 最大重构残差 8.88e-16 |
| 对角缩放基故意错除 Δ | 重构误差 5.917 |

固定主配置 K12 的 early 计数为 [0,0,1,1]，价值 −0.380369260；等待价值 −0.381120169；125970 对动作枚举的最优无 J 反馈价值 −0.671699994。K24 的 early 为 [1,1,1,1]、价值 −0.373143740。策略没有被预先限制为对称。

K2/3/4/6/8 中等待达到整数最优；这些零增益保留。主配置 deadline-only 消融得到同一最优策略，在共同完整风险目标下增益为 0；β=0 消融选择等待，主策略在共同目标下增益约 0.000750909。不同 driver 的原始价值不是同一评价尺度的性能比较。

## 资格解释

初次对角缩放仍保持正交，只有归一化改变；它不构成非对角协方差资格。新增 basis_change_check.py 用 A=diag(scale)+.15×超对角矩阵独立验证真正非正交变换。事件行矩阵 Ξ′=ΞA 时，Σ′=ΔAᵀA、Z′=ZA⁻ᵀ；保持原 Euclidean 风险目标需要使用 ||Z′Aᵀ||，即度量 AᵀA。代码主 profile 固定标准化基，不宣称直接 Euclidean ||Z′|| 保留原目标。

无 J 反馈基线使用同一评价 filtration，限制动作忽略 J；它不是把效用本身改成更粗信息 filtration。单步及固定策略递归效用凹，不推出动作 max 后的最优价值全局凹。

完整保留粗网格、消融、探索性成本/截止扫描和初次结果。实际 Torch 执行、源码核验、回执及原始结果须另归档。当前结论针对固定有限事件服务模型；没有自然 encoder/decoder、神经 allocator 训练或全模态大模型全局最优性声明。
