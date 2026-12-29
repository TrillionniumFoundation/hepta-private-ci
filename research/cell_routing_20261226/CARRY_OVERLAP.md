# 主线原生调用与两台运行机的重叠核验

主线 [a811916](../../experiments/multimodal_output_portfolio/hia_budget_chain_20261229/README.md) 带入服务端双路径测量。这里逐份核对原始测量、工作负载、产物引用及余额派生与 [本分支调用记录](HIA_CARRY.md)。服务端 baseline 和 candidate 各自的 20 次早期、80 次后续全部与本机相同的 e907d3d6… 版本吻合。核对了策略及目标位置、输入、父余额、实际返回和条数，未用远端时间替代本机时间。两个服务路径和本分支的相同案例有重叠，新增独立案例为零。

第一次本机全量执行超过 850 秒。保留了部分库，未从其中读取任何成功数据作最终汇总。原程序、同一输入、原两份镜像在新目录重新执行，12:43:23 UTC 完成。对照另一台机器 12:36:27 UTC 完成的[先行完整结果](CARRY_SCREEN.md)，[重跑](carry_screen_other.json)除 NumPy、SQLite 版本外所有字段一致。两次均为 Python 3.12.3。每台机器上的两镜像分别核验了全分支、跨进程恢复、单目标执行、拒绝重放、独立连接争用和提交前中断。两台同属一个操作者，未产生独立消费或所有权证明。

[复核输出](carry_overlap.json)由标准库程序重建。它只读留存证据，可在没有 HIA 服务时运行。主线另有[共享预算](../../experiments/multimodal_output_portfolio/forward_process_interface_20261229/BUDGET_README_ZH.md)，以四种独立资源计量，每次真实尝试必须在调用前预留。这里的整数服务份额不能直接充当四种资源的成本，也不能由纯函数的重试性质推出外部工具恰好执行一次。

```bash
python3 -ISB carry_overlap.py ../../experiments/multimodal_output_portfolio/hia_budget_chain_20261229 | cmp - carry_overlap.json
```
