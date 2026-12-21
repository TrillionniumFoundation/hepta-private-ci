# 单次已保存模型 LP

这是新目录 full_theta_phase1_saved_model_lp_v1 的静态包。作者未执行其中Python源码、import、AST/compile、HiGHS、模型或H工具，未修改Git ref。完整文件通过普通Git create_blob/full-fetch封存；本地executor离线时不声称已经落盘。

主要改变是对同一48列、原96signedκ、原系数L1帽执行一次固定HiGHS-ds；采用γ=ceil_pow2(tbar0)与正dyadic行尺度，保存完整矩阵及原单位有理primal/weakdual证据。它不会重新算VJP、范数核、Gram或媒体。

源码 solve_saved_model.py 读取4份实际原件。INPUT固定所有身份和菜单，PROCESS固定ROOT唯一请求及隔离venv路径。依赖恢复仍是独立前置：编制时SciPy尚未安装，前次下载失败被保留，不能算作LP已执行或把未执行填成成功。

正常有候选输出48个little-endian F64系数；正常无候选输出空系数和明确状态。两种状态都不证明真实96κ或θF。代理最佳上界保留原点、旧c、新c各自来源。完整接收设计见RECEPTION_PLAN，真实三个端点的后续设计见FOLLOWUP_PLAN。

旧结果保持：独立λ1为79/96、PARTIAL_RESTORATION、θF为空。新源码未给出任何新数值。原大实验和失败前缀不改，heldout不参与新方法选择。
