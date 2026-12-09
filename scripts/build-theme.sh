#!/usr/bin/env bash
# Builds the Classic Light theme from theme/.
#
# Always writes dist/classic-light-<version>.zip, the file to upload when
# publishing on addons.mozilla.org.
#
# With --sign, also has addons.mozilla.org sign that version for self
# distribution (unlisted, nothing is published) and saves the result as
# themes/classic-light-theme.xpi, the file install.sh offers to Firefox. Firefox
# refuses add-ons that Mozilla did not sign, so this file must come from
# signing, not from zipping. Signing needs an API key and secret from
# https://addons.mozilla.org/developers/addon/api/key/ in WEB_EXT_API_KEY and
# WEB_EXT_API_SECRET.
#
# addons.mozilla.org accepts each version once, listed or not, so raise
# "version" in theme/manifest.json before every signing or upload.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
manifest="${root}/theme/manifest.json"
version="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "${manifest}")"
zip_out="${root}/dist/classic-light-${version}.zip"

mkdir -p "${root}/dist"
rm -f "${zip_out}"
# The manifest must sit at the top of the archive, not inside a theme/ folder.
(cd "${root}/theme" && zip -q -r -X "${zip_out}" . -x '.*')
echo "built ${zip_out}"

if [ "${1:-}" != "--sign" ]; then
  exit 0
fi

: "${WEB_EXT_API_KEY:?set WEB_EXT_API_KEY, see https://addons.mozilla.org/developers/addon/api/key/}"
: "${WEB_EXT_API_SECRET:?set WEB_EXT_API_SECRET, see https://addons.mozilla.org/developers/addon/api/key/}"

signed_dir="${root}/dist/signed-${version}"
rm -rf "${signed_dir}"
npx --yes web-ext@8 sign \
  --source-dir "${root}/theme" \
  --artifacts-dir "${signed_dir}" \
  --channel unlisted

signed="$(find "${signed_dir}" -name '*.xpi' | head -n 1)"
[ -n "${signed}" ] || { echo "signing produced no .xpi" >&2; exit 1; }
mkdir -p "${root}/themes"
cp "${signed}" "${root}/themes/classic-light-theme.xpi"
echo "signed ${root}/themes/classic-light-theme.xpi (version ${version})"
