# 新候选与原件的差异范围

- 原 draft-a 已保留，五个首批 HIA/Rust 源逐字复制；没有修改 repository。
- emitter.py 与旧 trace 资格的 5,017 字节原件相同。
- b3_transport.py 与已实际使用的 8,675 字节原件相同；不使用旧版会提升 FSIZE 的 transport。
- build_direct.py 从原 build.py 派生：新模块/文件名、单函数 generator、纯 source_guard 接口；命令 stdout/stderr 同步；B3 dispatch intent 和完整返回确认修正。原源未改。
- direct_wire / literal Fraction reference / fixed cases / native transport 是新 forward 的独立源。
- qualify_direct 和 check_direct_retained 相对先落 draft-a 仅补 isolated Python 的明确本地 import 路径；checker 另核固定根目录，原草稿保留。
- run_direct_qualification.py 与 direct_custody.py 新增，只执行预注册一次/原件检查；没有执行。
- 三个 Rust 候选原封保留；暂未插入 lib.rs，也未借助 Cargo 证明通过。
- 候选只有 33+6 新 forward 原件资格计划；真实 owner、head 来源、MEM/trace 实际调用另属共同集成阶段。
- 库/源完整性摘要不是数学/权限真实性证明，固定 ABI 校验不是净学习效用证据。
