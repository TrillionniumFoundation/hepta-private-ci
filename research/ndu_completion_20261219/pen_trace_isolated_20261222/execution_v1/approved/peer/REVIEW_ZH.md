# PEN trace 隔离 runner 独立窄审

## 结论与范围

CORE_INDEX 0a3e8452b62708f589cc9697180168f41a056913 的三份新 Python、三份精确父文件、PEN_PLAN.json 和差分均全文静读、首末全文核同：八对象 179,677 B。固定正常路径未见新的确定阻断。没有 Python/Rust/Cargo/模型/H/宿主执行，不把本结论写成三个测试实际通过。

本审未重新获取四份 source bundle 或 24 个归档内容，也未审最终 metadata 增量。固定库存及其消费逻辑在范围内，原件内容闭合仍需 Root 的最终准入。已收到最终索引 73f4fd1e10ebc0a03f82d3335f80881612b79c96 的作者通知；没有把未读元数据算作本审通过。

## 精确差分

原 patch 的文件间空行仅由静态 parser 当分隔处理，原字节未改。三文件正反零模糊重构都相等：

| 新文件 | 精确父 | hunks | 增/删 |
|---|---|---:|---:|
| run_pen_trace.py | run_golden_rust2.py | 12 | +37/−61 |
| pen_prepare.py | golden_prepare.py | 5 | +57/−36 |
| pen_checks.py | golden_checks.py | 7 | +113/−21 |

合计 24 hunks、+207/−118。单件完整身份和重构结果见 READS.json。

## 源码定位

1. run_pen_trace.py:156–229 消费 Root freeze/AUTH SHA、八 payload、31 external、固定原 Owner/IO 模块和完整 compiler profile；导入路径逐件核同。prepare:124–177 在工作区内容写入前完整核四 bundle whole pin、唯一路径、每成员 bytes/SHA/mode、178 文件 1,930,018 B 与 Cargo.lock 的 24 registry checksum。24 原压缩归档合计 2,210,471 B，未以包名替代内容。

2. prepare:178–218 只在新 output 建 workspace/vendor/cargo_home/target/tmp，create-only 写后完整回读和 fsync，核全 workspace/vendor。gzip/tar 继承有限展开、成员/文件帽，禁链接、穿越、稀疏成员和 checksum 覆盖。未改 Native35 树、未加入网络。

3. checks:209–255 固定唯一 Cargo 调用 codex-hepta-neuron / hcsn_pen_trace / offline+locked / no-run / ci-test / x86_64-unknown-linux-gnu / -j1；select 要求唯一成功 build-finished 与目标 test artifact，固定 manifest/source/name/类型并全 pin。真实 --list 必须恰三名；三次 exact/nocapture/test-threads=1 各必须 1 passed、0 failed、2 filtered，不能空过滤通过。最终必须五个原 Owner command 全闭合。

4. checks:124–206 正确处理同行 test NAME ... JSON：保留唯一精确 harness prefix，仅移除已解析 JSON，使随后 ok 接回；原 Owner stdout 不改。u32 word 导出允许保存非有限位型，不写非法 JSON 浮点。八真实 row 与负模型 row 65535 的 model/rows pin、192-cell 顺序、阶段、工作和完整向量形状受核；负例固定 Arithmetic/Readout。九条 trace 与 duration/全部向量共受 23,228 word 帽。hit ln/exp/expm1 取实际一致计数，≤192/trace。

5. parser 并不独立重算每个 cell/spike。逐位数值与错误语义由固定 Rust 三测试承担，不能把格式验收称为另一数值 oracle。完整 predict trace 仍为后验观察，不是可中断执行或预算节省。

6. runner:254–325 保存首错、实际 case 数、incomplete 阶段；after compiler/input/tree/config/artifact 或 cleanup 任一失败撤销 passed。Owner 失败仍保存原 stdout/receipt，不能声称失败 stdout 内所有 trace 一定已解析。部分 preparation 写和已解析 trace 前缀另存。330–377 写后全读 RESULT、核 evidence manifest 与 strict disk；更晚失败退出 1 并尽力写 FINALIZATION_FAILED，不能单凭早已写出的 RESULT.passed 判断最终成功。失败文件写不成仍需 Root 收原退出和双流，不自动重放。

## 预算与实际边界

H/work/final=600/540/580；compile/list/三 exact 为420/10/30 s，子预算总上界520 s仍受共同work期限，准备或关闭超帽按合同失败。8 GiB/CPU200是请求限制，不是实测占用。

bootstrap 与原 byte_inputs 的8 GiB/200,000 read、1 GiB Python写分别记账；8 MiB受控metadata预留五Owner记录；新树另有2 GiB逻辑磁盘帽。归档展开128 MiB、成员16 MiB、最多10,000文件不变。没有据静态上限宣称实际构建一定完成。

没有要求修改冻结三核。0候选执行、0 H、0host写、0ref；最终bundle/metadata、实际库/编译器和资源终态不在本次源码结论中冒称通过。
