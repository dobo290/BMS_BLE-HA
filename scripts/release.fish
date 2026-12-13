#!/usr/bin/env fish
# Publish a homelab release: version bump, commit, tag, push, GitHub release.
#
# usage: scripts/release.fish <version> "<release title>" [notes file]
#
# Version scheme: upstream version + incrementing patch counter, e.g.
#   2.20.0 (upstream) -> 2.20.1 (homelab 1) -> 2.20.2 (homelab 2)
# Plain (non pre-) releases only: the Home Assistant marketplace hides
# pre-releases unless "show beta" is enabled.
set -l version $argv[1]
set -l title $argv[2]
set -l notes $argv[3]
set -l repo (dirname (status dirname))
cd $repo

if test -z "$version"
    echo "usage: scripts/release.fish <version> \"<title>\" [notes file]"
    exit 2
end

python3 - $version <<'PY'
import json, sys, pathlib
path = pathlib.Path("custom_components/bms_ble/manifest.json")
data = json.loads(path.read_text())
data["version"] = sys.argv[1]
path.write_text(json.dumps(data, indent=2) + "\n")
print("manifest version:", data["version"])
PY

git add -A
git commit -m "homelab: release $version - $title"
git tag $version

git push fork homelab
or exit 1
git push fork $version
or exit 1

set -l gh (command -v gh; or echo "")
if test -n "$gh"
    if test -n "$notes"
        gh release create $version --repo dobo290/BMS_BLE-HA --title "$version - $title" -F $notes
    else
        gh release create $version --repo dobo290/BMS_BLE-HA --title "$version - $title" --generate-notes
    end
else
    echo "gh not available - create the release for tag $version in the GitHub UI"
    echo "The release workflow builds and attaches bms_ble.zip."
end
