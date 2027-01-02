# Schur batch-commit：Root专用源码物化与元数据计划

本附件只运输不可变源码，不运行优化器、数学病例、模型或原生目标。
源freeze 022e36a44b095a1e5438fdef3a4f0ab0a960f81fd07208cbfe5e1b14a9545d06 保持原字；
科学准入模板均false。Root是唯一远端调度者。

## 文件和固定身份

source tree 54773a60b105431d69786a062bcbdbbd5382abef 共68件、502728字节，
67件由SOURCE_FREEZE绑定。SOURCE_PACKAGE.zip恰68件，不含额外两交付清单；
ZIP_STORED、regular0600、完整CRC/SHA，511494字节、
701079a22714bcccd0eb89336f9bb3f6e9cfcbb5d7a93413dd51fc0c379f6eca。
单帧zlib144112字节、9dc976fd6b13713db4d3c2136d0f72ddf97f5fe3d616170910252136f3b2058b。
压缩帧只含代码、文档、合成I/O测试，无TRAIN数组。

原TRAIN仍引用上游Schur private_inputs/ORIGINAL_STAGE_A.zip，
748086字节、6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e。
stager只读完整字节并原字复制，不解码数据成员。
Python名义及解析路径是同一复制式3.12.3解释器；timeout使用已绑定
/usr/lib/cargo/bin/coreutils/timeout，不替换为/usr/bin符号链接。
具体bytes/SHA见TRANSPORT_IDENTITIES。历史描述符只作本次预期，不冒新观察。

## 一次源码物化

Root完整审读后使用STAGE_REQUEST.json原字。H90秒/1CPU/256MiB/nice15；
脚本80秒工作门、85秒直接退出、CPU25/30。这个预算只用于字节I/O。
此前record-flush物化20秒超时，后续completion20.818秒提供留足物化时间的依据，
并不保证本次必然完成；所有科学预算保持。

任何mkdir之前核stdin、单zlib帧、ZIP、68叶、67绑定及42个Python AST，
其中34活动、2测试/metadata、6历史。只parse，不执行这些模块。
随后流式核Python/timeout/原TRAIN，要求新BASE不存在；
dir_fd/O_NOFOLLOW/O_EXCL、完整写回与fsync、末尾文件集合全核。
原输入前后SHA/stat相同。80文件/4MiB物化上限，失败前缀全保留。

创建package68件、delivery_inputs_once的SOURCE_PACKAGE.zip及原TRAIN，
以及stage_control原请求/意图/结果；不预建private_inputs/artifacts。
失败不自动重试、覆盖或接纳残留；Root保留外层与完整前缀另行判断。
结果文件存在不能替代真实exit0/full/durable终态。

## 新metadata

stage真实exit0且全SHA通过后使用METADATA_REQUEST。原entry接口不改：
20秒CPython alarm、CPU10/12、GNU30秒+1秒清理、H35秒。
只加载控制/runtime，科学模块/目标函数0，前后源/runtime全比较。
METADATA_EXPECTED是预期门，不是实际回执；已知Python hash不是完整库资格。

Root从新metadata原stable_identity/observed_file_manifest生成新RUNTIME_EXPECTED，
qualified_by_root才可为true。禁止复用旧Schur实际runtime admission。

## 准入及配置顺序

1. Root审核独立源码审查与实际metadata，生成最终review/admission。
2. 先冻结ROOT_EXTERNAL_REQUEST原字。它是timeout资源身份绑定文档，
   不是已调用的H tool carrier；其SHA进入admission/config。
3. Root将实际runtime/review/admission/envelope四件create-only放delivery_inputs_once。
4. 原prepare_local逐字继承，在Root已绑定许可和SHA后，create-only形成五私有输入、
   EXECUTION_CONFIG及原外层文档，并调用原bind完整验证。
5. 取得configSHA后填入真正H science argv，单独保存实际请求/工具载体，
   不将config/request互相自哈希。

模板中的null/占位符都不是有效准入，不能原样dispatch科学。
source ZIP在原control.verify_source_package中再次逐叶全核。

## 科学范围及回收

12参数、379行、128 backward/projection、每QP64轮、两臂各240秒不变；
worker515/525秒、CPU480/488、AS512MiB；owner540/570秒；
GNU600秒+1秒清理；20MiB/480文件原门不改。
H610模板只为外层运输/收尾包络，不能延长任何entry/owner/worker门。
新checkpoint/观察均计原证据预算，不承诺提速或128步完成。

保全stage/metadata/prepare/science真实stdout/stderr/请求/终态；
全staged尾部、最后returned commit frontier、所有marker/token/journal必须回收，
不能仅取RESULT/成功ZIP。旧56/128保留INCOMPLETE_NOT_COMPARABLE语义。
无旧任务重跑、profile修改、Git ref更新或生产采用。
