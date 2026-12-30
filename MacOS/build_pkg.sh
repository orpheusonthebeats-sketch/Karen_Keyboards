#!/bin/bash
# Karen keyboards (macOS) installer.pkg builder
#   bash build_pkg.sh   -> script ဘေးက *.keylayout အားလုံးကို pkg တစ်ဖိုင်ထဲထည့်
# Keyboard အသစ်: .keylayout (+ နာမည်တူ .svg) ကို ဒီ folder ထဲထည့်ပြီး ပြန် run ပါ။
# Sign: SIGN_ID="Developer ID Installer: NAME (TEAMID)" bash build_pkg.sh
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
VERSION="${VERSION:-1.1}"
PREFIX="org.karenkeyboards"
OUT="$HERE/KarenKeyboards-$VERSION.pkg"
DOCPATH="Library/Documentation/Karen Keyboards"
export COPYFILE_DISABLE=1

die() { echo "ERROR: $*" >&2; exit 1; }
command -v pkgbuild >/dev/null 2>&1 || die "Mac ပေါ်မှာ run ရပါမယ် (pkgbuild မတွေ့ပါ)"

W="$(mktemp -d)"
trap 'rm -rf "$W"' EXIT
mkdir -p "$W/pkgs" "$W/res" "$W/common/$DOCPATH" "$W/common/Library/Fonts"
LINES=""; CHOICES=""; REFS=""; n=0

component() { # root id file
  pkgbuild --analyze --root "$1" "$W/comp.plist" >/dev/null
  # bundle ကို installer က တခြားနေရာ မရွှေ့အောင်
  plutil -replace 0.BundleIsRelocatable -bool NO "$W/comp.plist" >/dev/null 2>&1 || true
  pkgbuild --root "$1" --component-plist "$W/comp.plist" --identifier "$2" --version "$VERSION" \
    --install-location / --ownership recommended "$W/pkgs/$3" >/dev/null
}

# PNG (1024x1024) -> icns
icon() { # png out.icns
  set_dir="$W/icon.iconset"; rm -rf "$set_dir"; mkdir -p "$set_dir"
  for s in 16 32 128 256 512; do
    sips -z $s $s "$1" --out "$set_dir/icon_${s}x${s}.png" >/dev/null
    sips -z $((s*2)) $((s*2)) "$1" --out "$set_dir/icon_${s}x${s}@2x.png" >/dev/null
  done
  iconutil -c icns "$set_dir" -o "$2"
}

# font + preview (အမြဲ install)
for f in "$HERE"/*.ttf "$HERE"/*.otf; do
  [ -e "$f" ] && cp -X "$f" "$W/common/Library/Fonts/"
done
HTML="$W/common/$DOCPATH/index.html"
echo '<!doctype html><meta charset="utf-8"><title>Karen Keyboards</title><body style="background:#fff;font-family:sans-serif"><h1>Karen Keyboards</h1>' > "$HTML"

# keyboard တစ်ခု = component တစ်ခု
for f in "$HERE"/*.keylayout; do
  [ -e "$f" ] || die ".keylayout ဖိုင် မတွေ့ပါ: $HERE"
  n=$((n+1))
  base="$(basename "$f" .keylayout)"
  title="$(sed -n 's/.*<keyboard [^>]*name="\([^"]*\)".*/\1/p' "$f" | head -n 1 | sed "s/&#x0027;/'/g")"
  [ -n "$title" ] || title="$base"
  case "$base" in
    East*|kjp*) lang=kjp ;;
    *West*|Plone*) lang=pwo ;;
    *Sgaw*|Sghaw*) lang=ksw ;;
    *) lang="" ;;
  esac
  langxml=""
  [ -n "$lang" ] && langxml="<key>TISIntendedLanguage</key><string>$lang</string>"
  bid="$PREFIX.keyboardlayout.$base"
  root="$W/kb$n"
  bundle="$root/Library/Keyboard Layouts/Karen-$base.bundle"
  res="$bundle/Contents/Resources"
  mkdir -p "$res"
  # macOS က name ထဲက &#x0027; ကို စာအတိုင်း ပြလို့ ' အဖြစ် ပြောင်း
  LC_ALL=C sed "/<keyboard /s/&#x0027;/'/g" "$f" > "$res/$base.keylayout"
  if [ -e "$HERE/$base.png" ]; then
    icon "$HERE/$base.png" "$res/$base.icns"
  else
    echo "သတိ: $base.png မရှိပါ (icon မပါပါ)"
  fi
  cat > "$bundle/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>$bid</string>
<key>CFBundleName</key><string>$title</string>
<key>CFBundleVersion</key><string>$VERSION</string>
<key>KLInfo_$title</key><dict>
<key>TISInputSourceID</key><string>$bid.layout</string>
$langxml
</dict>
</dict></plist>
EOF
  component "$root" "$bid" "kb$n.pkg"
  if [ -e "$HERE/$base.svg" ]; then
    cp -X "$HERE/$base.svg" "$W/common/$DOCPATH/"
    echo "<h2>$title</h2><img src=\"$base.svg\" style=\"width:100%;max-width:1100px\">" >> "$HTML"
  else
    echo "သတိ: $base.svg မရှိပါ (preview မပါပါ)"
  fi
  LINES="$LINES<line choice=\"kb$n\"/>"
  CHOICES="$CHOICES<choice id=\"kb$n\" title=\"$title\"><pkg-ref id=\"$PREFIX.keyboardlayout.$base\"/></choice>"
  REFS="$REFS<pkg-ref id=\"$PREFIX.keyboardlayout.$base\" version=\"$VERSION\">kb$n.pkg</pkg-ref>"
  echo "ထည့်ပြီး: $base"
done

component "$W/common" "$PREFIX.common" common.pkg

cat > "$W/res/conclusion.html" <<EOF
<!doctype html><meta charset="utf-8"><body style="font-family:-apple-system">
<p>Log out / log in လုပ်ပြီး System Settings → Keyboard → Input Sources → + မှာ keyboard ထည့်ပါ (Others အောက်မှာ ရှိနိုင်ပါတယ်)။</p>
<p>Layout preview: /$DOCPATH/index.html</p>
EOF

cat > "$W/distribution.xml" <<EOF
<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="2">
<title>Karen Keyboards</title>
<conclusion file="conclusion.html" mime-type="text/html"/>
<options customize="allow" require-scripts="false" hostArchitectures="x86_64,arm64"/>
<domains enable_localSystem="true"/>
<choices-outline>$LINES<line choice="common"/></choices-outline>
$CHOICES
<choice id="common" title="Font and preview" visible="false"><pkg-ref id="$PREFIX.common"/></choice>
$REFS
<pkg-ref id="$PREFIX.common" version="$VERSION">common.pkg</pkg-ref>
</installer-gui-script>
EOF

if [ -n "${SIGN_ID:-}" ]; then
  productbuild --distribution "$W/distribution.xml" --resources "$W/res" --package-path "$W/pkgs" --sign "$SIGN_ID" "$OUT"
else
  productbuild --distribution "$W/distribution.xml" --resources "$W/res" --package-path "$W/pkgs" "$OUT"
fi
echo; echo "ပြီးပါပြီ ($n keyboards): $OUT"
