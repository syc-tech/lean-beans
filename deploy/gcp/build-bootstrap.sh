#!/bin/bash
# Invoked as the unprivileged builder. Only stdout carries the binary.
set -euo pipefail
umask 077
revision=${1:?expected Git revision}
[[ $revision =~ ^[a-f0-9]{40}$ ]]
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
{
    git init --quiet
    git fetch --quiet --depth=1 "$BEANS_REMOTE" refs/heads/deploy/bootstrap
    test "$(git rev-parse FETCH_HEAD)" = "$revision"
    git checkout --quiet --detach FETCH_HEAD
    lake build beans
    .lake/build/bin/beans --help >/dev/null
} >&2
cat .lake/build/bin/beans
