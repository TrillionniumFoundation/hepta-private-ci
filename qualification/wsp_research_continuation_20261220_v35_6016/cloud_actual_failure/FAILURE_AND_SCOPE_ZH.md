# 两块 Contents 上传探针：原始失败事实与范围

这是已注册分块版本的第一次真实两块流程快照。它追加于已通过的注册闭包，不改写先前的安装资格，也不把控制器退出成功当作探针成功。四次正常输入上传、一次正常 plan 已完成；随后一次正常 execute 的业务状态为 RECONCILIATION_REQUIRED，submit_attempts 为 1。随后一次 router inspect 仍保持同一任务未知。

## 实际最早失败

完整 32 行阶段回执的规范 JSON、连续序号、哈希链及全部任务、profile、源码身份绑定均已核对。序号 19 是首个 archive_put ENTER；20 是 requests.exceptions.ConnectionError 的 RAISE；21 是外层 archive_upload 同类 RAISE；22 才是刷新观察的 builtins.FileNotFoundError。实际有 1 次 PUT ENTER、0 次 PUT RETURN、1 次 PUT RAISE。没有 archive_readback、science_wrapper_execute、child_created 或 terminal_receipt_verified。原始 IOPub 明确 private_inputs_claimed=true、scientific_child_started=false。

完整注册源码的顺序是先 _stage_private，再 science_wrapper_execute；异常退出前者，因此此调用没有调度科学 wrapper。第一 PUT 在远端是否有部分效果仍为 UNKNOWN；没有证明网络根因、运行时已停止或完整两块上传成功。后继 FileNotFoundError 不覆盖更早的 ConnectionError。入口原计划 1,573,945 字节 ZIP 分成 1,048,576 与 525,369 字节两块，现场只见到首块尝试，不能计为两块成功。

## 独立的只读检查 ABI 缺口

一次正常 stage-inspect 在接触 provider 前返回 STAGE_REGISTERED_READONLY_ABI_UNSUPPORTED。已安装解析器固定只接受两个旧 adapter SHA；新分块 adapter 的完整 SHA 是 0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417，尚未列入。纯静态比较证明它与已资格 adapter 的整个模块 AST 仅 upload_private_archive 方法不同；观察接口与数据解码路径保持相同。准备中的修复只将这一明确版本加入封闭集合，仍需新的离线资格及正常版本注册。此事实尚不等于修复已安装。

## 保留边界

目前 collect=0、release=0；原任务未重投、未换 key 或账号，旧未知账本未修改。模型、训练、solver、权重候选和科学 child 均为 0。旧 Adam1000 v2 继续保持未运行。只允许随后沿同一身份进行正常只读对账；此公开目录不含注册表、账号配置、端点、kernel/session 或 opaque 文件版本。完整原始控制器及阶段回执另行 Library 保全，其逐字 pins 见 RAW_EVIDENCE_PINS.json。
