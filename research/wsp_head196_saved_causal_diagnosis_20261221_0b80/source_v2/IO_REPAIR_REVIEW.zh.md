# Head196 保存工件诊断：隔离 I/O v2 修订与资格

## 当前状态

v2 只完成源修订及自有微型 CAS ZIP 的 I/O 功能资格；真实 305 世界诊断尚未执行。实际数据重新派发须由 root 对本包精确协议复审。原 v1 科学事件和第一次资格夹具失败均完整保留，未回填成功，未使用新的模型、前向、DP、PMF、拟合或采样。

## 精确入口与修改

- 本目录：/home/qian-qi/wsp0b80-head196-saved-diagnosis-preparation-v2
- PROTOCOL_V2_DRAFT.json：4972 B，SHA256 c2f5f5b1e03d6a451493ed56d2505bf09f66e036de3c93574df9d0ee1baaadbc。
- diagnose.py：12315 B，SHA256 a89238fb1aeaf20cbcf2140f38e333d4b87983d5510bab47b342eba16677bdd4。
- REVISION_DIFF.json：2651 B，SHA256 7fd846217275ccaface3af99f87213f89b1b44ae56cadc9ebaf86000771b41d7。
- 输入 manifest 与完整 152472944 B 原档案的 SHA 均沿原冻结值。

仅控制器的 Scope/main 发生修改：在装载审计钩子前显式导入 encodings.cp437，并检查其绝对路径及完整源 SHA；只为当前输出根本身增加只读且带 O_DIRECTORY 的 open，用于 fsync。没有开放整个标准库或其他目录。四个科学/算术/I/O 模块原字不变，数学合同、305 世界、134211 状态、七臂、资源和计数上界不变。旧十文件合同与说明保存在 retained_v1；v2 source_files 列出实际调用的五个运行模块，旧协议 SHA 另绑定。

依赖 /usr/lib/python3.14/encodings/cp437.py：34564 B，SHA256 5c2a5015cd36cf7f561269f33dec4c323093d3d88b0673969accdabdcb9ce2cb。此 pin 不构成允许审计开始后重新读取它；负例仍检查该读取被拒绝。

## 保留的两个失败

原科学 v1 job 1a29b1bd508-d253-6a56 持久化 exit 1。它完成原 ZIP SHA 读取，但没有读取任何逻辑科学资产或处理任何世界/状态。ZipFile 惰性 cp437 导入被原 Scope 拒绝；随后失败落盘的根目录 fsync 又被拒绝，因此没有成功终末资源回执。RESULT.json 与 FAILED.json、原源、原协议、原派发和完整 H 回执全部保留。原失败没有转为成功。

第一次自有微型资格 job 1a29b218975-d253-6aa1 亦 exit 1。原因是我创建的夹具使用 ZIP 成员 fixture.txt，而正式 Reader 要求 assets/<内容 SHA>；这是资格夹具错误，不是科学结果。qualify_io.py、IO_QUALIFICATION_PROTOCOL.json 和 io_qualification_v2 原样保留。没有实际模型或科学数据读取。

## 修正夹具的实际资格

唯一执行 job 1a29b2782c5-d253-6aeb，key wsp0b80-head196-io-cas-fixture-qualification-v2，durable succeeded / exit 0，stdout 595 B、stderr 0、无超时/取消/自动重试。

- qualify_io_cas_v2.py：3446 B，SHA256 ddbaf6510e2ee7fd808a5160fcf020fcc05d03046c3b7cfa686a11b932e1abca。
- IO_QUALIFICATION_CAS_PROTOCOL.json：1841 B，SHA256 6a562b13df5e69a3f0145754b14325b0668ae9c868d40e8c2c70482d9a542dc6。
- 实际读取唯一自有字面量 own-io-qualification 加换行，共 21 B，SHA256 f0eb89a0d09ebbdfd1325fca722fe657df0c4de505266fcfc264a5ade3dbf8b4；ZIP 成员按此 SHA 放置。逻辑读取 1、物理资产 1、科学载荷 0。
- 正项覆盖原 Reader 的完整 ZIP / 资产字节与 SHA 校验、嵌套写入与文件 fsync、Writer.finish 的嵌套及根目录 fsync、终末自身长度固定点和字面量完整读回。
- 三项拒绝均通过：未申明私有路径、审计开始后重新读取 cp437 源、没有 O_DIRECTORY 的输出根读取。
- 输出总量（含终末）：1431 B。post-fsync/readback CPU 0.018255690999999998 s，wall 0.02400897303596139 s，max RSS 23732 KiB。这是轻量功能资格成本，不是实际诊断成本。

输出位于 io_qualification_cas_v2/output。RESULT.json：984 B / 10b4224aca8823b84e7a870bcb286c8548b08221b8b2ec24899c74717a079c86；TERMINAL.json：196 B / f149a98d46adb39838a43b2c6dc7dd41e19a30bb9a6d8a78e2074e34ec3f382c；OUTPUT_MANIFEST.json：230 B / 865c31d43803be64cfe5b6a7c9a7873d326a8590a0d4aed02744cfd504997f81。

H_TOOL_RECEIPTS.json 保存全部三个 job 的请求、launch、durable status 和完整 stdout/stderr 回读。

## 待审的唯一实际派发

/home/qian-qi/wsp0b80-head196-saved-causal-diagnosis-v2/PREPARED_LAUNCH_AND_ROUTE.json 已准备，尚未调用。唯一 key 为 wsp0b80-head196-saved-causal-diagnosis-reviewed-once-v2。沿用已有正式 Colab/Kaggle 元数据和 private profile 源 pin：Colab 三个 CPU account ready，但每文件 4 MiB / 总 8 MiB 不能接收原 152 MB 档案与 6 MB manifest；Kaggle HTTP_ERROR。没有扩大 profile、拆分以绕开限制、创建 cloud job 或借用旧 UNKNOWN。拟用 ROG 自有 CPU 输出根；300/310 CPU、360/400 wall、512 MiB、128 MiB 写前总帽保持。

资格只说明这条显式 I/O 路径能闭合，不承诺全部真实输入的数值身份或科学成功。任何 v2 数据事件的字节、资源、整数范围或精确恒等失败都须按原合同保存，不放宽容差或自动换 key 重跑。
