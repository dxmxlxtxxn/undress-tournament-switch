#!/bin/bash
# videos.sh GAME_DATA OUT      (Git Bash) downloads the videos the game would stream, about 240 MB, from its author's site.
# The addresses are read from your own copy of the game. The intro's old address is gone; the same file is on the other site.
[ $# -eq 2 ] || { sed -n '2,3p' "$0"; exit 1; }
mkdir -p "$2"; bad=0
for u in $(grep -aohE 'https?://[A-Za-z0-9./_-]+\.mp4' "$1"/level[0-9]* | sed 's#oliviergelinas\.com#hawkxgames.com#' | sort -u); do
  f="$2/${u##*/}"; [ -s "$f" ] && { echo "already there: ${u##*/}"; continue; }
  if curl -fL --retry 3 -s -o "$f.part" "$u"; then mv "$f.part" "$f"; echo "ok: ${u##*/}"; else echo "FAILED: $u"; bad=1; fi
done
exit $bad
