# NVIDIA audit 主机一致性修订：完整 profile 装配合同

## 1. 版本与本次范围

父源码发布为 609011acb8e059b7e3b32805cbf33d9a29859f20，父科学 freeze 为 2bd8ddacda93dec59629637b5fd2a6c602f7a02585392a5ee5660b0ee5087b77。
父 provider 16250f94-107c-4c1a-84ff-52b5fe5ca7b8 已 failed / exit 1 且 stopped；本候选不改源任务、原件或 null 计数。
本目录只保存普通源码/输入字节与 AST 检查，没有执行 fixture、Torch、模型、builder 或云作业。
source 的 21 个既有槽位中仅 import_policy.py 改变；20 个其他科学文件与全部 30 个输入逐字继承。
原科学协议各段作为历史/基础合同保留。本文件明确本次唯一功能增量，不把历史整文件 SHA 当作当前身份。

## 2. 唯一功能修复

InferencePolicy.OFFICIAL_HOSTS 精确增加 pypi.nvidia.com，仅用于已有 official-provenance 阶段。
official_wheels.py 不变：只有 nx-cugraph-cu13==26.6.0、tags={py3-none-any} 的固定完整 URL 被单独准入；其通用 HOSTS 不增加 NVIDIA 域。
该 URL 是 https://pypi.nvidia.com/nx-cugraph-cu13/nx_cugraph_cu13-26.6.0-py3-none-any.whl。
完整 wheel 必须是 153298 B / SHA256 9c54b70dc34ed4c75a9cf9565c64e227d18aa69a28c32334e13524b8d7e108ef，完整 RECORD 与所有实际加载文件仍按原门核验。
NoRedirect、TLS/HTTPS、端口、identity 编码、官方单一候选、错误锁存、loaded closure/native maps 均保持；不许可通配 URL 或跳过已加载 owner。
修复解决 audit 的 DNS 主机门与已准入唯一 URL 的不一致；不预言现场分发、ABI、checkpoint 或模型必定成功。

## 3. 不变的工作与资源边界

保持正常 qiqian / STANDARD T4 / research-3600s-128m-v1，root 独占提交及观察；不创建资源、账号轮换或重放旧失败。
root 当前绑定的 provision key 为 ndu-omni-fulltext-282018167c22-qiqian-pytorch-nvidia-v3；提交前由 root 用正常接口确认当前真实绑定。
完整来源仍限定 128 distributions、5 GiB wire、256 HTTP、单 wheel 1 GiB 与原 RECORD/loaded-record 配额；未知 owner 和超额均失败。
原 1260 参数键、四个完整 shard、921 个 audio 参数键、私有依赖/后端选择器、设备/ABI/meta/权重门全部不变。
实际科学计划仍是四个 text 请求，步数 32 / 8 / 8 / 32，总 backbone forward 上限 80；输入文件 30 个不表示 30 次请求。
本轮不调用真实音频输入，不增加 image/video/audio 输出 codec；独立 audio adapter 不进入本 payload。
保留单次 3600 秒起点及 120/180/360/480/1200/2880/3400/3470/3490/3540/3580 阶段截止、Owner wait/ECHILD、完整双流及首末身份。
原 CPU/GPU、128 MiB 单文件、8 MiB 双流与归档边界不变；所有来源下载、观测、ABI、加载、生成和清理的实际费用仍计入。

## 4. 源码、freeze 与 Git 回读

stage_v1/source 的 21 个文件和 stage_v1/inputs 的 30 个文件由父 freeze 逐个读取/核对后普通 exclusive-copy。
plans/SOURCE_FREEZE_DRAFT.json 是新 51 项精确身份；本准备阶段不将草案冒称正式发布或成功收据。
root 接受后将该草案原字节安装为 stage_v1/source/SOURCE_FREEZE.json，成为 52 个 stage 文件。
新 policy 必须与 18-case unit 候选 2b84ff2d694873b7e2870d8a9b070d9034836d0e323a9921f7de0e1e4c406d6c 相同。
root 已报告 unit H1a2a4a83552-d253-15bd6 实际 0 / 双 EOF：18/18、4 接受/14 预期拒绝、12 opener/13 audit/3 RECORD/459901 B；source publication 7ebe9fdf797f1a330d60469e4de07f9b406a42a3。
派发者须保存并消费该 unit 原 RESULT/CASES/真实终态及源首末身份；它仅为 fake opener/DNS audit 与已保存 wheel 的有限联接检查，不证明 provider 全闭包。
root 发布 21 个科学源加 freeze，并逐一核完整内容、Git blob，及实际 ls-remote exit 0 / 同一 commit。
真实 transport_v1/PUBLICATION_RECEIPT.json 使用原 hepta.omni.fulltext.publication.v1 schema；不创建预期成功收据。

## 5. 最薄 payload 构造

execution/build_payload.py 是父原字节；bootstrap_template.py 仅 owned 工作目录字面改为 ndu_full_checkpoint_text_nvidia_audit_v1。
builder 不导入候选、不触网、不含 checkpoint tensor；它消费新 freeze、实际 publication/receipt、template 的精确 SHA。
53 个角色 = 21 source + freeze + 30 input + 1 publication receipt；45 个小成员进入 capsule，8 个固定官方 asset 由 bootstrap 原流程获取。
builder 对 45 个 capsule 成员逐字回读，生成代码上限 262144 B；bootstrap 的原资源与来源门不改。
plans/BUILD_REQUEST_DRAFT.private.json 仅留两个真实身份槽：ROOT_ACTUAL_SOURCE_PUBLICATION 与 ROOT_ACTUAL_PUBLICATION_RECEIPT_SHA256。
这两个槽只能由 root 已取得的发布事实填写；执行前逐字核其余 argv、源/template、freeze 与同一 receipt。
正式 builder 输出 payload_v1/colab_full_checkpoint.py、INPUTS.json、BUILD_RESULT.json；本准备阶段没有该目录，也未执行 builder。
root 核 builder actual 0 / 双 EOF、输出完整 SHA/Git blob 后再发布 payload，随后由 root 正常 submit / run 一个新 job。

## 6. 结果与失败合同

provider CLI 的外层 0 仅证明官方命令结束，科学成功还需实际 provider exit、launcher/worker passed、四请求、完整来源/权重/输出门与清理身份。
任何未知结果只沿原 job 观察；本候选没有自动 retry/rebind/reallocation。原 provider 16250 和更早 UNKNOWN 记录保持原状态。
保留所有 partial、失败、费用和 null；不把 bootstrap byte-only passed 或 18 个 fixture 通过写作模型通过。
完整原 20 件失败证据 public_candidate_v1 继续停写，完整 238-member 归档仍在父 cloud_result_16250f94_v1。
