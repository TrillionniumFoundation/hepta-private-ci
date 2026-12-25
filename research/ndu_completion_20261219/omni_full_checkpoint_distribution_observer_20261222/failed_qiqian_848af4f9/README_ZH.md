# qiqian 完整 Omni 任务：实际失败、阶段与来源

## 真实终态

原 provider job 848af4f9-e6a5-4ea3-83c9-0a8dda3db332 是 failed / exit 1，cloud_execution_stopped=true、cloud_process_group_alive=false。
控制进程 H1a2a3defbb4-d253-14752 实际 exit 0，完整持久双 EOF；这个控制成功不代表科学成功。
原 source publication 3411366bf55db53ee5e4e7bcaff05eec9a18be63，freeze 7bb27eb2030950ae3135bc8bf91f9e78bc7b8f34c499d372df0e4bc74baab7a8。
SUMMARY.json 原 schema、passed=false、actual_requests=null、actual_backbone_forwards=null 保持逐字；没有补成 0。

## 首个失败及已到阶段

bootstrap 的 8 个固定公共资产下载与 53 角色首末身份核对实际通过；installer 实际退出 0。
worker 在 imports 闭包的 google 模块来源核对失败：已安装 metadata 的唯一 owner 为 google-colab 1.0.0，
请求 https://pypi.org/pypi/google-colab/1.0.0/json 得 HTTP 404，原 traceback 完整保留于 science RESULT 和失败投影。
该 owner/name/version 是本次 observer 实际记录；不能用安装元数据宣称官方来源已通过。
torch_complex 提示及 pydub/TensorFlow warning 保留在原双流，但不是本次抛出的首错。

原 snapshot 共 10,027 个模块，其中 google* 为 83 个，google.colab 及其子模块为 0。
GOOGLE_MODULES.json.gz 是已保存 snapshot 的完整 google* 投影，无损压缩；不是新 import 或现场探测。
原 archive 没有保存 google/__init__.py 的实际 body/hash，故不能追认它已等于后来取得的官方源。
后继修复只能核该具体固定 namespace 字节，不能扩大为整个 provider 包准入。

## 科学与费用边界

实际观察到 Tesla T4、capability (7,5)，free 15,527,116,800 B / total 15,637,086,208 B。
worker 的 no-site final 为 true，denied_import_count=0、custom_modules_present=[]；
这不回溯测量 provider parent/installer 的 site 效应。
imports_closure 没有成功返回，完整的后续 native ABI/meta/checkpoint/四请求阶段不能记为通过。
原显式 pre_ready frontend_calls=0、neural_calls_before_ready=0、optimizer_updates=0、weight_files_written=0；
这些字段不替代原 request/forward 的 null。已记录的单独 CPU native 预检仍保留在完整 science RESULT。

117 次 wheel HTTP 尝试包含最后 404；该尝试 body_bytes=0，原 wire_bytes=2,554,082,265。
另一路完整 Torch body 554,620,639 B 已核，不能遗漏；8 个资产、元数据、预检与归档开销也属于实际流程。
closure 列出 10,241 个潜在核对文件、2,653 个实际观察文件；completed observations=[]，不称整体闭包已通过。
worker_elapsed_seconds=158.301539279；outer_before_archive=173.641656238；
原 summary 的 including_archive=182.269841681。这些是不同区间，不相加冒充总时长。

## 原件与本包范围

完整原归档 3,468,988 B / SHA 8b33e59eb115d8496287ca9c666f3796f7620641f3a6cd7fb383c141d791368a，
232 个普通成员；继续保存在原 ROG 路径，没有重新复制或发布完整归档。
SCIENCE_RESULT.json.gz 解压后逐字等于原 196,991 B / a0df21aea8433a9f7508d02cd6e354aa7eec824e3f518d6a386af7d7b24af73c，
未改 schema、异常、费用、未完成或 negative 字段。PUBLIC_MANIFEST 同时给出压缩与原始字节身份。
本交付仅读取已有普通文件、验证 SHA、保存准确终态投影与无损压缩；0 模型、0 新云任务、0 重试。
资源是否保留/释放由独立正常管理回执说明，本包不从 stopped 推断 allocation 已释放。
