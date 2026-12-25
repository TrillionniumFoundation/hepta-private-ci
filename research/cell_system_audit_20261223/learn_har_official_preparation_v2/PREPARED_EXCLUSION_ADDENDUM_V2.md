# Metadata evidence V2 的完整排除目录

原 curator 数据执行与数值输出完全不变，仍为 job 1a2a53c6ead-d253-1698c 的一次12.15秒执行。

原 CURATOR_RESULT.outputs 只列 deliver() 的12个输出；另有 NORMALIZER、CURATOR_RESULT、BEGIN 以及6个 curator/original/ 下的原文复制。元数据组装器第一次误将 outputs+normalizer+result 当成完整目录，14项/4,257,985 B 与真实4,315,696 B不符，完整性检查在写出索引前拒绝。该收档端检查失败保存于 PREPARED_INDEX_ASSEMBLY_ATTEMPT1.json，不是数据执行失败或模型失败。

PREPARED_COMPLETE_INDEX_V1.json 现在列全21项，合计4,315,696 B。新增6个原文复制身份来自原 curator 的 confirmed_member_reads 及 source-pinned load_metadata() 对同一raw字节的直接 put；为维护盲法，collector没有再次打开其raw labels，也未打开 sealed E payload。BEGIN身份由只读file_info独立取得。所有21个路径和大小另由目录与stat核对。

V1 metadata包327333 B原样保留，不覆盖其69-member失败嵌套包或18-member V2源码包。新的V2 metadata包补入内层BEGIN、完整21项保留索引和此补记；MANIFEST的排除表按完整索引产生，包含所有未打入元数据包的原文件。原61,005,872 B ZIP仍只给原身份，不进入Git metadata包。此补记不授权任何模型执行或E评估。

未对任何学习方法、分区、normalizer、分母或数据样本作修改；本次仅收档与读取已有元数据。

原 HAR_DATA_PREPARATION_RESULT_ZH.md 最后一段将 CURATOR_V2_DELIVERY.json 称作“完整文件清单”不够准确：它列原 deliver() 的12个输出，另列normalizer和两份结果身份，未枚举整个21文件prepared目录。本补记以 PREPARED_COMPLETE_INDEX_V1.json 为完整目录依据；原说明与回执保留，不改写原件。
