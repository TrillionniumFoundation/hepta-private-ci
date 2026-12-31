# 登记控制到原 joint/live 的实际消费接口

四个模块均为 SOURCE_ONLY，尚未 AST、import 或运行。完整来源和调用合同见 COMPLETE_SOURCE_PACKET.json 与 CONTROL_CONSUMPTION_CONTRACT_ZH.md。

登记控制只支持 STOP、FixedMask 和原共享 gate allocation。固定 lookup 不是新训练的神经 selector；真实输出混合须使用独立端口与重新评价后的目标。

同一费用账在原 setup backup 中一次计入 selector/replanning reserve。实际 live 路径逐节点核对已保存 prefix、同事件 mask 费用和 sampler words，并保存失败前缀。

不要将本目录直接塞入旧 R381 的 exact-source 入口。后继应固定独立目录、完整原33源和 joint29源、4份新模块、既有 private inputs 与正常运行环境；旧 source freeze 保持原字。

原始新源全包 Git blob：44163f3f50fec74a704fc2ed8bcbf58e96bd77d6。
根 source/dependency 接合49项已通过；这些是来源与静态接口检查，不是运行成绩。

环境恢复后才能完成实际 import、live 与计值资格。当前不重派未知 Colab 请求，也不继承旧数值带。
