#!/bin/sh
set -eu
# ROOT-only single invocation; this prepared file has not been executed.
exec '/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3' '-I' '-B' '-u' '/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/continuous_policy_shared90_endpoint_repair_strict_real_v1/certify_repair_heads.py' < '/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/continuous_policy_shared90_endpoint_repair_strict_real_v1/INPUT.json'
