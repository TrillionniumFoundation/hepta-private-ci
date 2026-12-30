# 有限共享 actor 学习：待审、未执行

本包在原 `7787a9` witness 路径之外注册新的固定 W 策略学习。它真正修改一个全图共用的 5×9 整数 head，执行 16 个有限轮次，每轮至多两个同起点候选；每个候选都用自己的完整递归 NDU 和原独立 gate 评价。唯一接受条件为 candidate own lower 严格高于 current own upper。其余候选完整保存为 HOLD；计算或来源失败中止并保留 FAILED 前缀。

没有执行本包或其中的数学函数、gate、reader、actor、H 作业或 Git 操作。DS producer 当前启动事实不构成成功；它与原 DS 独立 reader 及 7787 extractor 全部成功后才具备本包输入。root review 模板全部 false，实际字段全部 null。

## 入口

| 文件 | 工作 |
|---|---|
| `source/RUN_TRAIN.py` | 完整来源准入、16 轮真实共享 head 编辑、每候选新 own witness、原 gate、完整训练记录 |
| `source/READ_TRAIN_SAVED.py` | 完整原目录与实际 normal、独立参数/预测/选择核验、对保存 witness 调用原 gate；不生成 risk 根 |
| `source/at_inference.py` | 纯 `infer_head(x,mask,weights)`，九个当前可见有理数、合法 mask、共享整数矩阵 |
| `dependencies/witness_path` | 原 7787 全 70 payload 和 manifest 原字，含原 bfd325 decoder 来源和独立数学 gate |

训练数据表只在离线训练阶段用于选取启发式标签和评价。原 `dynamic` 是 interval-max-lower 标签，绝不称真实 argmax。推理函数不读取 target、hard reward、teacher、概率或未来 children。所有 row/history 共用同一 head；九维投影不等于 Markov 充分性，不承诺未观察状态泛化。

## 严格范围

固定 μ=(1/2,1/2)，原 W、模型、hard-codec、law、费用、cash、reset、全部合法图不变。新风险算术最多 33 次完整评价，明示最多 5346 次 scalar point/isqrt；训练和独立保存检查各最多 33 次原无 isqrt gate。无新 DS forward/native/codec 调用。

ordinary J 只保留原完整 RESULT 字节及原端点字段的身份连接；不重新计算，不改原双门，不称 joint-W 训练或 ordinary J 改善。新参数改善只针对该已保存有限图上的固定 W、固定 μ 策略值。

## 实际顺序

1. root 完整审阅本包，先等待原 DS producer、完整独立 saved reader 和原 7787 extraction 均实际成功。
2. 将完整源包 create-only 安装到已注册的新任务 `source_package`；不覆盖任何旧目录。可用 `_delivery/INSTALL_SOURCE.py` 和独立安装 normal。
3. 按 `INPUT_AND_EXECUTION_ZH.md` 填全新输入及 root review；输入 identity 在排除 root_review 字段后用规范 JSON 计算，不含未来成功标志。
4. root 派发一次正式训练 normal。只有完整成功 receipt 才继续；失败不自动重试，不改旧 key。
5. 完整取得训练 normal/start/status/logs，填 saved 输入和独立 root review，root 派发一次独立 saved normal。
6. 真实结果、所有候选及 gate 输出、source 前后与失败原件均保存；本包目前不含任何实际结论。

数学证明见 `THEORY_ZH.md`，资源和失败协议见 `RESOURCE_AND_FAILURE_ZH.md`。`SELF_REVIEW_ZH.md` 是作者静态复核，不是独立同行或执行准入。
