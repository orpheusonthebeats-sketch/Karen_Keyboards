#!/bin/bash
# build_pkg.sh နဲ့ထုတ်တဲ့ pkg ကို ပြန်ဖယ်ပါတယ်။ MacOS/ folder ထဲမှာထားပြီး: bash uninstall.sh
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
LAYOUTS="/Library/Keyboard Layouts"
DOCS="/Library/Documentation/Karen Keyboards"

LIST=()
# script ဘေးက ဖိုင်နဲ့ နာမည်တူတာတွေပဲ ဖယ်
for f in "$HERE"/*.keylayout; do
  [ -e "$f" ] || continue
  base="$(basename "$f" .keylayout)"
  # bundle အသစ် နဲ့ version 1.0 ရဲ့ ဖိုင်အလွတ်
  for t in "$LAYOUTS/Karen-$base.bundle" "$LAYOUTS/$base.keylayout"; do
    [ -e "$t" ] && LIST+=("$t")
  done
done
[ -e "$LAYOUTS/kjp-eastern.keylayout" ] && LIST+=("$LAYOUTS/kjp-eastern.keylayout")
for f in "$HERE"/*.ttf "$HERE"/*.otf; do
  t="/Library/Fonts/$(basename "$f")"
  [ -e "$f" ] && [ -e "$t" ] && LIST+=("$t")
done
[ -d "$DOCS" ] && LIST+=("$DOCS")

if [ ${#LIST[@]} -eq 0 ]; then
  echo "ဖယ်စရာ မတွေ့ပါ။"
else
  echo "ဒါတွေကို ဖျက်ပါမယ်:"
  printf '  %s\n' "${LIST[@]}"
  printf 'ဆက်လုပ်မလား? [y/N] '
  read -r a || a=""
  case "$a" in y|Y) ;; *) echo "မဖျက်တော့ပါ။"; exit 0 ;; esac
  sudo rm -rf "${LIST[@]}"
fi

# installer မှတ်တမ်း ဖျက်
for id in $(pkgutil --pkgs | grep '^org\.karenkeyboards\.' || true); do
  sudo pkgutil --forget "$id"
done

echo "ပြီးပါပြီ။ Input Sources ထဲက ကရင် keyboard တွေကို − နဲ့ဖယ်ပြီး log out / log in လုပ်ပါ။"
