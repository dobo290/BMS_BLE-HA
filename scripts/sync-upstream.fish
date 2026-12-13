#!/usr/bin/env fish
# Rebase the homelab commits onto the newest upstream release branch.
#
# The fork keeps `homelab` as the working branch: its commits are the local
# patches and features. Upstream stays on the `upstream` remote.
set -l repo (dirname (status dirname))
cd $repo

git fetch upstream --tags --prune
set -l base upstream/main
if test (count $argv) -gt 0
    set base upstream/$argv[1]
end

echo "Rebasing homelab onto $base ..."
git checkout homelab
git rebase $base
or begin
    echo "Rebase conflict - resolve, then: git rebase --continue"
    exit 1
end

echo "Done. Review, bump the version, then run scripts/release.fish"
git log --oneline -5
