# 冻结 actor 的真实 HCSN 全量回放

全部 **296 条**策略（4 seeds×37 已观察 contexts×raw/refined）通过固定 HCSN 接线检查，8 个预声明方向的梯度检查也通过。控制份额实际进入 pinned HCSN flow 并重新形成未知 U/Z，没有训练 actor、body 或 readout。原始 actor 的四个质量门仍全部 false；回放通过不表示 raw actor 学会了最优分配。

| 检查 | raw 148 条 | refined 148 条 |
|---|---:|---:|
| 最大输出差 | 2.10942e−15 | 2.10942e−15 |
| 最大根值差 | 8.88178e−16 | 6.66134e−16 |
| 最大 Z 差 | 6.66134e−16 | 1.22125e−15 |
| 根方程观测残差 | 5.32907e−14 | 5.32907e−14 |
| 20 维 autograd 梯度差 | 1.11022e−16 | 3.72966e−17 |
| 4 方向差分差 | 1.77272e−10 | 1.57568e−10 |

实际流依次执行 early 和条件 late；费用/终值来自真实输出，再求 late utility、完整七维 Z 和根 utility。autograd 只覆盖预声明的 seed 291201、known context 的 raw/refined 两条策略，不能扩大成所有模型的梯度证明。全部是 F64 数值资格，未提供完整机器舍入界。

科学源 freeze `a6d40ac841b86c2446cc3005bb8d06e5b14cbb6d051aa18bfa8f12c96e8bc299`；upstream commit `1466940fc26191200410096cf40a2a9f9c02e963`，model `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`、config `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`，服务 dt_min=.05×service、dt_max=.8×service。25 个精确输入含 7 个原 actor 产物，身份均一致。

## 实际资源和原始证据

确认完成的是 **ROG 隔离 CPU** job `1a2c137823b-49c7-14427`，exit 0、无超时；不是 Colab 科学执行。原 Colab allocate 请求的 ownership 未确认，回执保留 RECONCILIATION_REQUIRED 与没有 bind/science 回执的事实，不将其写成已正常释放。

科学 .706272884 s，transport 1.489350288 s，外层 1.566974013 s；1 CPU、线程数 1、2 GiB RLIMIT_AS、120 s 子进程上限，峰值 RSS 249,816 KiB。Python 3.12.3、Torch 2.9.1+cpu、NumPy 2.3.5、SciPy 1.18.1；实际 overlay 身份与原始路由见 ROG_RUN_RECEIPT。

原 ZIP 101,429 B/SHA `7bc746c16ff114fda6b36c1cdea432c9a97c651b9c5b912c32c35dd859e4d6fa`。REPLAY_QUALIFICATION 为 3,002 B/SHA `f97ddb4d46a34ad2cf1cc526034e8fce17da540b1f962081448d80bb78a8155d`；ACTUAL_FLOW_POLICY_REPLAY 为 22,780 B/SHA `2f8ef3eece143df3d994a72c7baa1493f8998a325b2199113dbf29623f774e2b`。源码身份、CRC、30 个归档成员、25 个输入均核对。独立复核重新聚合全部保存数组的输出/值/Z/梯度/方向差，未重跑模型、求根或训练。

ROG 原根为 `continuation-20261229/execution/residual_hcsn_replay_actual_rog_v1`；本阶段结果目录保存未改写的数值文件、运行/路由回执、日志和独立复核。这个窄固定 flow 结果不证明自然 encoder/decoder、一般高维 NDU 或正式 Cell 策略已经闭合。
