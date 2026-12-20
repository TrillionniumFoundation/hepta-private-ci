# v3：三臂有限前视引导的真实 Qwen 生成回执

## 已完成的实验边界

唯一预冻结请求 `ndu-guided288-cbdf-20261219-v3` 在 Colab Tesla T4 完成。固定顺序 initial / conditional_nll / ndu 各调用同一 96 个公开输入一次，共 288 次。provider 与 operator 均成功终态；cloud_execution_stopped=true，submit_attempts=1。收回后 router=COLLECTED，owned kernel/runtime phase=released，release_submit_attempts=1，无缺失预期原件。

actor 的 model_training=false、target_content_received=false。Qwen3-0.6B checkpoint 固定；三个既有 order-2 有限生成器给合法 token logits 加入 T log h，再经过固定 temperature/top-k/top-p。它是混合近似引导，不是 Qwen 自身的精确 Doob 变换，也不是 Qwen 参数的 NDU 训练或全模态训练。

## 事前外部固定与原件

actor 源码、方案在 dispatch 前已发布于 commit `449c5791a3d40e72d1f8233de2fe24b052ce990d`。三个 guide 原始 NPZ 来自 commit `53a308e7b77ea84581386e368d7fc5e5c1cbf24d`，下载后逐字节核对。主代理另在语义评分前保留 OUTPUTS 与两份 manifest 于 commit `b6792d5e9a3eb80d05230905e84bbeba87567fb0`。

| 对象 | SHA256 |
| --- | --- |
| actor source | 4d5e68da1ae3a2d70647915e61f2a1ce2f9a84ad622e78280daa47e4158b26f4 |
| PLAN | 3ff772f0a43ab59a6f94373ec879615751ee2fbeb96be15ffb6888d695473547 |
| 原归档，274641 bytes | e8acd594d0911043773791499cd66af426705004cad84dea65e172999b12f742 |
| OUTPUTS，1572139 bytes | e745b98fd79a81609c006245880819fec2d8a214395a24869c04e80baefbb575 |
| RUN_MANIFEST，2036196 bytes | eb7af36f1e1e98a7f670223d4111a8a06a2f51965f071cd6b682e9ae895e88c6 |

11 个归档成员逐个与 provider 清单的 bytes/SHA 一致。传输以固定版本 token 读取 5 个至多 64 KiB 的分块；stdout/stderr 原字节也验证 SHA。核验证据在 runtime/ARCHIVE_TRANSPORT_VERIFICATION.json、runtime/COLLECT_TERMINAL.json 与 runtime/originals/。SSH 观察间歇中断留有诊断，未因此重启或补跑。

## 真实运行与独立核验

实际 tokenizer admission 覆盖 85170 个准入 ASCII token、333 个全 token 拼接组、8836 个单字节有序对和两个 EOS。实际 Torch tensor mask、温度缩放、跨不同字节长度候选与 terminal EOS gate 通过。

库版本为 Transformers 4.51.3、Tokenizers 0.21.4、NumPy 2.4.6、Torch 2.14.1+cu130、CUDA 13.0。设备为 Tesla T4（15637086208 bytes）；Qwen 参数数 596049920，float16；观察到 peak_cuda_allocated_bytes=1222013952。

本地 verify_originals.py 不读取 targets，从 pinned tokenizer JSON 独立重建实际 token→bytes，核对原始 mask、token 序列、EOS、长度上界，以及输入、方案、模块、checkpoint、guide 与实际 GenerationConfig 身份。288/288 原始 completion 合法，无清洗或补字修复。

前视复核采用与 actor log-space 递推不同的 probability-space scaled-forward/backward，并恢复各位置绝对 suffix scale。实际路径共 5608 个 current/selected-next log h 检查，最大绝对误差 4.263256414560601e-14。它覆盖实际选择路径；事前小例独立枚举覆盖跨 token 长度、terminal 等边界。本结果不构成任意 tokenizer 或任意模型的普遍正确性证明。

## 成本

| 项目 | 观察值 |
| --- | ---: |
| 调用 | 288 |
| 输入 token | 20079 |
| 输出 token，含 EOS | 2804 |
| 输入加输出 token | 22883 |
| generation wall 合计 | 129.241390204 s |
| preparation wall 合计 | 151.134595057 s |
| lookahead preparation，preparation 子集 | 2.536603166 s |
| guide processor，generation 子集 | 9.587872027 s |
| guide 下载及加载 | 0.947631272 s |
| RUN 内 final archive 前 actor wall | 497.756353811 s |
| stdout 最终完整 actor wall | 497.973242411 s |
| final archive refresh，完整 actor wall 子集 | 0.189014629 s |

子集不能再次加到总时间。CUDA event span 合计 129208.542068 ms 跨越含 CPU processor 的 generation，不是独立测得的 GPU 活跃核时或账单。token 是研究成本代理，没有取得实际金额、电量或每步硬件利用率。

| guide | 调用 | 输出 token | generation wall (s) |
| --- | ---: | ---: | ---: |
| initial | 96 | 960 | 47.680674210 |
| conditional_nll | 96 | 930 | 41.280020297 |
| ndu | 96 | 914 | 40.280695697 |

provider run 于 2026-12-19 23:52:30 ET 开始；2026-12-20 00:02 左右观察到成功终态；00:06:10 ET 确认收回及释放。allocation、绑定、收回、释放 wall 的范围不同，actor wall 不代表完整资源占用。runtime/EXECUTION_COSTS.json 从真实 stdout 补充最终归档之后的时间；保留了 RUN 较早捕获时间的区别。

## 研究边界与后续

96 个输入属于先前已评分的 reused cohort，所有本轮比较均为 development。actor 与三臂事前冻结；独立评分器细则在 dispatch 后、首次读新输出前冻结，必须称 pre-read，不能说全部评分实现都 pre-generation。此执行报告不计算语义分数、不宣称优势；独立评分另存 semantic_scores。

下一项计划是在冻结 Qwen backbone 上训练 rank-4 output-head adapter，以固定的训练/评估两阶段协议保留 checkpoint。本回执没有执行该训练，不能把本轮通过填入真实神经参数 NDU 训练的缺口。HIA 原始 read 仍为 UNKNOWN 的证据缺口也未改变。

