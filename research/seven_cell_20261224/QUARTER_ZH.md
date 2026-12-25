# 让原生精确损失核读取真实的历史接受集合

后续在[新版前缀接口](PREFIX_HISTORY_ZH.md)中核对了全部 64 个前缀。新接口拒绝跨上下文使用旧回执，复核未重新派发。

上游 [12 月 24 日的实现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ceb639241b8c07b792594de7651087b5b3393d75/research/cell_system_audit_20261223/mem_conditional_credit_v1/exact_loss_public_v1) 已完成 14 个数值用例，并指出实际所有者的历史前缀尚待消费。本次使用本研究分支原先保留的 64 项接受集合、原始完整父头和当时的 V1 候选，增加 **1 次** 精确损失调用。未重复上游 14 项用例。未重新调用旧 MEM、trace、forward 或 Reader，未运行训练或部署。

## 证据和结论

[历史清单](after_worker/series.json.gz) 包含当时 632 个文件的摘要和原生运行记录。核对原始目录后复制到私有验证位置。Rust [消费程序](../../codex-rs/hepta-infer-worker-host/examples/retained_quarter.rs) 冷开 CJ04，检查旧原生调用下界和上界都是 200，所有工作已结算。按父参数身份取得消费集合，每项都满足时间窗口、无授权、原参数与读值约束。重新排序的消费键与最后一次接受集合相同，无过期、放弃、重复或替换。完整父头与候选解码后仅偏置不同。

设 $Q=2^{24}$、$m=k/4$、$m'=k'/4$。从实际键对应的 64 个目标得到 $S=16,777,216$ 和 $\sum y_i^2=4,398,046,511,104$。父偏置为 0，旧候选偏置为 8,388,608。比较固定接受集合上的平方损失总和，有

$$
\begin{aligned}
L(k)&=\sum_i(m-y_i)^2/Q^2,\\
L(k')-L(k)&=(m'-m)\,[64(m'+m)-2S]/Q^2.
\end{aligned}
$$

| 核对量 | Q48 整数分子 | 归一化 |
|---|---:|---:|
| 父参数损失 | 4,398,046,511,104 | 0.015625 |
| 原 V1 候选损失 | 215,504,279,044,096 | 0.765625 |
| 候选减父参数 | 211,106,232,532,992 | **+0.750000** |

四种计算途径一致，包括 Rust 逐样本直接求平方和、Rust 因式分解、上游独立有理数规范以及新 HIA 内核的实测返回。V1 会把同一任务的训练代理损失扩大到 49 倍。这个反例足以否定该更新对任意合法前缀的单调保证。换成不同的接受集合，平方和未必能抵消。对未来任务的效用、实际部署价值和替代方法的优越性还需独立验证。

## 绑定与执行

- Rust 把原日志、父身份、完整发布物和父子头摘要、样本数、目标和、平方和、每个键及其原始目标和来源、实际库身份写入上下文，独立构建 192 字节输入帧。全部准备工作先在无 Python 端口的模式下完成。
- 本地通用前端不能直接构建该 v9 缓冲区内核。改用上游已经保留的 B3 构建物，核对 [公开构建摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ceb639241b8c07b792594de7651087b5b3393d75/research/cell_system_audit_20261223/mem_conditional_credit_v1/exact_loss_public_v1/DERIVED_RESULTS.json) 和 21,288 字节 ELF 的完整 SHA-256。没有冒充重新编译。上游源码、编译器和本研究的标量内核来自不同构建路径。
- [宿主端口](exact_bridge.py) 按原内容摘要核对三份依赖，用原传输器保存单次 BEGIN、RETURN、调用前后缓冲区和保护区。输出取自实际缓冲。Rust 将全帧与独立重建结果比较。[现场结果](quarter_live.json) 的本次原生调用数是 1，调用外围墙钟为 25,267 ns。此耗时不包括准备、起进程和独立检查。
- [冷读](quarter_replay.json) 向 Rust 传入不可用的端口和库路径，重新核对已有输出，新调用 0。两个结果除调用次数外相同。外层 [核验器](exact_check.py) 另检验原 ELF 和构建摘要。[九组故障](quarter_faults.json) 覆盖父头、候选头、上下文、输入和输出、原始缓冲区、回执缺失和工作区。修改只发生在单独副本中，原件与核对副本的 632 项摘要均未改变。
- 这次只消费本分支保存的特定日志。测试夹具使用真实所有者和 HIA 调用，目标值由研究协议给出。生产长期运行、不同父版本、撤销及时间漂移都没有被这个固定集合覆盖。

## 复核方式

使用 [复现环境](REPRODUCE.md)，将上游该提交的 `exact_native.py`、`exact_wire.py`、`exact_reference.py` 和本目录的 `exact_bridge.py`、`exact_check.py`、`quarter_faults.py` 放入独立验证目录。工作进程包默认测试 197 项通过、无跳过。需要同一原始私有历史和构建证据。公开摘要不足以重建原始接受集合。已有结算时只做 replay，不得再次 compute。

```sh
cargo build --locked -p codex-hepta-infer-worker-host --example retained_quarter
EXE="$CARGO_TARGET_DIR/debug/examples/retained_quarter"
python3 -B "$VERIFY/exact_check.py" replay "$EXE" "$BUILD" "$HISTORY" "$R/after_worker/series.json.gz" "$RETAINED"
python3 -B "$VERIFY/quarter_faults.py" "$EXE" "$BUILD" "$HISTORY" "$R/after_worker/series.json.gz" "$RETAINED"
```

现场的 `dispatch.once` 还绑定当时的 Rust 可执行文件摘要。使用格式化后重新编译的不同二进制不能替换原程序。示例中的本地重放检查不承担跨设备账本或集中授权职能。

Worker 示例的静态检查正常返回，仍报告 53 项警告。共享研究模块的未使用入口和遇到不一致即终止的处理没有按生产接口整改。测试与唯一一次原生调用均在格式化之前完成。
