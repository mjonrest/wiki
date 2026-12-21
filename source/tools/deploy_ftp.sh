#!/bin/sh
# Uploads the built site (the repository root) to the web host over FTP with lftp.
# The host keeps the commit it was last uploaded from in .deployed-commit. When that commit is known, only the
# files that changed since then are uploaded (and removed files are deleted); otherwise the whole site is
# mirrored with several parallel connections.
# Usage (from the repository root): FTP_SERVER=host FTP_USERNAME=user FTP_PASSWORD=secret \
#   FTP_DIR=domains/miracle-mmo.com/public_html/wiki FTP_PROTOCOL=ftp source/tools/deploy_ftp.sh
set -eu
: "${FTP_SERVER:?}" "${FTP_USERNAME:?}" "${FTP_PASSWORD:?}"
dir=${FTP_DIR:-domains/miracle-mmo.com/public_html/wiki}
dir=${dir%/}
case "${FTP_PROTOCOL:-ftp}" in
  ftps) ssl="set ftp:ssl-force true; set ftp:ssl-protect-data true" ;;
  *) ssl="set ftp:ssl-allow false" ;;
esac
export LFTP_PASSWORD="$FTP_PASSWORD"
head=$(git rev-parse HEAD)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

ftp() {
  lftp -c "set net:max-retries 8; set net:reconnect-interval-base 5; set net:timeout 30; $ssl
open --env-password -u \"$FTP_USERNAME\" \"$FTP_SERVER\"
$1"
}

# Files that belong to the site: everything tracked except the sources, workflows and git files.
site() { grep -vE '^(source/|\.github/|\.git|\.game-commit$|\.deployed-commit$)' || true; }

# Log in once first, so a host that is down, blocks the runner or rejects the login fails with lftp's own error
# message, instead of being read as "no upload commit" and retried for another 15 minutes.
# The host now and then refuses connections for a few minutes (2026-12-04, 12-10, 12-16, 12-17: "max-retries
# exceeded", then the next run worked), so try a few times over about 7 minutes before failing the run.
tries=${FTP_LOGIN_TRIES:-4}
try=1
until ftp "set net:max-retries 2; cls -1 >/dev/null" 2>"$tmp/login.err"; do
  if [ "$try" -ge "$tries" ]; then
    err=$(tr '\n' ' ' < "$tmp/login.err")
    # A host that can't be reached (not a rejected login) has so far always come back on its own, and the next
    # deploy (after the hourly "Rebuild wiki" check) uploads everything that was missed. So only fail the run, and
    # send the "Run failed" email, when the host has been unreachable for a whole day (FTP_DOWN_HOURS).
    if ! grep -qiE 'login|530|password|authentic' "$tmp/login.err" && [ -n "${GH_TOKEN:-}" ] && [ -n "${GITHUB_REPOSITORY:-}" ]; then
      last=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/deploy.yml/runs?status=success&per_page=1" \
        --jq '.workflow_runs[0].updated_at // empty' 2>/dev/null || true)
      if [ -n "$last" ] && [ $(( $(date +%s) - $(date -d "$last" +%s) )) -lt $(( ${FTP_DOWN_HOURS:-24} * 3600 )) ]; then
        echo "::warning::The FTP host could not be reached ($err). The last good upload was at $last, so the next run will catch up."
        exit 0
      fi
    fi
    echo "::error::Could not connect or log in to the FTP host after $tries tries: $err"
    echo "Check that the host is up, that FTP_SERVER, FTP_USERNAME and FTP_PASSWORD still match WinSCP, and that the host's firewall does not block GitHub."
    exit 1
  fi
  echo "::warning::FTP login try $try of $tries failed ($(tr '\n' ' ' < "$tmp/login.err")); waiting $((try * 60)) s"
  sleep $((try * 60))
  try=$((try + 1))
done

old=$(ftp "cat \"$dir/.deployed-commit\"" 2>/dev/null | tr -d '[:space:]' || true)
if [ -n "$old" ] && git cat-file -e "$old^{commit}" 2>/dev/null || { [ -n "$old" ] && git fetch -q --depth=1 origin "$old" 2>/dev/null; }; then
  echo "Host has $old; uploading changes up to $head"
  {
    echo "cd \"$dir\""
    git diff --name-only --no-renames --diff-filter=D "$old" HEAD | site | while read -r f; do
      echo "rm -f \"$f\""
    done
    git diff --name-only --no-renames --diff-filter=ACMRT "$old" HEAD | site | while read -r f; do
      d=$(dirname "$f")
      [ "$d" = . ] && echo "put \"$f\"" || echo "mkdir -pf \"$d\"; put -O \"$d\" \"$f\""
    done
  } > "$tmp/script"
  echo "$(grep -c '^put\|; put' "$tmp/script" || true) files to upload, $(grep -c '^rm' "$tmp/script" || true) to delete"
  ftp "source \"$tmp/script\""
else
  echo "The host has no known upload commit; uploading the whole site"
  ftp "mkdir -pf \"$dir\"; mirror -R --parallel=8 --no-perms --verbose=1 \
-x '^\\.git' -x '^source/' -x '^\\.game-commit\$' -x '^\\.deployed-commit\$' . \"$dir\""
fi

echo "$head" > "$tmp/.deployed-commit"
ftp "put -O \"$dir\" \"$tmp/.deployed-commit\""
echo "Uploaded $head"
