# 固定首次 F32 文本精度资格

仅在 root 完整读审、实际 Git 发布和逐字读回后执行。新 source 不接受任意数据路径。

normal h 请求：host=rog，/usr/bin/python3.14 -I -S -B，执行本目录 supervise.py。
必需 argv：--source /home/qian-qi/work/ndu-natural400-f32-text-29c21622-20261226-v1/frozen_source --source-manifest 569656056e29691e28a76ded6275ea129afc35c6bde5a5ead9db7a1a1b139154 --executor-manifest <本清单真实 SHA> --commit <root 实际40字提交> --publication /home/qian-qi/work/ndu-natural400-f32-text-29c21622-20261226-v1/ROOT_ACTUAL_PUBLICATION.json --output /home/qian-qi/work/ndu-natural400-f32-text-29c21622-20261226-v1/first_f32_v1。

固定 idempotency_key=ndu-natural400-f32-text-first-29c21622-20261226；90s normal budget、1GiB、CPUQuota100、nice15；所有6个数值线程变量与 PYTHONDONTWRITEBYTECODE=1。未知只读恢复原 key/job，0自动重试。

PUBLICATION 的 schema=ndu.f32-text.publication.v1；绑定 commit、source_manifest_sha256、executor_manifest_sha256；source_full_readback_passed=true、authorize_once=f32_text_first_qualification、original_LP_normal_exit0_full_archive_verified=true。

supervisor 只执行自己核过的 source snapshot；child45s协作、50/55CPU、768MiB AS；Popen后60s wait，不称入口全墙钟保证。完整 result、所有失败原件及两流归档。原结果和 owner 不修改。真实测得未保持文本/条件界非正也须完成并诚实报告。
