# Pocket4 实际父子 checkpoint：固定 552 行尾部重放

## 状态：FAILED，完整数值输出已保存

唯一正式事件完成 1,104 / 1,104 次 PRICE+ACT 尾部，但最终 CPU_ONLY_BOUNDARY 断言失败。保存数据的独立分析还发现完整 NOOP 内部一致性门有 264 / 552 行失败。本事件不能授予 CPU 运行资格、原 GPU 语义等价、模型晋升或交易权限；冻结源、门槛与 FAILED 结果都保留，未重跑 1,104 次计算。

结果提供一个有严格边界的新事实：在这批固定缓存输入上，实际父 checkpoint 对此前缺少父预测的 480 行同样正确 28 行；当前子 checkpoint 的损失略低，但 552 行 PRICE argmax 全部与父相同。

## checkpoint 与输入

- 父 candidate：76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6；adapter 9572 B，SHA 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73。
- 子 candidate：8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a；adapter 9988 B，SHA 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。
- 实际父 candidate.json 为 15726 B / SHA e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904，与子 lineage、父 adapter 与已保存快照绑定。
- 两批 capture 的 STARTED 均绑定相同子 candidate、六 factor 原字 SHA、同一 base_id 和 LEGACY_RAW_CAUSAL_QUOTES_V1。
- 原 72 行与 480 行分别 937 / 6241 个 manifest 成员全量 SHA 校验通过。输入清单 1213911 B，SHA 11558a6c29e0429c913842f45540055f6027aa50508cc4d4cce8f5acbbcf8a21。

552 行固定为原 32 PRICE 训练行、40 ACT 保护行、已曝光的历史 480 PRICE 行。没有新样本、重新划分或 fresh 验证。40 ACT 行由父正确性平衡选择（20/20）；480 也不是独立自然总体样本，不能将这些准确率当作线上收益。

共同输入为原字 scorer1_input [1,7,768] 和 pooled [1,768]。没有重新运行 321M encoder。两臂分别应用实际未合并 RowLoRA W1、GELU、W3，再执行原 common.py ACT 尾部。父 ACT 是实际冻结 base Linear；子 ACT 使用当前 MaskedActionLinear。共同 v2 gate 只用于研究对照，不能冒称父历史部署的 ACT 策略。父旧 model.py / Torch2.11 与本次固定类 / Torch2.13 不同，未声称重现旧整网 GPU 执行。

## 保存数值的独立分析

| 固定组 | 父正确数 | 子正确数 | 父平均 CE | 子平均 CE | 父子 PRICE 选项变化 |
|---|---:|---:|---:|---:|---:|
| PRICE train32 | 1 / 32 | 1 / 32 | 2.352705808323 | 2.350429229212 | 0 |
| ACT protection40 | 20 / 40 | 20 / 40 | 1.830157708352 | 1.830008495358 | 0 |
| exposed PRICE480 | 28 / 480 | 28 / 480 | 2.339869580483 | 2.337625878508 | 0 |

每组正确性 paired wins / losses 均为 0。共同冻结 v2 研究门下，父子全部 552 行均为 ESCALATE_RESEARCH_ONLY；按自身 PRICE 答案正确性与原 0 / 3 / 0.5 研究成本评估，两臂均为 0.5。没有自然总体概率校准、交易收益或 ACT 执行成功率结论。

原 72 行父 metadata 的 top1 与正确性均 72 / 72 一致，最大概率差 1.1324882507324219e-6。这是元数据诊断，不是历史 GPU 逐字等价。

独立后处理只读取冻结原字，核验全部 23 个输出文件和解压原字 SHA、两臂各 552 行完整 stream、原行轴与标签，并从保存 F32 PRICE logits 重新计算 argmax/正确性。没有 Torch import、尾部、encoder、DP 或优化器调用。

## 两个资格失败必须分别保留

**CPU 边界失败。** 正式进程首个边界检查通过；所有行算完之后，条件“torch.cuda.is_initialized 为 false 且未打开 /dev/kfd 或 /dev/dri 描述符”失败。函数在抛错前未记录两个子条件详情，所以无法从该记录区分是哪一个条件失败。首个检查在构造权重与数值 profile 前，不能据此断言 GPU 状态只在尾部阶段改变。stderr 原字有 rocSHMEM libnuma 提示；它是观察证据，不足以单独确定原因。后续需独立的 0-tail 初始化元数据探针；旧事件不改状态。

**完整 NOOP 失败。** 按预先冻结的 32×2^-23×max(1,|baseline|) 经验门，对六类张量逐字比较。仅 act2_input 内部隐藏值有失败：

| 组 | 失败行数 |
|---|---:|
| train32 | 14 |
| protection40 | 21 |
| exposed480 | 229 |
| 合计 | 264 / 552 |

最大 act2_input 绝对差 0.00140380859375。其余五类——scorer3_input、PRICE logits、PRICE probabilities、ACT input、ACT logits——全部通过各分量门；全部 PRICE argmax 与 v2 建议不变。这个有限点行为事实不能替代完整 NOOP 门，不修改容差把失败变成通过。

## 成本与原始证据

实际 Pocket4 既有 Python3.14.4 / Torch2.13.0+rocm7.14.0 / NumPy2.4.1 venv；单 CPU、nice15、2 GiB、600 秒 worker 预算。正式 job 1a29a2886e5-d253-57fc，exit1。CPU 9.260069 秒、wall 11.230028 秒、峰值 RSS 969284 KiB。尾部 started/completed 都是 1104；原 v2 调用 1656；encoder、优化器、新参数编辑均为 0。源已显式 CPU，严格运行时资格仍以失败记录为准。

保存输出后处理 job 1a29a2c322a-d253-5837，exit0；CPU0.505893秒、wall0.734497秒、RSS68596KiB。它只授予“保存数据分析完成”，不覆盖原模型事件 FAILED。

原始脚本 SHA c9fb10f9a342a180db7eec44ed33903fcda10dc9fbc47aec2cfa1b1c4727c395；最终协议 SHA77d25f501245727036b208cebafa5ab864ebdee3da2a1d98c219d892fce19bd4；原 RESULT SHA33f3031415b28ed4869bf078e60915edcc509b68c04b9dd7d3aaae68e42f67ca；OUTPUT_MANIFEST SHA51ef51db0023dbe5e846399a2c5a91b5a0823152123099f0280d73214ae7b4c5。

完整私有包保留 source/protocol/input manifest、actual parent manifest、所有 F32 输出、完整 ROW_RESULTS、head effective words、构造/数值 profile、原 stderr/stdout 与失败 provenance。没有提交完整 643 MB base，也没有读取 encoder 或写生产 checkpoint。

## 后续范围

旧 R7 已做过 W3 的完整 HΔw=0 保护空间、parent 中心仿射球、直接约束 ridge 与固定 PGD/CE 对照，及全空间理想 margin 上界；不重复原 14 个唯一候选。本事件父/子参数容量也不同，不能用它宣布直接编辑优于训练。

下一步只预注册 pairwise logit-difference 保护空间的 0-fit 可达性诊断：在明确 parent 预算中心与 child 保护约束下计算仿射球截面及目标方向上界，并报告数值秩/残差。它不创建候选、不看作算法新发明；需要独立协议后才执行。
