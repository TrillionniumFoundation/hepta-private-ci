# 复核与复现入口

公开的 PRIMITIVES.hia、BUILD_HIA.py、REFERENCE.py、CASES.py、QUALIFY.py 与数值证明是实际冻结原字。原操作使用固定 Hepta 包 SHA b704385a7c3808646848a6006db5e82633e319ff12dba7618204a0e1eb236d54、Linux x86-64 LP64、既有 direct borrowed-byte backend、GNU ld 2.46，以及协议中逐文件固定的依赖闭包。没有安装新浮点 opcode 或改变语言 ABI。

PROTOCOL.public.json 是路径去敏的文档派生件，不是原执行协议。其 source_identity 指向私有原包中的原 PROTOCOL.json，原字不变；PROTOCOL_DIFF.public.patch 同样明确是派生 diff。完全按原身份复核时，以私有归档内 q2/PROTOCOL.json 与 q2/FREEZE.json 为准。新机器重新执行应先固定自己的合法路径、依赖和工具链，再建立新的执行身份；不能把新结果沿用为本次 q2。

## 只读核现有结果

先取得私有原包 RN_F32_Q1_Q2_PRIVATE_RAW.zip（1,420,883 B / SHA256 38626fd610606221a94a9efe5474ee63dcd88ddd81b59a9c3c13867f87225cfa），在已有私有临时父目录执行：

```sh
python3 -I -S VERIFY_RECORDED_EVIDENCE.py RN_F32_Q1_Q2_PRIVATE_RAW.zip \
  --temporary-parent /YOUR_PRIVATE_TEMP \
  --output /YOUR_NEW_OUTPUT/INDEPENDENT_RECORD_AUDIT.json
```

helper 仅使用 Python 标准库，核归档完整 SHA、CRC、所有成员 SHA、20 个冻结成员、q1/q2 oracle/workload 原字一致、481×4 观察、唯一 path handoff、45 对 journal、只读临时 SQLite 副本及可信退出见证。它不访问协议中的原 host 路径。SQLite 临时副本仅在新建的自有 TemporaryDirectory 中，以 mode=ro&immutable=1 查询；输出用 xb，已有文件不会覆盖。失败会保存错误并返回非零，不能当作通过。

此 helper 的独立性限于对保存记录的另一个读取与核验实现，不是另一个 RN-F32 算法证明。它不重新生成案例或 oracle，不加载原 HIA 程序，不执行实际 native binary。原语实际执行的证据仍是原 journal、measurements 和可信 job 终态。helper 源在发布准备时仅 AST parse，未将“已准备”写成“已运行”。

## 科学范围

234 add + 234 multiply + 13 dot/extent 例全部在运行前固定。恢复 q2 没有依据运行结果选择新数值案例；只修复工件传输合同。q1 失败和准备错误都保留。该切片不涉及训练数据、测试集、checkpoint 调优、模型收益或 live 权重。
