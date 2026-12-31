# 受控本地库存草稿的组件交接

目标是让一份已封存的 HCSN 应用回执经真实文档工作进程、Java 桌面控件和 Hepta 的原子发布函数往返，并把撤销建立在实际重新读到的六行上。只使用合成内容，测试方只允许在新建临时目录中操作。没有在线设备动作、账户、配置变更、服务注册或外发。当前材料冻结试验入口和源码来源，进程执行结果另行记录。

## 三个主线的接口边界

|仓库与固定提交|查到的接口与限制|
|---|---|
|Hepta `1bcaad9027a5eb6d6cc39788f1ab2e1421b6cf06`|[artifact_publication.py](https://github.com/TrillionniumFoundation/Hepta/blob/1bcaad9027a5eb6d6cc39788f1ab2e1421b6cf06/hepta/artifact_publication.py) 的第 50、90、110 行分别是 `publish_verified`、`verify_published` 和 `withdraw_own_link`。原字节、普通文件身份和发布路径必须共同成立。该工具用于编译工件，此处用它核对本地工作簿的完整字节。它没有发出内容许可。实验只用未启用原生选择器的独立 Python 参考实现。|
|hepta-runtime `aa477e92f51562b90824619d19287f32532156f4`|[documents.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/aa477e92f51562b90824619d19287f32532156f4/src/mcp/runtime/documents.rs) 第 19–33 行按顺序嵌入七个原始 Python 文件。第 323–357 行另有控制器路径检查、管理员选择的解析器、写入审计和子进程启动。本实验仅在私有测试根下调用相同的文档工作进程代码。未调用 Rust 服务、MCP 分发、远端功能或已安装配置。|
|hepta-private-ci `1ab801eb0481d9f85ed95078fc893103ebbac623`|[hepta-automation/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ab801eb0481d9f85ed95078fc893103ebbac623/codex-rs/hepta-automation/src/lib.rs) 第 10–13 行把 `effect_executor` 限在单元测试。产品执行依赖持久任务记录、独立最终授权及效果观察。[HCSN TaskFlow](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ab801eb0481d9f85ed95078fc893103ebbac623/codex-rs/hepta-automation/src/hcsn_taskflow.rs) 接入训练作业，没有提供表格操作授权。`codex-rs/hepta-runtime/src/organs.rs` 是只读状态组合。|

移动入口沿用[前次核查](jhandoff_zh.md)的限制。测试里的 Swing 属于真实 JDK 控件，通过事件调度线程与单元格编辑器调用，在无窗口环境执行。没有借此向手机工具登记新动作。此前实体设备的特定业务验收不能外推到本试验。

## 互通条件

Hepta 把暂存文件与发布文件硬链接到同一 inode。Runtime 的 [file_metadata.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/aa477e92f51562b90824619d19287f32532156f4/src/mcp/runtime/file_metadata.py) 第 109–112 行在原子替换时明确要求只有一个链接。因此不能把双链接发布路径直接当成可编辑工作簿。本实验首先要求原进程拒绝这种编辑，再核验发布内容未变。工作区以独立单链接草稿承接同字节副本，同时证明发布核验器拒绝将该副本认作它拥有的发布链接。

[document_local.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/aa477e92f51562b90824619d19287f32532156f4/src/mcp/runtime/document_local.py) 的 `publish` 第 79–113 行包含文件锁、旧摘要复核、同目录替换和文件、目录同步。`edit_worksheet` 第 397 行开始处理范围写入，若需要会使公式缓存失效。这里只写入数值，不依赖公式计算。两个并发工作进程在相同草稿上提交相同已核对的申请，要求恰有一个提交成功。败方须明确报告过期指纹或读写期间内容改变。这个约束只针对参与同一协议的写者，测试不覆盖非协作写者或突然断电。

## 实际数据与验收

1. 从[三轨库存回执](pcast_cpu.json)的已解码六行取得目标。对照[旧桌面及移动记录](regional_hosts.json)的计划和三份四列摘要。两份档案都已完成历史撤回。本轮是另行批准的本地草稿回放。模型在历史计算中贡献城市关系。本次没有重新做物理前向，数量换算、排序、发布和撤销由宿主实现。
2. 原文档工作进程创建 Inventory 与 Binding 两个工作表。第一张包括区域、初值、现值、增量、代。第二张钉住模式、来源摘要和申请摘要。Java 将实际重开的库存交给 `JTable`，按区域降序展示，以区域键确认目标，经过 `DefaultCellEditor` 停止编辑来提交。六行均改变视图坐标，保存阶段合计 18 次编辑。
3. 仅在工作簿的 C2:E7 范围原子提交现值、增量和代。重开工作进程读取 A2:E7，并由独立的标准库 ZIP 与 XML 读取器检查坐标、数值、第二张表和非修改部件。保存后的实际字节另作暂存，先用错误期望字节验证发布拒绝，再由 Hepta 发布正确副本。Java 只接受发布副本上重新读到的明细。交换欧、北美两行现值与增量仍保持总量 860，须拒绝此次确认。
4. 正确确认后通过 `StateEdit` 和 `UndoManager` 一次撤销保存的 18 个单元格，再给每行写入终代 2。验收要求 24 次编辑器提交和 42 个模型更新事件。工作进程重新保存和读取。前四列恢复，终代保留。此时再次发起有当前文件但不符合初代条件的申请，应由本地测试适配器拒绝。再用两份旧指纹分别试写，均须被原文件操作拒绝，且工作簿字节不变。
5. 保存副本和初始副本按原发布函数逐一核验、撤回和重复撤回。测试目录自动清理，最终只输出汇总。工作簿包内时间等信息可能改变整体摘要，跨机器比较宜使用三份四列语义摘要。本层不防所有文件一起回滚，前述 [JGuard](jguard_zh.md) 的独立见证未在本次接通。

## 离线复验

在 Linux 本地文件系统使用含 java.desktop 的 JDK、Python 3.12 以及 openpyxl 3.1.5、lxml 5.2.1 和依赖。工作进程需支持硬链接、扩展属性、进程文件锁和目录同步。测试以本机已准备的独立环境执行，无需运行时下载。工作进程自身保留原资源上限。

[来源清单](japp_sources.json)给出每个输入的仓库、提交、路径和 SHA256。self 指本组发布的提交。由可信一侧取回十一件原件，构造仅包含这些文件名和 UTF-8 原文字符串的 JSON 对象，保留文件自己的末尾换行。不要把仓库原文提交到本分支。启动器核对精确文件集和每份摘要。源包不提供命令、任意目标路径或配置。先核对本组清单再从标准输入交付 JSON。

```sh
sha256sum -c japp.sha256
python3 -IB japp.py < "$OFFLINE_JSON"
```

V8 已按 `documents.rs` 的 `include_str!` 顺序独立复算 WORKER 的 95,823 字节，摘要为 `41cd01ea340b4e0f0104122906a1651dc83e097ce13548da8267c238fb10e051`。七个嵌入文件依原构建顺序以单个 LF 分隔。拼接中包含其他格式处理器以保持同一工件，试验只使用本地工作簿创建、读取和范围修改三个入口。Python、Java 与实际工作簿结果须另行实测，不能从摘要推断通过。
