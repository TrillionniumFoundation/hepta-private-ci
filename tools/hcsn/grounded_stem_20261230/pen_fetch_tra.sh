#!/usr/bin/env bash
# Run only after freezing the model and protocol. No network request at build time.
# E. Alpaydin and F. Alimoglu, UCI PenDigits (1996), DOI 10.24432/C5MG6K, CC BY 4.0.
set -euo pipefail
dest=${1:-.pen/pendigits.tra}
url=https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/pendigits.tra
mkdir -p -- "$(dirname -- "$dest")"
tmp=$(mktemp "${dest}.part.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
curl --fail --silent --show-error --location --retry 2 --proto '=https' --proto-redir '=https' "$url" --output "$tmp"
# Count lines only. Leave feature parsing and class decoding to the frozen evaluator.
[ "$(awk 'END {print NR}' "$tmp")" = 7494 ] || { echo "Unexpected PenDigits row count" >&2; exit 1; }
ln -- "$tmp" "$dest"
sha256sum -- "$dest"
