# Rust 有界隐式 NDU 算子：实际资格

本包增加固定有限计数 law 上的有界隐式 NDU 备份及受限工作量接口。基线是 `1475073bd1d1262860d016f28a4cbc3aeee1d30d`；实际科学源绑定 `SOURCE_FREEZE_V2.json` 的 SHA256 `bd6452dbe8b3b3494951b54d0e4c9f04dc09bbc7359ffdd39fbdf13d7c76696b`。数学参数域与数值范围见 THEORY_ZH.md。

## 实际门槛与结果

限定 crate 的测试通过 71 / 71 项、0 skipped；随后 `just fix` 退出 0，10 个冻结源码和依赖字节不变。没有在 fix 后重复测试。仅构建 moment_ndu_probe，独立 SciPy Brent 参考实际检验 256 个基础 law、832 行 Rust 输出及 192 个导数方向。

最大根误差 1.1957218526946478e-14，最大隐式方程残差 2.220446049250313e-16，最大导数误差 1.6325732432598272e-11；单调性违反量为 0，观察到的收缩违反量 1.8626593323300966e-16。全部符合 PROTOCOL_V1.md 在运行前固定的容差。

科学资格主体耗时 0.073566375 秒，含解释器启动的受限子进程耗时 0.465737170 秒。实际使用 1 CPU affinity、512 MiB 地址空间硬限、30 秒科学超时，峰值 RSS 79340 KiB。Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3；Rust/Cargo/just 的实际版本另记 EXECUTION_SUMMARY.json。

## 保留的修订和失败

V1 测试中的 Result.unwrap 在运行前改为等价的出错 panic 写法以遵守现有 lint；旧测试和 V1 freeze 完整保留。生产 core、lib、probe、qualifier 未因这次修订改变。

首次 V2 test 命令在约 0.032 秒、任何 Cargo 编译或测试开始前退出 2，因为稀疏 checkout 缺少基线 scripts/run-nextest.py。原错误回执保留。恢复操作从同一 HEAD 的 Git blob `1ed63abe84267b320cbfb0123a70aac5507f4595` 精确物化入口；没有更改过滤条件或降低门槛。随后才首次实际运行并通过 71 项测试。

## 原件与范围

results/QUALIFICATION.json 保留全部 256 个参考结果与 192 项导数记录，results/RUST_OUTPUT.tsv 保留 832 条原始输出。results/INPUTS.json 公开全部原输入；已资格 ELF 保留在 ROG，完整 SHA 和路径由回执绑定。输入生成器固定种子且公开，没有选择最优随机运行。

完整浮点舍入界仍为 `None`。观察到的根残差不能当作一般舍入误差证明。本包没有神经训练、自然媒体质量结论或普通 Agentd 策略切换。stationary MDP 求解器属于另一项独立冻结阶段，本包未包含其源码或结果。
