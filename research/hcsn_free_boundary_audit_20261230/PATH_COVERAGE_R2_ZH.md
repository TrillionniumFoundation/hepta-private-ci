# R2 路径覆盖快照

冻结提交：63013c416ce53a464de2d071e6891b1d03b87e1d。
根树：bebde1ceb39e03e0af538c1310b0cf18655c7f54。

全仓36,066个tracked blob，tools/hcsn内1,959个blob、120个含文件的模块。
原首轮6d341283fb8c4eda5b147f77b4c8fb09c7e305ef清单为34,709个文件。
此差值包含仓库并行研究，不能全部归因于本支线。

完整清单为TRACKED_BLOBS_63013c.tsv.gz，每行含Git blob SHA、字节数和路径。
PATH_COVERAGE_R2.json保存各根目录计数、扩展名、HCSN模块和259个成功子树读取。
各递归子树返回truncated=false；根与research顶层无未处理的contents类型。
数据不包含文件内容，不表示全部36,066文件已经逐行审阅。

完整根树响应两次被连接器关闭；独立只读ROG读取也以ConnectionResetError结束，
未取得完整结果。随后按固定SHA分解读取子树才补齐清单。
失败读取不计为科学实验、不增加模型训练时长。

当前已验证的数学、代码、运行和局限，分别以各单位固定提交的原始结果为准。
新增提交晚于此快照时，应另记录其源码身份，不能改写本清单的冻结日期与内容。
