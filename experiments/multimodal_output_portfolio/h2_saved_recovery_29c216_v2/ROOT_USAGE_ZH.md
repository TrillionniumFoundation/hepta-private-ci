# Root 执行入口

## 安装

仅Root通过正式metadata动作创建新根 `/home/qian-qi/work/ndu-h2-saved-recovery-29c21622-v2`，逐字上传 `SOURCE_ORIGINALS.zip` 和 `executor/prepare_install.py` 到根平面。执行包外 `_delivery/NORMAL_INSTALL_REQUEST.json`。安装固定150秒绝对硬退出，完整source ZIP/SHA/AST与0444模式；无reader/科学调用。输出 `source_install_once_v2/RESULT.json`。若安装失败，保留部分源，不能覆盖或自动再装。

## 请求准备

包外 `_delivery/NORMAL_PREPARE_REQUESTS.json` 是唯一元数据准备normal。它执行已安装的 `source/prepare_recovery.py --mode requests`，输出 `metadata_requests_once_v2/ROOT_BINDING.json`、130个normal请求及 `RESULT.json`。准备不读取新模型/目标、不dispatch worker，不重做原PLAN。

Root逐次读每个完整请求，只在实时资源准入后执行；顺序为CAS30..71、graph0..86、comparison0。max_parallel=1，原CAS0..29不得重启。新CAS30的key带recovery-v2，不是原key再试。所有请求/START/最终status/全部两流页均原字保留。UNKNOWN不换key，非零停新片。

新normal保管根建议 `ROOT/service_originals/<task_id>`，文件名严格为：

- NORMAL_REQUEST.original.json
- NORMAL_START.original.json
- NORMAL_STATUS.original.json
- LOGS_0000.original.json、LOGS_0001.original.json……

STATUS/LOGS可以是完整MCP envelope；不要重写为虚构返回。原plan与CAS0..29从已有root/bundle原字汇入另一个明确custody根，原key/receipt位置不变。若原格式需要归一化，只复制真实原返回并保留来源；不能制造缺失accepted/终态。

## 完成绑定和join

130新片全部真正成功后，Root执行同元数据脚本的 `--mode completions`，给：

- --binding：先前metadata_requests_once_v2/ROOT_BINDING.json
- --binding-sha：该原文件实际SHA
- --old-service-root：含plan和cas_00000..00029原normal的目录
- --new-service-root：含130新normal的目录
- --output：ROOT/metadata_completions_once_v2

其余 --root/--source-sha 固定本包。该helper生成完整COMPLETIONS和JOIN.NORMAL_REQUEST，不执行join。Root先审actual结果和请求再唯一启动join。join先核旧math失败outer/成功math、原plan和各normal，逐ZIP成员、journal、全typed/NPZ/native/parent关系及最后195087文件库存；最终schema必须声明old30+new130，原CAS30仍unknown。

完整source/预算/请求模板以当前MF和包外交接为准。作者未执行安装、请求准备、worker、join、压缩资格或科学。
