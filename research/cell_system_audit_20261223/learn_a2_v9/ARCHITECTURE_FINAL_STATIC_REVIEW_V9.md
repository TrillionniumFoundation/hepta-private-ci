# A2 V9 最终格式差分独立窄审

结论：PASS_WITH_LIMITS。本次只读审阅没有发现已检查的实际 CURRENT、参数读取、Cell 执行、截止时间或 Agentd 消费语义发生漂移。没有运行 Rust、模型、Reader、原生核或任何科学资格，也没有修改候选源。

## 精确输入

- FINAL_SOURCE_MANIFEST_V9.json：15098 B，SHA256 71be599beed0488f3781bcd1a9c3076d4fd249c3446dde6b09402fbc999b9ed5。
- FINAL_DIFF_PARTS_V9/INDEX.json：4298 B，SHA256 f1518845069d4af51e94d2e5cfc160cf0016be51ff0200b09378a9db87fb400a。
- 18 份 per-file diff 全部完整读取到静态分析器，并逐项核对索引的 bytes/SHA；没有把截断输出当完整文件。
- 18 个 POST_FMT_DIRTY_SOURCE_V9 原文件逐个由 file_info 重新取得全 SHA256 和 bytes，全部等于 manifest 的 final 项。product 仍是 555b6055d7ff17abf1e503821dd95f9839213511。
- 本次未重新计算原完整 diff 拼接 SHA，也未独立重验人工资格的全部原始记录。30/133 属于已交付的原资格，非本次新增结论。

## 审查方法和发现

全文人工阅读关键七份差分：入口、canonical、clock、driver、ledger、owned、publication。其余差分进行了完整的静态文本比较：先单列 imports，再比较非注释 token 序列；imports 的展开/排序保留相同路径、可见性和符号。忽略逗号的辅助比较仅用于定位差异，不是 Rust AST 等价证明。额外 token 差异全部定位到模块排序、类型闭合与赋值的空白分隔，以及等价 closure/match-arm 花括号排版。

1. canonical 继续在未知 Reader 输出前准备两个独立候选的 fixture material，post-selection 只匹配实际 candidate 与 use binding；没有把签发夹具改称真实独立任务评价。
2. owned 仍沿实际 published/CURRENT、原 R1 参数 material、原 scope/sequence/Cell step、实际 canonical 输出消费链运行。逐窗 scalar/receipt/prediction/confidence 检查、abstain 的真实分支及两个 actual owner view 保留。
3. publication 继续用原 owner 的真实 current_registry_view、完整 manifest projection、完整 head payload bytes 及 revalidate。历史读取仍走 ArtifactOwnerCurrentReaderV1，不创建新 parameter owner 冒充原 authority。
4. clock、driver、ledger 的原 MONOTONIC/绝对期限、单 worker MultiThread、单 blocking worker、unknown 保留与禁止替换调用未改变。新 block 只是原表达式包围，没有续期、降级成 HOLD 或重试。
5. 入口只是模块声明排序及 main 展开；全部 Linux cfg/path 配对保持。其他 imports 拆分不改变调用点。

## 证据边界

实际验证绑定 tested 字节与已保存 binary；最终格式字节没有重新构建或测试。manifest 已明确 tests_or_reader_runs_after_fix_fmt=0，不能把格式后的文件称为再次执行通过。研究例子的 fixture issuer、参数来源与 A2 人工名册范围保持；本审查不宣称 HAR 学习效果、生产默认接入、跨代总收益或 RSI。原编译、拒绝、unknown 历史不得删除。
