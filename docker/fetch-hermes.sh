#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Fetch a Hermes ref and check it out only if it resolves to the expected full
# commit. Runs before any fetched Hermes code executes.
# Usage: fetch-hermes.sh REPOSITORY_URL REF EXPECTED_COMMIT DESTINATION
set -eu
[ "$#" -eq 4 ] || { echo "usage: fetch-hermes.sh URL REF COMMIT DEST" >&2; exit 2; }
url=$1 ref=$2 expected=$3 dest=$4
case $expected in
    *[!0-9a-f]*) valid=no ;;
    *) [ "${#expected}" -eq 40 ] && valid=yes || valid=no ;;
esac
if [ "$valid" != yes ]; then
    echo "HERMES_COMMIT must be the full 40-character lowercase commit for $ref" >&2
    exit 2
fi
git init -q "$dest"
git -C "$dest" fetch -q --depth 1 "$url" "$ref"
actual=$(git -C "$dest" rev-parse --verify 'FETCH_HEAD^{commit}')
if [ "$actual" != "$expected" ]; then
    echo "Hermes $ref resolved to $actual, expected $expected; refusing to use it" >&2
    exit 1
fi
git -C "$dest" -c advice.detachedHead=false checkout -q --detach "$actual"
echo "Hermes $ref verified at $actual"
