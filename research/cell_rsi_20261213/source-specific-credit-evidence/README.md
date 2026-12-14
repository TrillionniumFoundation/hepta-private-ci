# 旧证据算术复算

这里的脚本只读取旧 JSON、校验摘要并重新计算既有数组的算术，不拟合权重、不执行候选程序，也不生成科学确认数据。

按 ../SOURCE_SPECIFIC_CREDIT_FAILURE_MANIFEST.json 内的固定提交 URL 取得原 EVIDENCE.tar.gz 与 SOURCE_CAPSULE.tar.gz，先核对其中列出的完整 SHA-256。将成员按原路径展开，不使用 strip-components：

- EVIDENCE.tar.gz 的根成员放入本目录 retained/，包括 PAIRS.json、RESULT.json、MANIFEST.json、SOURCE.json 与各臂目录。
- SOURCE_CAPSULE.tar.gz 的 experiments/、scripts/ 等成员放入本目录 capsule/。
- 若工具将原 MANIFEST.json 外置，放回 retained/MANIFEST.json；它是原 masked-credit-v1 清单，不是本轮 SOURCE_SPECIFIC_CREDIT_FAILURE_MANIFEST.json。

然后从任意工作目录运行本目录的 AUDIT_RETAINED_ARITHMETIC.py。脚本以自身目录寻找上述输入，并写 CASE_ARITHMETIC.json。当前交付已包含本轮保存的算术结果；无需重新训练模型。

原 archives 留在固定 Git 提交，本目录不重复收录；retained/、capsule/ 是可重建的阅读缓存。
