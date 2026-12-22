# C7.3 最终组合实现的独立核对

实际正常 Agentd 门槛在测试树 `78df3b5822e940f13915b94207893fc962990307` 上完成 **102 PASS**，另有 4 个默认忽略的 helper。root 独立逐项核对日志与原生 JUnit 的全部 102 个用例名称，七项 C7.3 与六项 C7B 新用例均在同一次完整运行中通过。没有拼接先前被取消的 C7B 运行。

最终源码 whole tree 为 `ce11cfc0fa46c9d997969c9e2a14ae081cfb6aa1`，codex tree 为 `586a6dcace5e36fe877adb8c8a649fb1c49b9364`。root 重新读取全部 13,645 个实际源码路径、216,411,840 字节，核对 mode、长度、SHA256 和 Git blob 身份，并从四份独立源清单重构各自的 whole/code tree。最终与当前已发布 C6 代码的直接差异为 21 个文件。

测试之后只保留十个标准格式化变更。root 使用原 Rust 1.96.0 的 rustfmt、原配置和每份测试时输入，在独立目录逐文件重现格式化结果；十份结果都与最终交付字节完全相同。scoped fix 对无关 compaction 模块的两处闭包改写已经恢复；该文件的原测试、C6 基线与最终字节一致。

四份直接安装补丁分别从 C6、C7.1a、C7B+C7.2 合成基线以及测试原字出发。root 在自己的 Git index/object database 重新执行 apply-check、apply、write-tree，四份都精确得到同一最终 whole tree；没有修改作者源目录或 publisher。235 个交付文件与归档所有普通成员逐字一致，原报告的相对链接均有效。

实际门槛 job 为 `1a29d360915-d253-95e2`，fix 为 `1a29d4b56d8-d253-97d6`，fmt 为 `1a29d529997-d253-9866`。root 直接读取三项 durable exit 记录，均 exit 0、未取消、未超时。门槛 command wall 950.021557875 秒包含编译和测试，Nextest 部分为 136.233 秒；这不是训练性能比较。原生 JUnit SHA256 为 `9069ed5a9e21483ad96c6bad2ce404d0517b512f41bb7d394c74eb3885f7de08`，UUID 为 `48b2816a-4b43-4801-820f-0d5f2fffbae9`。

独立检查脚本为 [check_c7c_final_v1.py](check_c7c_final_v1.py)，完整结果为 [ROOT_C7C_FINAL_REVIEW.json](ROOT_C7C_FINAL_REVIEW.json)。实际 root 检查 job `1a29d6d5f97-d253-9b4f` exit 0，wall 2.554623 秒；没有重跑功能测试或训练。

本次终点是实际 g3 运行期间可后台求解、重新核验和回收的 g4 数值候选。g1 固定正则锚点、g3 实际前驱、累计样本和当前授权分别绑定。发布、采用与冷恢复由后续切片独立实现和验证，不能从本次 102 PASS 推得其资格。
