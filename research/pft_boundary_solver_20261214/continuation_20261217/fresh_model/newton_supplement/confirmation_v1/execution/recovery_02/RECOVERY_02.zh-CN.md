# 新校准的身份恢复：准备完成，尚未执行

## 保留的未知原尝试

原科学作业为 `1a28816c5c5-774e-49a3`，请求 digest 为 `b961bb91cd5a50e677099873eebd939cb2ed622fb879cbe9c1aeede3670e5e8f`。它的启动确认丢失，原始状态为 launch_unknown。SSH 恢复后未观察到原私有作业目录、原 wrapper 目录或 calibration_01 目录；这些观察不等于历史从未执行，也不允许将未知时间或CPU成本写成0。

只使用官方 process_retire_unobserved 与原 job/digest 完成未来启动栅栏。官方最终原件为 retired_unobserved，future_original_launch_fenced=true，retirement_publication_confirmed=true，fence 818 B，SHA256 `281af8f24d11d8ae495129c72394523614a906eb5fa6140f305a994ad5f41cb4`。原件中的 historical_execution_outcome=unknown、current_process_quiescence_verified=false、business_effects_reverted=false 原样保留。原 start 不得重放。

栅栏后，对原 unit 的 system/user 两种scope分别完成只读观察，均为 not-found/inactive/dead/MainPID=0，两个原业务目录仍不可见。这只是当时的观察，不改写历史与原栅栏原件的范围。

## 未知额外工作的记账范围

固定源的单次未知调用上界：每候选最多一次安装CE尝试，九候选共最多九次；共享 parent oracle 最多两次；一次loader及最多32个probe token；head readout最多9×640=5760行。新科学骨干token访问上界为0，loader probe单列。wall、CPU、RSS实际值未知，不据这些工作上界估算成实测耗时。

新计划在外部不确定性台账中为每候选再保留一次可能的原安装CE调用。已知训练调用＋独立审计＋未知原安装上界＋计划替代安装上界的最大值为37，仍小于原每候选10000上限。该上界不改写原封存训练报告、新科学代码或任何资格门；混合oracle类别不代表相同计算成本。

## 新计划保持的科学内容

沿用#35 commit `f36df8a31fee0aa03b5a69596aef158797d71f45`，manifest SHA256 `42bef774bfcdc8e0f7fb01e65ed63ef4912507fb10139dd15e5ed385973a5467`。三份执行源码、协议、原九候选和所有阈值完全相同。科学argv仅将 --out 改为 calibration_02；外围receipt独立为 execution_02。原始28项pin保持不变，另加5个恢复证据pin。

此文档和ready计划用于根代理先发布并回读，再单独授权执行。当前尚未创建替代科学作业。若原结果以后恢复，两次结果均必须保留并独立审计，不根据结果优劣选择采用，也不重选参数。所有最终test及FP32后处理继续禁止。

替代计划SHA256：`0b0d2f3d5ddda5ed7f3dbe19b3a2f0482e618a002f6322775aad06124f5aa0a5`。

拟用唯一key：`pft66c-confirm-01_newton_calibration-recovery02-42bef774bfcd-20261218-v1`。
