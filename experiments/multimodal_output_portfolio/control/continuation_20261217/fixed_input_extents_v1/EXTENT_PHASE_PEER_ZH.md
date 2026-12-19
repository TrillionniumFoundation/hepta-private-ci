# 单个 8 MiB extent 阶段独立静态审阅

结论：PASS_STATIC_FOR_ROOT_BOUND_SINGLE_PHASE。未发现本次固定输入、单阶段生命周期或 HTTP 验收的静态阻断。
本结论不表示 prefix 任务已真实成功，也不批准缺少实际 receipt SHA 的模板；正常 H 终态与唯一派发仍由 ROOT 核实。
没有候选执行、AST/import、网络传输、模型、训练、H 操作或 ref 修改。

## 1. 最终身份与实际范围

| 原件 | Git blob | 阅读范围 |
|---|---|---|
| transfer_phase.py | c34e5632a15202da95986d1bd7819b5e8caa1271 | 全文 374 行 / 19,194 B |
| 契约 | 7d346e4d28a8971e13e046ae3a59ce1cc44544d6 | 全文 54 行 / 4,581 B |
| 不可派发 request 模板 | 8901927bc6f1a19bb8488de69ba6107f49b1b68d | 全部控制字段及内嵌 plan 数据 |
| create-only payload | 70b14f6ee1259cfc6c98fa0c7e86141cd08fae9c | path/command/content；与候选原字精确相同 |
| 冻结 helper | fab5d10da45bc458e50031f3ff1cdae2b91c3bee | 五个被调用函数、顶层定义及 main guard；不重复旧 prefix 实验验收 |
| 原计划 | 8e79b282d38ca272c06632b23b1fc5e020213cd4 | 210,097 B 全字身份及全 31/10/306/20 映射独立核对 |

候选 SHA256 ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec。
内嵌 plan SHA256 652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92；独立 Git blob 重算匹配原针。

## 2. 输入与定义依赖

helper 同一 raw 先核 14,150 B、SHA、普通非 symlink 单链接文件和前后 stat，才以非 __main__ 名称定义函数。
导出 check_plan/read_small/resource_state/fingerprint/identity 五函数，START/DEADLINE/TASK 重绑本阶段、OUT=None、CREATED=false。
实际调用不进入旧 main/save/verify_prefix，也不向 verify_01 写入；不是未经身份核对就 import 可变源码。
prefix receipt 核原字 SHA、成功字段、helper/plan 与十条完整大小/SHA/MD5 观测。ROOT 仍须收齐 H 成功终态和原日志；业务 receipt 本身不认证控制平面。
模板 phase、receipt SHA、idempotency key 尚未绑定，dispatchable=false 与程序参数拒绝一致。
独立数据检查确认每个 object 的 index/id/URL/collection、连续区间、前缀起点、全长，以及 phase 唯一成员和必需 HEAD 集合；未执行候选 check_plan。

## 3. HTTP 与持久块

模型大对象 HEAD 要求 200、精确全长、identity、无 Transfer-Encoding/Content-Range、单个强 ETag；权重另核冻结 ETag。
模型 range 从当次最终 URL 请求；query 仅留内存，记录只含公开 host/path/query-present，异常不输出签名 URL。
段要求 206、精确起止/总长/Content-Length、同强 ETag 和 identity；没有 200 回退。EPIC 仅原 host/URL、禁止 redirect，另核 Last-Modified。
13 个预列小完整模型对象独立 full_get，200 全长再核原 Git/LFS；不是 range 失败后的替代请求。
模型逻辑请求至多四次普通 redirect；无应用层 retry、路由/凭据切换或自动下一 phase。HTTP ETag 不是 publisher 分段签名。
新 phase_XX 目录在 HTTP 前独占创建，已存在就拒绝。只有成功 os.write 的 n 字节计入 written_prefix_hash，response_read_bytes 分开。
完整块 fsync/size 后 rename，立即更新 retained_path，再 chmod、独立全盘 SHA/stat；chmod 失败不误报旧 partial。
单项失败不清除其他块，已选任务仍在原分母。未完整读盘的 partial_identity_verified=false，失败 JSON/实际路径不升级成成功。
每段 observed SHA/Git 只标识该段；完整 LFS、publisher MD5 和最终 SHA 仍待独立 assembly。

## 4. 资源、输出和剩余门

每次只选一个既定 phase，最多 16 段、128 MiB、两网络线程；306 段/20 phase 的计划没有被自动串行执行。
正常请求仍为 900 秒 / 1 GiB / CPU100 / nice5。helper 实查 cgroup 1 GiB/1 CPU、成员不变及完整权重 FSIZE 可容 1,488,915,288 B，不修改 rlimit。
840 秒是共享 checkpoint，不会瞬时打断 DNS、阻塞 IO、fsync 或 thread join；真实 H900 硬终态须独立接收。
磁盘余量只作观测，不是预留。metadata 每项≤256 KiB、写前累计≤1 MiB，receipt≤256 KiB；边界失败或硬取消可能缺最终 JSON，不能猜成功。
段记录先独立保存，再把该原记录 bytes/SHA/Git 加入总回执，不存在自摘要循环。发布失败转 complete=false，evidence 只列成功写出的元数据。
最终再核 source/helper/prefix receipt 原字；CPU/maxrss/elapsed 是本进程观测窗口，不是未来预报。
本阶段不重读旧十个 prefix 内容来主张持续不变；assembler 必须重核所有 prefix、段、跨 phase ETag 和完整对象。
full_model_verified/all_epic16_verified/encoder_accepted 保持 false，没有模型、codec、RNG 或科学执行。
