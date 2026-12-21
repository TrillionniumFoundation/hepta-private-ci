# 原学习头的固定 HIA 资格源码 v1

本目录承接已冻结方案 `/tmp/hepta-learned-gate-hia-plan-8250-v1/`（plan SHA `36559cd7456685d86d440024ed65b3f2a2191f6098754878be5697be616c4c56`；plan freeze `9089149c640afa9f1d241bb00f6671cfc3b2442abc97ff6470256213149fcef2`）。这里只增加原八个学习头的数值接口资格，不再拟合，不修改原七候选，不生成新输入，不改变主比较。

## 当前真实状态

原学习实验已完成，源 freeze `3ac75e5a5e873aa8111add481b5109f971f120fdaf1a88d20b48e4e4c66b7c5e`，scientific MANIFEST SHA `472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414`，独立 VERIFICATION SHA `f8550492382901a0ece229ea05be967e2d9772b573874b92f9c85f6370e4e014`。

本目录冻结前实际只执行了 `bind_heads.py` 的机械提取/打包：读取原 NPZ 中的两个 Q24 参数数组及其原 float 表示，核 nearest-even 关系，给原三动作行附加两行零辅助参数。得到 `bound_inputs/BOUND_HEADS.json`，15400 B，SHA `cccb522eab6d95c584201d405ae149592932dbb62b2704dc49d6710922795fd4`。未调用 score、fit、RNG、native、MEM 或 owner。本轮新增真实 score/原生资格均须在 root 完成源码审阅后单次运行。

## 阅读顺序

1. `bound_inputs/BOUND_HEADS.json`：八原 head、原 NPZ pin、原 float hex 与五行 source hex。原始浮点表示只作为追溯，不重新拟合或量化参数。
2. `common.py`：原数据/全索引 admission、固定位置选择、既有 native artifact admission。
3. `prepare_inputs.py`：以冻结位置提取实际观测，独立 bigint 预计算，对回原已存 action/gap，输出 48 小块。
4. `run_native.py`：唯一实际 ctypes f0 路径；每次调用前 durable before，之后原 after。
5. `verify_native_saved.py`：不导入 prepare/native driver，从原 NPZ 另写整数算法与 little-endian 构造，核完整 before/after/guard、实际原动作与计数。
6. `bind_heads.py`：已发生的机械来源绑定程序；无需重跑覆盖现有绑定。

## 固定资格，不是总体抽样评估

8 head × 6 family × episode `[0,8,16,24,32,40,48,56]` × event `[0,1,31,511]` = **1536** 原观测。每个 seed/family 32 次，48 个 trace 文件。原始 raw 仅读取 obs_q24、actions、head_q24_gap；模型执行不读取真事件、payload、期望记忆或历史。

五行布局：HOLD/WRITE/RESET/value=0/uncertainty=0。input_width=4、action_width=3、threshold=0；source=100 B、workspace=48 B、output=48 B，payload 196 B；每块前后各 16 B guard，三块实际 guard+payload 292 B，不是 RSS。argmax 只看前三行；原 margin-HOLD 阈值仍是前三行差≤Q/8。两个零辅助行不代表学到 value/uncertainty。

原 HIA 每个成功调用都先核验后重新计算，5行×4项×2遍=40 个 dot 乘法，另 10 次 bias×Q、40 次 dot 累加。全部1536成功对应 61,440/15,360/61,440。零辅助行不被当作免费。其余循环、读写、校验、FFI、日志、采样原数据IO等费用由实际 clocks/RSS另外报告，不能把这些逻辑计数当完整硬件 FLOPs。

本稀疏观测切片不触发 MEM，不证明连续 episode 的状态耦合。把门控输出送入真实 MEM pair 与原 owner 需要另行冻结完整连续轨迹和逐动作提交，不能由本结果补说已集成。

## 既有真实构建，禁止替代

原 ROG 根 `/home/qian-qi/hepta-cell-8250-native-head/build_v1`。native admission 固定：

| 原件 | 字节 | SHA256 |
|---|---:|---|
| BUILD_RESULT.json | 3876 | 9940ddb08394fc9f93ac0940c81468f67ea1bf9ea078af37ec2aaa611fa1d06e |
| libcell_head_affine_q24.so | 25384 | c8635ebdb6339ee380c46cce1d9aaabe6cb3391d7a8f17ea5f25135168f9c730 |
| prepared.hepta | 12169 | 26444a0848f81212b5c3f5923e77ad4ec3db3eb45755db6a59bedf381ad1e562 |
| cell_head_affine_q24.o | 12960 | 260329ba9a2a285f5ea3a765815ab0c6c568b44c0fbc96876a20bb8a466bf023 |

还逐字核原 generated HIA、source_snapshot 全八文件、ELF64 x86_64 型别、f0 export 和 prepared 除首行 module 外的原body。保留历史 CONTRACT 的 `d12e307d…`，不把后续文档的29位纠正回写成历史输入。source HIA SHA `e65d4d38…`、reference SHA `451e1df3…` 与前述静态方案一致。复用原库不是新 build。

## 三阶段 CLI（待 root 审阅；不自动重试）

将 SOURCE_SHA 换为本目录 FROZEN_QUALIFICATION.json 的实际 SHA。INPUT_SHA 与 NATIVE_SHA 分别为先前阶段真实 MANIFEST.json SHA；不使用目录名替代内容绑定。输出目录均 create-only，失败后保留原件，禁止用同目录覆盖或重复调用来获得 PASS。

```bash
python3 prepare_inputs.py --reviewed-freeze SOURCE_SHA --run /home/qian-qi/hepta-cell-8250-learned-gate-colab-v1/independent_archive_v1/extracted/run --out /tmp/hepta-learned-gate-hia-8250-inputs-v1

python3 run_native.py --reviewed-freeze SOURCE_SHA --inputs /tmp/hepta-learned-gate-hia-8250-inputs-v1 --input-manifest-sha256 INPUT_SHA --build /home/qian-qi/hepta-cell-8250-native-head/build_v1 --out /tmp/hepta-learned-gate-hia-8250-native-v1

python3 verify_native_saved.py --reviewed-freeze SOURCE_SHA --run /home/qian-qi/hepta-cell-8250-learned-gate-colab-v1/independent_archive_v1/extracted/run --native /tmp/hepta-learned-gate-hia-8250-native-v1 --native-manifest-sha256 NATIVE_SHA --input-manifest-sha256 INPUT_SHA --build /home/qian-qi/hepta-cell-8250-native-head/build_v1 --out /tmp/hepta-learned-gate-hia-8250-verification-v1
```

执行者可以在 root 管理的真实 Colab CPU 上使用同字节输入和既有 library；路径可以改变，内容 pin/固定位置不能变。provider 身份、外层进程 wall/CPU/RSS 与原回执由实际执行器封存，本源码不自行声称云端完成。无需 pip 或编译。仅依赖 Python 标准库和 NumPy，NumPy 只负责读取原 NPZ，不承担 native 或独立 dot。

native driver 的 before 行先 flush+fsync，之后才调用原 f0；after 保存全 guard+payload。崩溃时若只有 before，调用结果保持 unknown：上界=started，下界=已返回，不重派发。当前设计只接受完整1536正常成功来闭合本资格。错误/输出越界/guard不一致均保留原 trace 并失败；不会换另一个位置、改变精度或反复调用。

PASS 仅是这1536个固定原输入的数值功能事实；原主实验的统计单位仍是八个 seed 配对。原始学习收益、生成器先验上界、条件 IID、保持分布迁移与 RSI 分别由各自实验/证明支持。
