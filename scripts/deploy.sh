#!/bin/bash
# Copy the committed server/ folder to the DayZ machine over Tailscale.
# Only committed files are sent, so what runs there is always in git.
set -euo pipefail

usage() {
  echo "Usage: scripts/deploy.sh [--dry-run] [--without-our-mods] [HOST]   (HOST defaults to dayz)"
}

dry_run=false
our_mods=true
host=dayz
for arg in "$@"; do
  case "$arg" in
    -h | --help) usage; exit ;;
    --dry-run) dry_run=true ;;
    --without-our-mods) our_mods=false ;; # for CI, which cannot read their repos
    -*) usage >&2; exit 2 ;;
    *) host=$arg ;;
  esac
done

cd "$(git rev-parse --show-toplevel)"
if [[ -n $(git status --porcelain -- server) ]]; then
  echo "server/ has uncommitted changes. Commit them first." >&2
  exit 1
fi
revision=$(git rev-parse HEAD)

if $dry_run; then
  echo "Would send commit $revision to $host:/opt/dayz/server:"
  git ls-tree -r --name-only HEAD server
  git show HEAD:server/config/our-mods.txt | grep -v '^#' || true
  exit
fi

# Put everything together here first, with the mods that have their own repos.
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git archive HEAD server | tar -x -C "$work"
if $our_mods; then
  while read -r folder repo commit; do
    [[ -z $folder || $folder == \#* ]] && continue
    echo "Fetching $folder at ${commit:0:7}"
    git init -q "$work/fetch-$folder"
    # Use the GitHub CLI's sign-in. Git's own helper opens a window and waits.
    GIT_TERMINAL_PROMPT=0 git -C "$work/fetch-$folder" -c credential.helper= \
      -c credential.helper='!gh auth git-credential' fetch -q --depth 1 "$repo" "$commit" </dev/null
    mkdir -p "$work/server/config/mods/$folder"
    git -C "$work/fetch-$folder" archive "$commit:$folder" | tar -x -C "$work/server/config/mods/$folder"
  done <"$work/server/config/our-mods.txt"
fi

# Unpack to one side first, so a dropped connection changes nothing. Then replace
# the contents of server/, not the folder itself: a shell already open in it would
# otherwise keep running the old copy.
# shellcheck disable=SC2029 # $revision is meant to expand here, on the PC
tar -C "$work" -c server | ssh "$host" "set -e
  cd /opt/dayz
  rm -rf incoming
  mkdir incoming
  tar -x -C incoming
  echo $revision > incoming/server/config/REVISION
  mkdir -p server
  find server -mindepth 1 -delete
  cp -a incoming/server/. server/
  rm -rf incoming"
echo "Deployed $revision to $host. Run ./dayz restart there now (or ./dayz update if mods changed)."
echo "Otherwise it goes live by itself at the next scheduled restart, which fails if a mod is missing."
