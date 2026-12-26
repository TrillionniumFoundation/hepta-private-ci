# Probe CLI 明确修订 v2：保留原解析失败

原三正常 native 上传与逐字回读、唯一 plan 全部成功。原 execute controller 1a29512b294-d253-abe 真正 failed/exit2，stdout0、stderr259，完整提示 unrecognized arguments: --json。这是准备者对普通 CLI 读错，不是私有输入云端故障。原记录、原请求和 v1 源保持不变。

固定普通 parser 只在 evaluate/plan 注册 --json，execute/inspect/collect 始终输出 JSON 但没有这个 flag。原 main 先 parse_args 再构造 Router；因此从完整原异常和固定源可判断这次 controller 在调度器入口之前结束。尚未读原正常 request 的后状态，不能单凭这条 source inference 改写 ledger。

修订只删除三个未正确进入业务入口的命令中的 --json；request_id、已上传文件、源码/manifest/private archive、账户、profile、provider、当前 registered release 全不变。没有新 plan、allocate 指令或新业务 key。由于 h 的同 controller idempotency key 不允许不同 argv，新增明确命名的 -cli-v2 controller key，完整保留旧失败，绝不把两次物理 controller 调用写成一次。

待根审阅准入后，先运行一个正常只读 inspect（-cli-preflight-v2），必须实际确认原 request 仍 PLANNED、effects/receipts 无 dispatch、相同 account/source/contract；若非如此立即停并对账。只有它证明原业务尚未执行，才允许运行新的无 --json execute 一次。其后同原业务 request 的正常 inspect/collect，不创建新科学任务、不重投旧 unknown。任何未知或拒绝均保留，不再自发修订重试。

此补包只有原失败、原 v1 全 pins、完整固定 parser/main、四具体新请求和协议。云端入口/模型/训练/solver/DP 仍为0；当前没有执行四个修订请求。正式 cloud profile、全部成功条件和原阶段链要求沿用 v1。
