# CUDA 父目录观测修订：SOURCE ONLY

## 1. 固定目的与父证据
本版只补失败可观测性。原 provider ba1f 的首错为 provider_cuda_root_owned_nonwritable_directory，发生在官方参照路径的 /usr/local/lib 检查；原记录只含此前通过的 /、/usr、/usr/local，未保存实际被拒 stat。其 uid、mode 和真实拒绝分量仍未知，不能按本版合成场景回填。
原完整 72 例资格通过与真实云失败同时保留；后续只读诊断 5e92790d 的 UNKNOWN/FileNotFoundError、inventory 空列表、release FIXED_RUNTIME_NOT_FOUND 均不改写为成功执行或成功释放。

## 2. 最小生产差异
唯一生产修改是 provider_cuda_copy.py。新增 observed_directory 把本次系统调用已返回的原始 stat 九字段、精确路径、open/recheck 阶段放入现有 observation，再调用逐字不变的 directory 谓词。
read_fixed 三处目录判断改用该观测函数；返回结果、父目录比较字段、官方 whole-wheel/RECORD/逐字 ELF、canonical/no-follow、文件 owner/nlink、maps dev/inode、期限和关闭规则全部不变。loaded_closure.py 不修改。
该写入首先是失败对象内存中的记录；生产的现有 LoadedClosure 异常路径负责封存 imports.maps.rejection.json，不新声称该字段在每次 predicate 前已经 fsync。若 fstat/lstat 本身未返回，则没有可记录的实际 stat。诊断写盘失败仍属于原失败收尾范围。
每次成功返回的 identity 对象不含 directory_check，因此旧重复观测/close 比较语义不变。最后一次实际目录观察覆盖该单字段；若恰在目录谓词或目录身份比较拒绝，它就是被拒的那一次。没有增加根目录或接受任何新 hash。

## 3. 固定有限资格
旧 72 个 case 的声明顺序/期望不改。追加六个合成 reference 场景：open uid、open group-write、recheck uid、recheck group-write、recheck inode，以及 open uid 拒绝叠加 close 异常。
前四场景仍拒 root_owned_nonwritable_directory；inode 场景仍拒 directory_path_changed；最后场景保留目录原首错并附 close_errors，不把关闭尝试等同关闭成功。
每个新增 case 保留旧四项检查，另逐字段独立比较 rejected_directory_stat_saved，并要求还处于 official_reference_gate、provider 尚未访问。固定合计 78 cases / 318 checks / 5 accept / 73 reject。
真正正例字节仍为已取得的官方 wheel 2,243,632 B、SHA 7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548，固定 ELF 成员 704,288 B、SHA 96c42e418cec19054186b9429c321603cc190bf26a18104e19408117a2a817b0。fixture_bytes.py 逐字复用，只读取已保存归档，不下载、不加载 ELF。
OS、fd、映射、权限、变化和关闭异常均为显式合成输入；四个 LoadedClosure 方法仍从原固定源码抽取。此资格不等于完整加载闭包、真实 provider 目录匹配、ABI、模型或云通过。

## 4. 冻结和运行合同
九个输入角色及原 123 个 runtime 文件、固定 /usr/bin/python3.14 身份沿用父资格；新源码和计划采用新路径/新 SHA，官方包及 receipt 不复制。
QUALIFICATION_FREEZE.template.json 唯一待填值为 source_publication=null。根完成真实 Git 发布/内容回读后，填真实固定 commit，create-only 生成 transport_v1/QUALIFICATION_FREEZE.json；不把模板当完成发布。
QUALIFICATION_REQUEST.json 是待审真实请求形状，固定新 key、新 output、-I -S -B、内部 45 s、H 60 s、256 MiB、CPU 100%、输出 2 MiB。只有根授权后才执行一次；未知或失败不换 key 重跑。
输出保留 OFFICIAL_REFERENCE、完整 RESULT 含全部新增 stat、MANIFEST 与真实 H stdout/stderr/终态。最终 deadline/H exit 也须通过；早期结果内 passed 字段不是单独准入条件。
本交付只做字节检查、AST 及冻结；没有运行 qualification、helper、mock、模型、云或 HIA，也未修改原件。
