# CPU 六前向公开交付边界

发布目标 `TrillionniumFoundation/hepta-private-ci` 的实际 repository visibility 为 public；名字中的 private 不提供访问控制。本次采用显式逐文件白名单，不递归上传目录。

允许的内容是本轮生成的执行/校验代码、已审差异、协议和审批身份、固定公开依赖锁、实际数值环境、计数、通道哈希与差异汇总、durable 终态/日志、私有包的 SHA 索引。协议内只保留私有输入的路径、大小及 SHA；没有原 token、marker、权重 word 或激活数组。科学 RESULT 逐通道仅存 shape、长度、SHA、有限性和重复/历史差异统计。

以下原件仅保存在本地和 ROG 私有复现包：原始 INPUT_PACK/INPUT_PLAN、candidate/adapter、原完整 SOURCE_PACK、科学原始 ZIP、全部 F32 通道、含私有 payload 的 stage 请求/压缩串，以及承载这些原字的 binary-read 原响应。未将原 laya/laya_cell 源码目录公开复制；其原字与来源身份随私有源包保持，公开只给生成的封套及最小 CPU 差异。

公开科学 request 本身只有已公开 runner 源和协议路径，不内嵌数据。公开 stage 请求明确省略 stdin；完整请求另以 SHA 绑定并保留在私有包中，不把省略版称完整请求。没有公开 signed-transfer URL、认证 token、cookie、账号凭据或私有上传 body。

PUBLICATION_INDEX.json 固定每个白名单文件的 byte count、SHA256、Git blob SHA 和源码/文档行数。每个 Git commit 新增源码/文档/差异少于 500 行；JSON 元数据单独分批。最终固定 commit 的每个文件必须完整字节读回相等。此发布过程不运行模型、训练器、原模块、DP 或资格夹具。

本地保存数据核验器遇 ENOSPC 的 exit 1 保留为失败；Root 另一次已完成的完整科学 ZIP 字节核验是独立证据。公开统计不将 CPU 重复一致解释为旧 ROCm 一致、模型质量提升或生产采纳。
