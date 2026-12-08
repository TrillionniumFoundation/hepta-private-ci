# L3e2：新 learned research profile 的封闭 FinalUse issuer

PRETEST。仅本地源码与签后归档失败回归，未执行编译、测试、初始化、随机抽样、模型或程序。依赖 L3e1 的不可外构造 action；旧 fixed、prospective、qualified 入口不改。

新 issuer 只能由同一实际 research namespace 接收已 ACK 的精确 action。它检查实际 learning writer／Decision ACK／active binding／Generator 原签名窗口，并将完整新 FinalUse binding、原 Decision 事件、独立随机 issuer 公钥、两目录及原期限交原 namespace root 签名。新私有目录 create-only；原 retained FD/root fence、独立 authority frontier、epoch 1 都由实际 owner 创建，不借用生产主体。

`issue_once(self)` 消耗不可 Clone 的 issuer。INTENT 落盘后才读取一次有界 32B FinalUse nonce；它是防重放许可 nonce，不是第二个行为抽样字。原部分字节／次数／错误均保存，不补读下一操作。Grant 窗口为当前真实时钟加原 60s 上限，再与原 action 的 ModelUse、Generator、新 session、namespace 和全部祖先期限取最小值；从不延长任何原期限。

实际 key.sign 返回后，完整 SignedFinalUseGrant 立即进入捕获对象。GRANT 写入、namespace／Decision／authority 复验及 RETURN 归档各自失败都留在原对象旁；`original_signed_grant` 仍能取回历史值。`checked_original` 不是当前执行权限。下一阶段必须重新进入真实 Memory／Dataset／Artifact／ModelUse，再 claim 和短 FinalUse dispatch；本阶段没有 claim 或启动程序，也未把校准、收益或采用置为通过。

新增一个实际 OS key、实际签名及 create-only 文件冲突回归，验证签名原件不会被归档错误吞掉。它只是签名保存机制夹具，没有伪造 live source 正例。正式闭环测试由父线统一冻结并执行。
