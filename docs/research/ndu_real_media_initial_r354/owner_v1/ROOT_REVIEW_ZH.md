# R354 真实媒体初态接口：Root 执行准入

已全文审阅新初态/bridge/load/regressions、三个原模型补丁、唯一 OWNER、三个资格驱动、输入与资源声明及精确 H 请求。21 部署成员逐字绑定，原 c4bc3dbbb80138ba691ae3f018024cba18ca4dc9 的 16 个科学源完全一致。新请求使用唯一新根和既有 CPU 环境，原 16 件私有输入只读并在执行前后校验。

准入固定 image、speech、text、video 四模型各默认/新初态一次，共 8 model forward、4 initializer forward；image/speech 各一次原 NDU forward/backward，共 2 次反向，0 更新。实际 hooks 和全部原 trace 必须与预登记菜单一致。原全局训练、泛化收益、生产物理费用和同一语义世界的四模态条件律不在本次资格结论中。

零初始化 W=0 使默认状态保持 0.5；它在这一点对原内容的导数为零。此次必须以真实返回的 W/bias 梯度证明内容损失可进入新参数，并核原 input/body/decoder 三组梯度；不能把可训练接口等同于已经学得内容相关初态。text/video 只验证实际输出与全部状态等值，无反向或质量改善判定。

主入口保存所有已返回张量与失败部分梯度，后继清理错误不覆盖首错。Tensor 原件包含私有输入/模型/梯度，完整归档按私有 Library 保存，Git 仅提交源、摘要、哈希与执行记录。该限定不隐藏科学失败，失败状态和全部检查仍应如实保留。

计算路线使用已有 ROG 解释器。此前正常 HeptaRuntime Colab 三账号均未 ready，Kaggle 三账号均 HTTP_ERROR；原回执已提交 bd685edd944427363e26808388cb6c0cbf6c6655。未接管其他运行时。资源保持 H600/科学240秒、CPU200%、2GiB，按既定失败路径唯一执行，禁止自动换 key 或重复科学运行。
