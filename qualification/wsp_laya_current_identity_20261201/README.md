# 当前 Laya 检查点身份：只读核验

本记录只核验配置、候选 manifest、远端整件 adapter SHA 与已安装目录布局源码，不加载模型、不读取 adapter 张量、不重训练，也不操作进程或服务。

## 已闭合的对应关系

- 当前配置父的完整 manifest 与 adapter SHA，分别等于旧真实 12 臂研究的 parent 15726 B / e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904 和 9572 B / 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73。
- 原状态指向的 last completed candidate，按同配置及已安装 resident.py 的 job_id/artifact 布局定位。其完整 manifest 与 adapter SHA 等于旧研究的 current 219353 B / 4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9 和 9988 B / 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。
- 两个 manifest 的 candidate_id 均依原 integrity.py 规则，对移除 candidate_id 后的完整 canonical JSON 重新验 SHA；parent link 与 base_id 一致。
- 被分析的旧研究 KEEP 是 current adapter，parent adapter 是其原范数预算参照。配置父、last completed candidate 与实际已部署/服务中的模型是不同命题；这里未证明新部署或 promotion。

## 依据

旧完整研究源：[c3810e0a PROTOCOL](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3810e0af47a70f5fdccf5695e287d4b3017c698/qualification/wsp_laya_cached_head_study_20261130/PROTOCOL.json)、[study.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3810e0af47a70f5fdccf5695e287d4b3017c698/qualification/wsp_laya_cached_head_study_20261130/study.py)、[原 canonical/候选验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3810e0af47a70f5fdccf5695e287d4b3017c698/qualification/wsp_laya_cached_head_study_20261130/original/integrity.py)。

当前配置全 SHA 先匹配已有观察；所读 resident.py、resident_train.py、resident_store.py、resident_queue.py 与配置声明 SHA 全同，原 integrity.py 的已安装整件 SHA 也全同。current manifest 的四个读取块固定同一个文件版本，分别核 chunk SHA 后核完整 219353 B 和 whole SHA。

## 范围和成本

16 次受限文件读取调用：6 file_info、6 read_multiple_files、4 binary_read。没有服务状态刷新、数据库查询、网络探针、进程操作、权重写入或数值模型调用。配置、两个文件身份调用、manifest 与根代理提供的 status 不是原子分布式快照。

本地父 manifest 元数据核验约 0.000914 CPU s；最终配置/分块/完整 manifest/关联核验约 0.012264 CPU s。最终核验脚本第一次仅因字典缺值而在解析期失败，未执行正文；原错误与当时脚本作为私有证据保留，修订只补该元数据字段后一次成功。该解析失败的 CPU 未计量，远端文件读取 CPU、运输与最终保存尾费也未知；这些数值不组成端到端完整成本。

完整配置、两个 manifest、原 API 返回与读取源码保留于私有包。公开投影只有标量、hash 和公开来源，无账户字段、用户路径、目录别名或行情行。本记录不增加模型准确率、行情可用性、前瞻表现或交易收益证据。

