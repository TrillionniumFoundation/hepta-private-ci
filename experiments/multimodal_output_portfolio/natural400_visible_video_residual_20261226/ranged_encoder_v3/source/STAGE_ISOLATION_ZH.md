# Range encoder V3：显式接入 DNS-v3 和 model-resume-v3

本修订只改变来源准入与公开检查，保留 V1、V2、V2r2 全部原件。原 12 个继承 Python、39 包锁、10 个 Transformers 源锁、15 模型资产表、16 行顺序、processor/model/pooling 各64次和 language/vision/audio 64/32/16 均逐字或逐字段不变。当前仍是 source-only，静态准备另存；不声称已取得全部16窗口或完整模型。

## 固定来源与实际成功门

第0窗口仍为已发布的 saved-admission-v2；其最初 Range 作业 FAILED 不重标。第1..15窗口绑定实际 published commit 2b317f35dcaf48b5c85749ab0bda37f0338d1ac7、source MF c36ab08aa3a11c1f9751ec9f7b220ea3060e5c8ff040fd5bc2cf88257c4b9d22，根目录为 ndu-remaining-range-windows-29c21622-20261226-v3，15个 first_window_NN_v3 与其实际 EXECUTION_PLAN 原字逐项核对。

新增公开 DNS_CLASSIFICATION 原件准入。index1 必须是三项完整正常返回、三项返回保全、三项断言通过且0网络/codec；index2..15必须明确 NOT_RUN_OTHER_INDEX/0调用。独立 producer READBACK 中原报告、CHILD_RESULT 中 actual 及调用数必须一致。此 encoder 不执行任何 DNS fixture，不调用私有 producer validator，不把纯例当新窗口成功。

每窗口仍要求正常 exit0、两流完整/durable、所有 source 成员一致、内外无失败、root已经核完整原ZIP及private commitment，并且公开payload属于该原档。本 consumer 只开公开控制、公开64payload和模型/环境资产，不开任何private目标或annotation。imported/new byte conservation、原失败独立付费与完整成员门全部保留。

模型只接原 job 1a2b3c42b4b-d253-33030 的成功控制：published commit fbb45c396c3575fd10f9e44608cf58a3dd79fb80/source33aaa27262e62b103d2034b46c8824c2f401c9e5dd7e8466d2ef54b507206e8c。必须完整15资产成功、477237522旧前缀和808976384前次有据已返字节、新239565963字节与117新窗口、483完整模型窗均一致。所有资产在实际encoder前后仍由原loader重哈希。下载运行中或部分进度绝不替代该门。

## 输出格式与旧科学

source/plan/publication/input schema 新版v3；RESULT、RECEIPT、公开cohort原v2字段结构保持以便已审后续consumer接入。新的 preparation_identity.new_profile 明写v3，完整 source和所有实际 predecessor pins 均由root绑定，格式兼容不等于冒称原 prepare 或旧 encoder 执行成功。

原39包/10源码/Python V4环境门不变。保留 eager CPU F32、原处理参数、masked mean pooling、L2 unit、每模态raw/unit两条768词。257原始返回完整保全与只读展开，最后完整ZIP SHA/CRC/EOF及normal终态共同决定成功。

## 阶段隔离

编码入口没有target_root、reward、scorer、训练或owner修改参数。公开participant/group/publisher split只从固定SELECTED_METADATA补齐。所有64公开payload逐字复制而非重解码。后续只有完整48 bundles/192硬payload生成、返回保全、关闭及独立读回通过后，另一个已经评审的profile才允许首次打开private TARGET_RETURN与64target payload。旧fresh_score.release_targets不套用新Range manifest。

## 预算与纯例

全部计算/内存/输出/归档预算仍与V2r2相同：1200s work/CPU、8GiB memory、2GiB return-frame、1470s normal、3GiB archive、8GiB free，工程门不保证完成。最多32MiB公开控制和128MiB公开payload读取；本次额外15个小DNS原报告也计入原32MiB，不扩限。

15个纯metadata源例仅验证本次准入差分（5正常/10拒绝）；没有执行、不是encoder自动入口，不增加64 forward，也不作为任何producer成功证据。原source-only版本及实际static记录完整保留。任何失败保留已经返回的前缀，不换key重跑。
