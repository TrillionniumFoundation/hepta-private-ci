# 元数据程序正常终态与保留的首次失败

本批实际运行的都是标准库元数据校验器，未导入被审源码或执行项目/测试/SQL/H。

首次 metadata_validate.py 的正常执行回执为 69749a，exit 1：在核对两个旧消费者上下文时，继承覆盖条目没有 local_path 字段，触发 KeyError。原源码和 METADATA_ATTEMPT_1.actual.json 均完整保留，失败没有生成成功验证文件，也没有改变50原件、135段信用或四段零信用规则。

metadata_validate_v2.py 只把这两个已知旧原件定位为其真实 B20/B27 sources 路径，其它字节、范围、集合和判据不变。唯一后继实际回执 9d520e，exit 0；4225 项验证完成，含15个最终元数据文件的读回后总检查4241。正式前置1493/1495，候选1543/1545；完整源626236B、17785行、135完整段、4零信用原段、9精确替换段。两个旧上下文新增覆盖信用0。

最终 METADATA_VALIDATION.json 来自 v2 正常运行；METADATA_EXECUTION.actual.json 保留全部标准输出和退出码。报告与 VERIFY_SCOPE 中对 metadata_validate.py 的职责说明是元数据范围说明，不把原失败冒充成功；当前可重核入口为 metadata_validate_v2.py。

ROOT 尚需独立接收。本文件不构成项目测试通过、生产部署或科学成功证据。
