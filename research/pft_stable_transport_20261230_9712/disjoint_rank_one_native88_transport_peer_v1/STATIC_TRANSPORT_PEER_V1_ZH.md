# 十二个独立 patch 的 Colab transport：独立静态审阅

结论：本报告绑定的模板、最终入口、正常请求和stage路径未发现必修缺陷。Root决定唯一正常资源链；这不是模型、gate或Colab执行通过。

## 阅读范围

完整读27811B模板816188a1e346606527becaca435e91128681150a、3346B三请求b02cdfd54241d04ea8e32d5090a06ae9095ae88d、1046B stage4bfb6a308d3e2f780678a4d0dfbf92f3e2979f8b。独立核最终入口bbf4440ac5e5c5f8b45a8607d642fde6b7970f94的全部模板对应与嵌入字节；另读完整科学PROTOCOL/软件锁/freeze及outer的scan、main、wait4、cleanup、终态、receipt和inputs对应接口。没有把这些范围冒称重新逐行审完科学driver的全部数值逻辑；该16源R1已由Root/另一peer审阅。

## 字节核验

最终入口237011B，SHA4d78674201dfa90afcfc482e2ed685b450eabe242de0d888620046b070c37ba0，低于正常262144B门。470行相对模板仅第30行ZIP_PIN、第45行PAYLOAD变化。独立base85算法解209140字符得到167312B ZIP，SHAcbe8de1d19ba8b8345213957bcaea2e121770b7a787fab5ded307885405fdcc7。

16个STORED成员全部local/central、边界、CRC、文件类型/路径、UTF8、大小/SHA吻合；原source总165266B。再读取R1 tree d5278511c91e0349eec79582ad37341433c20c0d的外部freeze c5a5a06f672033b079e231e9b813d166e0d69966，确认与ZIP内2289B freeze逐字相同，SHA3c4dbda3640d6d5d56f39fd243a32b5793e6fc197f524feda3df8e09d01aec46。stage/plan入口pin相同。

原模板044edd439a509aa2f977e72fb98723e50268837d的逐行diff另存。改动只在namespace、固定pin、12资产及相应计数；普通下载/监督/归档算法未替换。最终入口不存在早先JS replacement特殊字符展开问题。

如实保留一次审阅脚本错误：全部ZIP local/central/CRC/UTF8检查后，我把freeze.files对象误当iterable pairs，TypeError；随后按dict补完全部16身份。未改生产源码，没有科学执行。

## 正常运输与因果scope

同request pft971240-disjoint-rankone-native88-colab-v1，Colab/CPU/600s，原public-ml-600s-work1g-art32m-v1；只有plan带--json，execute/collect没有。create-only stage后核完整文件身份/版本，known plan成功后execute，同身份收终态/cloud_stopped/collect/release；unknown只观察原请求，不新建key/重派。

12资产合计59662304B，与科学protocol一致。factor6528B、12patch18432B、旧JSON/NPZ和checkpoint各自固定大小/SHA。HTTPS固定Git域不跟redirect；model限定HF域、最多4次redirect。一次流读/写/fsync、大小/SHA后完整file rehash，30s总deadline在返回及import后再核，无retry/range/install。

transport只生成路径manifest并同PID调用原outer.main一次；不新增向router传目标/答案/旧golden的通道。当前protocol明确teacher/free仅以旧hidden及50301未编辑logit作参照，新三行验实际margin；64已曝光前缀仍是development protection，完整parent作全词表参照。旧shared W1成功不转移到新12patch。运输通过不单独证明这些科学性质。

## child、成本、保全

隔离bootstrap是同PID execv；唯一科学child由原Popen创建，start_new_session。wait4后再次核480s截止；finally旧cleanup有界reap。Popen attempted但无handle保留UNKNOWN/CPU与RSS null，不推定零执行。

准备30s、parent550s、child480wall/450soft460hardCPU、cleanup5s、pack10s、发布前整体<595s，normal600s不变。transport/native parent同PID，自身阶段CPU重叠；只有wait4 child独立。内部cutoff不含最终receipt序列化/输出/provider成本，不能把各段累加成完整费用。

原negative科学结果正常保留，scientific_gates_passed与completed分别报告。outer只有完整scan/hash后inventory_complete，缺失/超限/失败不提升为成功。pack保留owned白名单内现存原件，缺件不补造，partial范围保留；fetched assets不重复塞结果ZIP。

archive26MiB+OP512KiB=27787264B<33554432B。native≤24MiB，加sourceZIP/准备/manifest及8192B ZIP开销余量；至多20成员，完整当前白名单18。OP文件失败仍尝试完整stdout，stdout失败返回1。真实终态、EOF、产物和release须由Root后续收齐。

## 未发生的工作

0 H调用、0HTTP资产下载、0Python import/compile/执行、0NPZ数值解码、0模型、0gate query、0Core/VM、0旧suite、0commit/ref。base85/ZIP/CRC/SHA仅为固定执行源码元数据。无新增资格或修改要求。
