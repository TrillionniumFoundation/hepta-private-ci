# 既有学习头的 HIA 原生资格：1536 个固定原观测

## 结论与证据范围

唯一正式 Colab 任务 34f333f9-368f-43b1-a6e2-c218bb251216 已成功结束，submit_attempts=1、exit_code=0。三个独立子进程依次完成原输入准备、实际 HIA 调用、保存结果的独立验证。8 个原学习头与 1536 个原观测全部使用冻结选择；没有重新训练、随机生成、参数裁剪或重新构建库。

已观察到恰好 1536 次 native 调用：1536 个持久化 before 和 1536 个 after 一一对应，成功返回 1536 次，未决调用 0。本次为有效 ABI 输入的数值资格，不能解释为 1536 个真实事件全部分类正确。它也不提供新的专设拒绝案例、拒绝输出零写验证、MEM 连续状态集成、总体泛化或 RSI 证据。

证据入口是 run/CAPSULE_RESULT.json、run/native_v1/NATIVE_RESULT.json、run/verification_v1/VERIFICATION.json 与 formal_outer_receipts_v1/RUN_RECEIPT.json。原生调用是 Colab 上实际 ctypes 调用既有 Linux x86_64 库；取回后的 ROG 检查只验证保存记录，没有加载调用该库。

## 固定输入与数值结果

原研究 scientific manifest：
472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414。

本资格 source freeze：
4fdbbb2b34e1902e84822637f49d905e086f6f416755187bccc5d39fcf8829ef。

观察集合是 8 seed × 6 family × episode[0,8,16,24,32,40,48,56] × event[0,1,31,511]。三类 H/W/R 的原 Q24 参数保持不变，补两个严格零辅助行以满足已有五行 ABI。辅助行不是学习得到的价值或不确定性预测。稳定 argmax 只使用前三行；低 margin 转 HOLD 的旧策略由原 gap≤Q/8 规则检查。

保存结果验证器从原 NPZ 重新构造参数、观测、全部字节框架，并用独立 Python 整数运算核 full-accumulation 后单次 toward-zero 截断；不调用 producer/reference 的分数循环。实际核对：

| 检查 | 数量 |
|---|---:|
| 原学习头 | 8 |
| 原观测 / 五行输出帧 | 1536 |
| 分数行（含两个零辅助行） | 7680 |
| abstain 标志 | 1536 |
| 稳定 argmax 动作 | 1536 |
| 低 margin 转 HOLD 动作 | 1536 |
| before/after 三缓冲区完整字节比较 | 9216 |
| guard 前后段 | 18432 |

全部通过。保存结果验证器的 native_calls、fits、rng_draws 均为 0。

数值算术成本按真实双 pass、五行计算：61440 次 dot-term 乘法、15360 次 bias 缩放、61440 次 dot 累加。它们是源级运算计数，不等于全部 CPU 指令、硬件 FLOPs 或应用成本。

原 library SHA：
c8635ebdb6339ee380c46cce1d9aaabe6cb3391d7a8f17ea5f25135168f9c730。

原 BUILD_RESULT SHA：
9940ddb08394fc9f93ac0940c81468f67ea1bf9ea078af37ec2aaa611fa1d06e。

本次完整绑定历史 source_snapshot、prepared、object 与 build receipt；没有用较晚的文档修订替换历史输入。

## 实际成本

下表来自 Colab 父进程对各子进程的 wait4；每行实际 attempts=1、returncode=0。

| 子进程 | wall 秒 | CPU 秒 | peak RSS 字节 |
|---|---:|---:|---:|
| 原输入准备 | 1.002277 | 0.978960 | 36356096 |
| HIA 原生执行与持久化 trace | 16.731967 | 1.105536 | 38199296 |
| 独立保存字节验证 | 1.806173 | 1.635064 | 38817792 |

三个科学阶段共享 wall=19.542372 秒、CPU 合计=3.719560 秒。source/input 准备另为 0.443770 秒；归档 wall=2.926944 秒；capsule 到最终回执 wall=23.312556 秒。外层云端进程起止差约 23.641730 秒，属于更外层口径。

原生 FFI 测量累计 0.054963651 秒；这不是整应用 wall，原执行阶段还包含逐次 trace flush/fsync。不能用本次有限资格直接宣称延迟或吞吐性能优越。各进程 peak RSS 不能相加作为同步整系统峰值；driver 114302976 B 是进程生命周期高水位，也不等于 capsule 独占内存。

## 完整归档与二次验证

原始 artifact learned-gate-hia-evidence.tar.gz：

- 大小 37463539 B。
- SHA256 2c4670cae11f80cbf66519e5199906edd687934d48a816f8738f6942121a3761。
- 577 个严格 regular-file 成员，总解压字节 44036715 B。
- 最大单成员 197523 B，所有原成员均小于 repo 500 KiB blob gate。
- 其中完整旧 upstream 439 文件逐个 SHA/size 核验；21 个 payload 源/build 文件与全部 8 个本资格源码逐个核验，前后未改动。
- 拒绝绝对路径、路径穿越、重复名、链接和非普通成员；安全展开至新目录，不覆盖原件。

ROG 上的独立全归档检查为 PASS_INDEPENDENT_COMPLETE_ARCHIVE_AND_PIN_VERIFICATION。之后再以独立进程执行完全未改的 verify_native_saved.py，仍 PASS_SAVED_NATIVE_QUALIFICATION，0 native / 0 fit / 0 RNG。该二次验证 wall=0.388432 秒、CPU=0.294510 秒、peak RSS=41046016 B，明确属于 ROG 参考验证而非第二次 Colab 或原生运行。

原 Colab verification SHA：
172f5dfd1f82cd218729d283398f9a00f6895e65554e29d90a52a2f5b17af459。

取回后 ROG verification SHA：
d65aa3351005e67a98583b0cfee6deb71d995e1ad33ca7eba2a88ba270b05138。

输入 manifest SHA：
e47c5860dfce559106aa19b6d1b214d66588e7fb431cbcc95da92325f4e05264。

原生 manifest SHA：
3582abff7a2d31f8ecf3887c32d75895bce7dff95d5977363766db5601dd1506。

### 发布与重现

原 archive 留存 ROG。发布时使用 PUBLICATION_INDEX.json 的逐文件绝对来源与相对目标；不要把 37 MB archive 直接加入 Git blob。其 577 个原始成员均可单文件通过大小 gate，旧 upstream 内容已在原研究发布中存在，Git 内容寻址会复用相同 blob。是否在树中复用旧路径可由集成者决定，但不能删除原完整 archive 或改变来源 pins。

保存结果重现命令（先由原 source freeze 与 manifests 校验所需文件；输出路径必须不存在）：

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 run/source/verify_native_saved.py \
      --reviewed-freeze 4fdbbb2b34e1902e84822637f49d905e086f6f416755187bccc5d39fcf8829ef \
      --run run/upstream --native run/native_v1 \
      --native-manifest-sha256 3582abff7a2d31f8ecf3887c32d75895bce7dff95d5977363766db5601dd1506 \
      --input-manifest-sha256 e47c5860dfce559106aa19b6d1b214d66588e7fb431cbcc95da92325f4e05264 \
      --build run/build --out independent_saved_check

该命令只验证原件，不重新执行 HIA。

## 下一项明确缺口

稀疏数值资格尚未证明连续的 gate→MEM→CellOwner 数据流。因此已另冻静态方案：固定原 seed0、episode0、全部六 family、每条完整 512 步，包含 learned_q24 与原 margin→HOLD 两策略，保留 hold、mixed 和 noise-shift 的全部负面行为。两策略共享 3072 个 head 计算但使用独立 pair，合计 6144 个 owner 宏；真实 MEM READ/RESET/WRITE 成本、冷恢复及原 receipt 回放单独核算。它只是一个固定 seed 的功能资格，不是 12 个独立统计单位。

方案 SHA 97e42b6bebdc684bd613fe011a73c481b9f309b0c10190899fd7db2029ee2b87，freeze SHA 1038a7812b09144f3bbcb7da361540cbce8fe8a8005c1128beb84667a487202c。本报告出具时该方案尚未新增 DB、训练或 native 执行。原 pair 的 owner 事务不自动认证外部 head receipt；最小驱动连接与生产级复合因果 admission 必须分清，不能通过伪造 context 绕过原 exact-type/identity 约束。
