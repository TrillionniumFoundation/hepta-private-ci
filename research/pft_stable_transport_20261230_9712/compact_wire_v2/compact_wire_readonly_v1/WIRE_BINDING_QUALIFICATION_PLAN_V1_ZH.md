# 新 wire 只读封装的最小合成资格 V1

本轮只验证新封装的来源/失败路径与固定操作编排。旧 codec 的 14 项和 ledger
的 10 项数学资格不重跑，不导入旧测试。真实 sealed 私有消息读取为 0；
NPZ/候选/forward/优化/网络实验均为 0。profile 制备只读 7 份封存公共 metadata，
并有另记的 1 次 metadata contract preflight，不构成 wire actual。

冻结后唯一执行 1 个 qualification test 子进程。它包含下列 16 个命名控制：
1. 纯合成 metadata 与 sealed-document 契约成功；
2. SHA 错误在私有文档读取前拒绝；
3. seal、operator 终态、Context、原 geometry 身份拒绝；
4. 重发/whole-batch 撤销/封存状态错配拒绝；
5. .NPZ 路径在 open 前拒绝；
6. 同路径 aliases 只读一次且冲突身份拒绝；
7. symlink 输入拒绝；
8. 来源通过但 experiment 为 mock 的完整前后绑定；
9. 第二个 mock API 中途抛错时保留 attempted/completed/work/cost；
10. experiment 后两个合成 source 文件丢失均进入最终错误表；
11. 已存在文件与运行目录均不覆盖；
12. 全 mock 固定 5 encode / 5 decode / 12 apply 编排与 13 比较；
13. actual 入口拒绝 synthetic kind、不同 rows/分片/口径；
14. 真实 runner CLI 拒绝错误 freeze；
15. 真实 runner CLI 拒绝 synthetic profile；
16. 真实 operator CLI 在错误 freeze 下不启动其子进程。

控制 12 的转换、Fraction/core、账本 API 均被显式 mock，其 packet 不是真实
codec 性能样本；这里只资格新 orchestration 的调用次数、缓存、比较和输出路径。
16 项中 3 次实际 CLI 都是预期失败；它们是该唯一 qualification 子进程的后代。
原核心测试不执行，也不能把 mock 5/5/12 加到未来实际 codec/ledger 计数。

sources 在 qualification 前后逐路径 SHA/bytes 相等，freeze 原字节不变。
每个 case 保存 wall/self CPU，后代 CLI 成本保留，顶层 wait4 给整个子树的
CPU/wall/peak RSS。独立测量口径不重复相加。错误保留为结果，不自动重跑；
需要修复时须保留原失败与新最小补项的独立身份，不抹去历史。

资源沿唯一 child 的 512 MiB/1 CPU/nice+15/180 s/单文件 8 MiB 限制。
资格 output 只能在新目录 exclusive 创建。实际 source/input/context freeze
只在本轮 16 项通过后另行生成，根代理完成全文 review 后才执行一次实际 wire。
