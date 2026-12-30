# Projection 恢复屏障与有界读取：实际修复

生产提交 `058b13ae9d7f794f2192772a82e6b87dc5d11cc2`，PR [#8875](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8875) 已打开，尚未合并。3文件、289改动行。

固定测试父本 `8de88fd39f823b7707b6906dbe7892b8855b20dd` 的正常 TEST→FIX→FMT 全部退出0：整个 codex-hepta-ndu 包 **163 passed、0 skipped、6 binaries**。4个新增回归覆盖同步失败后的恢复/撤销保留、坏/partial镜像先拒绝、metadata先拒绝、增长文件的哨兵上界和精确上限。原7项store测试及4阶段 mutation fault 断言继续通过。FIX/FMT后未再运行测试。

现有image须先完整语义回放、再由原 persistence.sync_parent(root) 完成目录持久化，之后才能返回健康句柄。失败返回原Indeterminate。读取先按同一描述符metadata拒绝超限，再以MAX_BACKUP_BYTES+1哨兵限制正文。上限仍823,308B，保留原journal格式、授权、backup前缀和Unix/private-owner合同。

最终生产文件与测试时逐字相同；两个测试文件只有空白/尾逗号格式差，全部字符串字面量相同。最终源完整收取43251B / `405ed8f7614396edf5608e043337bbb4a9e5a8f14ec2619c74edd839a683ea49`，没有新增ignore。普通main推进至 `c6638a0f5c1438fca7316b7ab20d50e26e0f0961` 时，production/tests/owner/journal四份相关源仍与测试父本相同。

完整最初SOURCE_ONLY包、H请求与终态、5页测试日志、PREPARE_STEPS、最终源码和Git回读均保存。回归使用真实文件操作与目录同步故障注入；没有宣称实际断电实验或已生产采用。这个工程修复也不替代NDU训练/真实输出质量的研究资格。
