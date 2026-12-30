# 固定 85f 语义审计：检查点 009

固定提交 `85f378d4738b655294ff3b31647a2817ba87232c`，根树 `eee74624a5298d89daeb1000a3ded54535275ee8`。完整身份分母仍为 29,670 文件；本包新增 20 个此前未读实现路径，当前全文读取 193 件，加上 385 件严格 path/blob 同一的旧全文继承，共 578 件。另附全文读取的 Cargo.toml；本地执行器断连时无法复核其旧分类，故不把它另加到覆盖分子。尚有 29,092 个路径在该严格账内仅具身份/未读；917 个 hepta/src 候选中的剩余数为 549。这里不是全仓或全生产链通过声明。

## 当前真正接合

活跃 canonical/verified 路径把实际 registry 候选、独立签署的价格/证据、同一 objective/state/model、KG 约束与当前 exercise 边界相接。它返回有界、明确标作 heuristic 的方案；签名和私有类型保证身份/批准流程，不能把外部估值变成已校准的条件联合律，也不在这里执行 encoder、decoder 或全局训练。

resource_portfolio 真实进入 library，保留 covariance 交叉项和六维资源预算，但它是 supplied mean-variance 的 greedy shadow 选择器，始终 DENY_ALL。当前验证没有 PSD 或物理联合律检查；其源测试中的大 covariance 也说明不能将这些 DTO 直接解释为真实协方差。它与本项目 scaled-sqrt recursive NDU 是不同的 profile。

policy.rs 及六个 helper 的正文都读完，但当前 Cargo.toml 只指定 src/lib.rs，后者没有声明 policy 模块。这七件的源码和内嵌测试不能冒称默认库中的生产接线或实际测试通过。本包同时保留活跃 canonical/verified/source 与该非注册族，避免只凭文件名作能力声明。

## 待继续定位的准入边界

graph::optimize_with_factor_graph 在内层 4096 cap 前先 collect factor IDs；verified pair_evidence 在完整配对校验前按 caller 长度分配 capacity。它们是需要查实际上游界限的具体源码顺序问题，本包未将未核调用风险升级为已证生产故障，也未修改源码。

独立 credit 前置 cap 修复保存在 `751db34b57c0255945ce707382a9a84e5a896ca1`。最新固定 `025fa5bb456847487f68eaa66f745c7c33a9aa93` 的三件相关源与 85f 相同；该修复和最新六件只读观察不扩大本包固定快照覆盖。

## 保存与范围

本批正文已经完整读完；随后三个只读本地命令在 CreateProcess 前因 executor transport disconnected 失败。原错误保留；依靠原 V8 完整来源和同固定 Git commit 的读取恢复打包，没有把重读当新语义覆盖。全部原 source、逐件 notes、累计 read ledger 和完整剩余 hepta/src 路径在包中。SHA/长度检查仅是保存数据验证；H、科学、模型、求解、参考、编译、测试和普通 ref 写入均为 0。
