#!/bin/sh
# Boot the stdlib-only dispatcher with the verified system interpreter.
# The selected account launcher uses its separately verified private SDK venv.
set -eu
hepta_dispatch_python='/usr/bin/python3.14'
hepta_dispatch_entry='/home/qian-qi/.hepta-colab-releases/scoped-r14-absence-retirement-v1/retirement_dispatcher.py'
hepta_dispatch_digest=$(/usr/bin/sha256sum -- "$hepta_dispatch_python") || exit 2
if [ "${hepta_dispatch_digest%% *}" != '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41' ]; then
  printf '%s\n' '{"status":"blocked","error_code":"DISPATCH_BOOTSTRAP_PYTHON_HASH_MISMATCH"}' >&2
  exit 2
fi
hepta_dispatch_digest=$(/usr/bin/sha256sum -- "$hepta_dispatch_entry") || exit 2
if [ "${hepta_dispatch_digest%% *}" != 'a628ddc9b042e7cd1dc247d66d92618f8fe8a964270b8067d0b353b4d818c5af' ]; then
  printf '%s\n' '{"status":"blocked","error_code":"DISPATCH_ENTRY_HASH_MISMATCH"}' >&2
  exit 2
fi
exec "$hepta_dispatch_python" -I -S -B -X pycache_prefix=/dev/null "$hepta_dispatch_entry" "$@"
