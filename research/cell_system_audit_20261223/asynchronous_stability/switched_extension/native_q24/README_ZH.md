# 原生 HIA 切换内核：有限数值资格

本轮新增 `.hepta` 源码确实经固定 B3 原生编译为 ELF object，再用 `ld` 链为 shared library。编译器没有加载禁止的宿主 codegen 模块；源程序生成器只写文本。B3 身份为 `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`，编译源 revision 为 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`，复用原独立恢复材料。这个具体编译路径不代表全部语言或运行时已经自举。

- 实际 ELF object：2,760 bytes，SHA-256 `edf06b8560f234977f03e80f121bab6a5d387bdecc79454a17e6d43bb686ae31`。
- 实际共享库：13,096 bytes，SHA-256 `1098795a821c3e4bab1e1b03ac7d55521633666c5ff8d2688656b1fa7e18b1a8`。
- 构建程序报告 wall 112.446 ms；完整构建进程约164 ms。资格程序 wall约7.154 ms；这些是一次功能运行，不是跨语言性能基准。
- **695 次真实原生调用全部通过**：200格点、256固定随机、15拒绝、64交替、64驻留、96延迟驻留。
- 15项非法输入均返回拒绝，output零写；所有输入、workspace、独立guard区保持原字节。
- 合法调用的完整返回码与输出帧同独立整数参考相等；64步交替精确保持非零二周期。每版本8步、以及D_bar=2时每版本24步的驻留轨迹满足所列非负例的有理数上界。

输出是两个数值坐标，没有生产owner的持久epoch/revision、外部worker账本或Agentd评分消费。因此这里只关闭有限数值核资格，不登记生产异构cell闭环、任务增益或RSI。

`evidence.tar.gz` 保留39个成员，包括38个文件的清单、编译输入/回执、实际object和shared bytes、原输入输出trace、构建及资格日志、编译前冻结源码。归档57,931 bytes，SHA-256 `5cb205cbc3cb1968bf81f80fa8a5ec2b81a9ea6f73013a65e85226b8a5304384`；取回后逐项校验38个文件大小和哈希。

`DOC_AMENDMENT.json` 记录测试后只对中文合同的一处量化误差措辞作精确化：当前两个向下舍入残差的差上界为 `1/(2Q)`，一般双侧绝对误差相加的 `1/Q` 是保守界，不能说此核一定可达。所有执行源码、生成HIA和机器码均未变化；没有为文字修改重跑native。复核历史产物时使用归档内的原source；要核验当前完整source manifest，应从当前源码新建build目录。

实际 MCP discovery 仍有单独缺口：返回的v8目录与 x230旧release失效解释器绑定，原请求核对为exit127。此次使用已经核验且授权的ROG v9/B3构建路径，没有修改共享MCP配置，不能用本次成功声称该旧安装已经恢复。具体范围见 `DISCOVERY_LIMITATION.json`；私有原始观测保留在本轮完整证据包。
