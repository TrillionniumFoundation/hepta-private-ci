# HIA r3 原 run 完整字节归档

固定已完成的 run_v1：436 件、7,822,083 B；原 RESULT/MANIFEST、27 件源冻结、实际 source publication 以及34项直接输入逐字身份绑定。仅读取普通文件和 JSON 库存；不解科学数组、不调用任何模型、HIA、Native、求解器或 Git。

唯一新 owned archive_v1，保留全部失败与 partial；不重试。使用固定 Python3.14.4，H300s、协作290s、256MiB、CPU100%，archive_v1 全部输出≤32MiB。原目录不写。ZIP 固定排序/时间/普通文件 mode，deflate9；436成员全部解压对原字节，所有196608B分片重新组合逐字等于完整ZIP。归档前后核 run 全集合及 source/输入全 pin 和解释器；结果不是重新测试。

H原始222B stdout/173B stderr 由正常只读 status/read 取得，分别保留；不将外层 stderr 混称 run 内0B child stderr，不把两流加入436成员。公共投影只保留必要H终态字段，不含launch_nonce。完整ZIP留ROG，Git仅发布分片、原manifest/result和字节验证原件。
