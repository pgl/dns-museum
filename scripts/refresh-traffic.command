#!/bin/sh
# Double-click on macOS, or pass --save-only to update without opening a browser.
set -eu
umask 077
cd "$(dirname "$0")/.."
mkdir -p private-reports
report=private-reports/dns-museum-traffic.html
temp=$(mktemp "$report.XXXXXX")
trap 'rm -vf "$temp" >&2' EXIT
echo "Reading the museum logs on escher..."
ssh escher 'cd /var/www/dns.museum/source/scripts/traffic && go run .' >"$temp"
if ! grep -q '^</html>$' "$temp"; then
    echo "Incomplete report. Check the SSH connection and the traffic command on escher." >&2
    exit 1
fi
mv "$temp" "$report"
echo "Saved $PWD/$report"
if [ "${1:-}" != --save-only ]; then
    open "$report"
fi
