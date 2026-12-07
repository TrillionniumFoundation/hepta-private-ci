# 完整交付布局

本目录的 README、原始源码、独立审查与成本表是本地冻结提交 1d2f43f8598d428834796c12ad3392720138a469 的逐字节副本。完整的476个 manifest 成员及 MANIFEST.json 保存在 [EVIDENCE.tar.xz](EVIDENCE.tar.xz)，共477个 tar 成员；不以少量平铺摘要替代原日志。

归档 3723800 bytes，SHA256 22dcd6b1b410f6766c106a1ef43ae2ea91da396322929f5131f2a978fee63e39。原 MANIFEST.json SHA256 42a1892c1d5dbb14564932e91ff538307a3f3741ecc026be568022d573385526。发布时额外比较 Git blob identity，上传对象与本地归档均为 e6dff0f8a73ff7cf4dc470b4e5a634efd613bce2。

在空目录解包：

```bash
tar -xJf EVIDENCE.tar.xz
```

原路径从 qualification/decentralized_learning_20261206/sparse_memory_circuit_20261207 开始，包括 frozen source、train/valid/fresh、全部候选、预测、packet canary、完整stdout/stderr、阶段closure、真实数值警告复核和独立理论审查。manifest记录每个实际文件的字节数和SHA；其中记录的本地Git提交身份与远端报告提交不同，不把发布元数据变化说成重新实验。

原生版本另有固定协议、现有CellHead SUM-ridge和独立数据，不能将其计时直接与此NumPy实验作等价性能比较。当前原目录不改变。
