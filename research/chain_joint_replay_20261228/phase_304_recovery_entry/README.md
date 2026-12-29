# 复核归档

依次合并各段，核对摘要后解压。离线步骤见下文。

~~~sh
sha256sum -c SHA256SUMS
cat part*.bin > replay.zip
echo 'c3dd340e1524d256554ec97612ed5a093d4628b3f87fa39e1af3095116dce507  replay.zip' | sha256sum -c -
~~~

# 118a656f 的确认与恢复路径和资格复核

**[已验证]** 用独立分支的原生源树 fb38b1d4 执行合同检查。23 份登记源逐项核对。与 b5b4385d 逐字段比对，登记、受检输入摘要及四次输出保持一致。普通 Python 与优化模式均为检查退出 0、申请退出 3。资格保持 HOLD_NO_GO。生产激活、执行权、终局均为假。完整清单在 registry.csv，18 个参数保持未知，13 项义务均未解决。

**[已实现]** 普通和认证后端写模式打开调用 recover。增长后端打开走单独的 growth_cold_open，写模式在完成冷重放及存储一致性检查后进入 growth_recover。显式 recover 也会分派到 growth_recover。新鲜历史观察走 check_observed_history 及 confirmations 的 observed_now 参数。activate_observed 在申请切换之前经带时刻的历史检查。ingress::now 读取自 Unix 纪元起的整秒。单独一条成功的恢复回执不提供业务提交时刻或观察秒。

**[已验证]** 包中 store.rs 和 recovery.rs 分别按 Git 对象及登记中的内容摘要校验。ingress.rs 作为额外的时钟入口只核对公开提交的 Git 对象，不计入 23。核对器还复核上述局部调用次序。原生动态采样见前一份 118a656f 观察报告。这里没有把源码序列当作执行轨迹。

**[未解决 / 纯概念]** 合同检查没有覆盖所有项目文件，不证明所有入口的时钟覆盖。没有交付生产网络的授时基准、跨域履约记录或终身失败概率。不得依据局部记录提升资格。

先用 `sha256sum -c SHA256SUMS` 校验，执行 `python3 -IBO verify.py | cmp - verified.json` 及 `python3 -IB verify.py --csv | cmp - registry.csv`。launch.py 是原工作区的收集片段，依赖固定工作树和工具前置。重新执行原门控请在对应公仓树中运行 `python3 -B formal/pon-nakamoto-v1/joint_consensus_qualification.py --check`，再以 `--require-qualified` 复核拒绝结果。
