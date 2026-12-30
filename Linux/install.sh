#!/bin/sh
# Karen keyboards (m17n) - Arch / Fedora-RHEL / Debian, any desktop.
#   double-click -> Run, or: sh install.sh   (menu of every *.mim next to this script)
#   sh install.sh --remove   remove those keyboards again
HERE="$(cd "$(dirname "$0")" && pwd)"
M17N="$HOME/.m17n.d"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}"
PROFILE="$CONF/fcitx5/profile"
STATE="$CONF/karen-keyboards"

# double-clicked without a terminal: open one
if [ ! -t 0 ] && [ -z "${KAREN_TERM:-}" ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
  export KAREN_TERM=1
  for t in konsole gnome-terminal ptyxis xfce4-terminal xterm; do
    command -v $t >/dev/null 2>&1 || continue
    case $t in gnome-terminal|ptyxis) exec $t -- sh "$HERE/install.sh" "$@" ;; xfce4-terminal) exec $t -x sh "$HERE/install.sh" "$@" ;; *) exec $t -e sh "$HERE/install.sh" "$@" ;; esac
  done
fi
pause() { [ -t 0 ] && { printf '\nEnter နှိပ်ပါ...'; read -r _; }; }
die() { echo "ERROR: $*" >&2; pause; exit 1; }
[ "$(id -u)" -ne 0 ] || die "sudo မခံဘဲ run ပါ:  sh install.sh"

# "lang name" from the (input-method lang name) line
header() { sed -n 's/.*(input-method[[:space:]]\{1,\}\([^[:space:])]*\)[[:space:]]\{1,\}\([^[:space:])]*\).*/\1 \2/p' "$1" | head -n 1; }

ALL=""
for f in "$HERE"/*.mim; do
  [ -e "$f" ] || continue
  h="$(header "$f")"
  [ -n "$h" ] || { echo "skip: $f"; continue; }
  case "${f##*/}" in *" "*) echo "skip (space in name): $f"; continue ;; esac
  ALL="$ALL ${f##*/}"
done
[ -n "$ALL" ] || die ".mim ဖိုင် မတွေ့ပါ: $HERE"

FILES="$ALL"
if [ "${1:-}" != "--remove" ]; then
  echo; echo "ထည့်မယ့် keyboard တွေကို ရွေးပါ:"
  i=0; for f in $ALL; do i=$((i+1)); d="$(sed -n 's/.*(description[[:space:]]*"\([^"]*\).*/\1/p' "$HERE/$f" | head -n 1)"; echo "  $i) $f  -  $d"; done
  printf 'နံပါတ်များ (space နဲ့ခြား) / Enter = အကုန်: '; read -r sel || sel=""
  if [ -n "$sel" ]; then
    FILES=""; i=0
    for f in $ALL; do i=$((i+1)); for n in $sel; do [ "$n" = "$i" ] && FILES="$FILES $f"; done; done
    [ -n "$FILES" ] || die "ရွေးထားတာ မရှိပါ"
  fi
fi
IDS=""
for f in $FILES; do h="$(header "$HERE/$f")"; IDS="$IDS ${h% *}:${h#* }"; done

# distro: detected, but you can change it
if command -v pacman >/dev/null 2>&1; then DEF=3; elif command -v dnf >/dev/null 2>&1; then DEF=2; else DEF=1; fi
DIST=$DEF
if [ "${1:-}" != "--remove" ]; then
  printf '\nLinux distro အုပ်စု:\n  1) Debian - Ubuntu, Mint (apt)\n  2) RHEL - Fedora, Rocky (dnf)\n  3) Arch - Manjaro, EndeavourOS (pacman)\nရွေးပါ [%s]: ' "$DEF"
  read -r c || c=""; DIST=${c:-$DEF}
fi

# GNOME works best with IBus; everything else (Plasma, XFCE, ...) with Fcitx5.
# Arch has no ibus-m17n in its repos, so it always uses Fcitx5.
FW=fcitx5
case "${XDG_CURRENT_DESKTOP:-}" in *GNOME*) [ "$DIST" = 3 ] || FW=ibus ;; esac

# add/remove our entries in the GNOME input source list
gnome_sources() {
  command -v gsettings >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1 || return 1
  python3 - "$1" $IDS <<'PY'
import ast, subprocess, sys
mode, ids = sys.argv[1], sys.argv[2:]
key = ["org.gnome.desktop.input-sources", "sources"]
out = subprocess.check_output(["gsettings", "get"] + key, text=True).strip()
cur = ast.literal_eval(out.replace("@a(ss) ", ""))
ours = [("ibus", "m17n:" + i) for i in ids]
cur = [s for s in cur if s not in ours]
if mode == "add":
    cur = (cur or [("xkb", "us")]) + ours
subprocess.check_call(["gsettings", "set"] + key + [str(cur) if cur else "[]"])
PY
}

# add/remove our entries in the first Fcitx5 group. Fcitx5 must be stopped.
fcitx_profile() {
  mkdir -p "$CONF/fcitx5"
  [ -s "$PROFILE" ] || printf '[Groups/0]\nName=Default\nDefault Layout=us\nDefaultIM=keyboard-us\n\n[Groups/0/Items/0]\nName=keyboard-us\nLayout=\n\n[GroupOrder]\n0=Default\n' > "$PROFILE"
  cp "$PROFILE" "$PROFILE.bak"
  awk -v mode="$1" -v ids="$IDS" -v layouts="$(system_layouts)" '
    BEGIN { n = split(ids, a, " "); for (i = 1; i <= n; i++) { gsub(":", "_", a[i]); ours["m17n_" a[i]] = 1; order[i] = "m17n_" a[i] } }
    /^\[/ { s++; head[s] = $0; next }
    s && NF { body[s] = body[s] $0 "\n"; if ($0 ~ /^Name=/) name[s] = substr($0, 6) }
    END {
      c = 0
      for (i = 1; i <= s; i++) {
        if (head[i] ~ /^\[Groups\/0\/Items\//) { if (!(name[i] in ours)) item[c++] = body[i] }
      }
      if (mode == "add") {
        k = 0; for (j = 0; j < c; j++) { split(item[j], p, "\n"); if (!(p[1] in seen)) { seen[p[1]] = 1; item[k++] = item[j]; have[substr(p[1], 6)] = 1 } } c = k
        m = split(layouts, L, " "); for (i = 1; i <= m; i++) if (!(L[i] in have) && !(have[L[i]]++)) item[c++] = "Name=" L[i] "\nLayout=\n"
      }
      if (mode == "add") for (i = 1; i <= n; i++) item[c++] = "Name=" order[i] "\nLayout=\n"
      for (i = 1; i <= s; i++) {
        if (head[i] ~ /^\[Groups\/0\/Items\//) continue
        printf "%s\n%s\n", head[i], body[i]
        if (head[i] == "[Groups/0]") for (j = 0; j < c; j++) printf "[Groups/0/Items/%d]\n%s\n", j, item[j]
      }
    }' "$PROFILE.bak" > "$PROFILE"
}

plasma_wayland() { case "${XDG_CURRENT_DESKTOP:-}" in *KDE*) [ "${XDG_SESSION_TYPE:-}" = wayland ] ;; *) return 1 ;; esac; }
kw() { K=kwriteconfig6; command -v $K >/dev/null 2>&1 || K=kwriteconfig5; $K "$@"; }
reload_kde() { command -v dbus-send >/dev/null 2>&1 && dbus-send --session --type=signal /Layouts org.kde.keyboard.reloadConfig 2>/dev/null; }

# English must be the first (default) Plasma layout; others such as Burmese are kept after it
plasma_layouts() {
  [ -f "$CONF/kxkbrc" ] && [ ! -f "$CONF/kxkbrc.karen-bak" ] && cp "$CONF/kxkbrc" "$CONF/kxkbrc.karen-bak"
  l="$(sed -n 's/^LayoutList=//p' "$CONF/kxkbrc" 2>/dev/null)"
  v="$(sed -n 's/^VariantList=//p' "$CONF/kxkbrc" 2>/dev/null)"
  set -- $(awk -v l="$l" -v v="$v" 'BEGIN { n = split(l, a, ","); split(v, b, ","); L = "us"; V = ""
    for (i = 1; i <= n; i++) if (a[i] != "us" && !((a[i] "/" b[i]) in s)) { s[a[i] "/" b[i]] = 1; L = L "," a[i]; V = V "," b[i] }
    print L, "v=" V }')
  kw --file kxkbrc --group Layout --key LayoutList "$1"
  kw --file kxkbrc --group Layout --key VariantList "${2#v=}"
  kw --file kxkbrc --group Layout --key DisplayNames --delete
  kw --file kxkbrc --group Layout --key Use true
  reload_kde
}

# the keyboard layouts you already use (e.g. us, mm), as Fcitx5 names
system_layouts() {
  if plasma_wayland; then echo keyboard-us; return; fi
  l="$(sed -n 's/^LayoutList=//p' "$CONF/kxkbrc" 2>/dev/null)"
  v="$(sed -n 's/^VariantList=//p' "$CONF/kxkbrc" 2>/dev/null)"
  if [ -n "$l" ]; then
    awk -v l="$l" -v v="$v" 'BEGIN { n = split(l, a, ","); split(v, b, ","); for (i = 1; i <= n; i++) printf "keyboard-%s%s ", a[i], (b[i] != "" ? "-" b[i] : "") }'
    return
  fi
  { command -v gsettings >/dev/null 2>&1 && gsettings get org.gnome.desktop.input-sources sources 2>/dev/null |
    grep -o "'xkb', '[^']*'" | cut -d"'" -f4 | tr '+' '-' | sed 's/^/keyboard-/'; } | tr '\n' ' '
}

# Ask the running Fcitx5 to add/remove our keyboards. It saves the profile itself,
# so a later restart or logout cannot overwrite the change.
fcitx_dbus() {
  command -v gdbus >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1 || return 1
  python3 - "$1" "$(system_layouts)" $IDS <<'PY'
import ast, subprocess, sys, time
mode, layouts, ids = sys.argv[1], sys.argv[2].split(), sys.argv[3:]
def call(method, *args):
    cmd = ["gdbus", "call", "--session", "--dest", "org.fcitx.Fcitx5", "--object-path", "/controller",
           "--method", "org.fcitx.Fcitx.Controller1." + method] + list(args)
    out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
    return ast.literal_eval(out.replace("@a(ss) ", ""))
for _ in range(20):
    try:
        group = call("CurrentInputMethodGroup")[0]
        break
    except subprocess.CalledProcessError:
        time.sleep(0.5)
else:
    sys.exit(1)
layout, items = call("InputMethodGroupInfo", group)
ours = ["m17n_" + i.replace(":", "_") for i in ids]
items = [x for x in dict.fromkeys(items) if x[0] not in ours]
if mode == "add":
    have = [x[0] for x in items]
    items += [(x, "") for x in layouts if x not in have]
    if not items:
        items = [("keyboard-us", "")]
    items += [(x, "") for x in ours]
call("SetInputMethodGroupInfo", group, layout or "us", str(items))
call("Save")
saved = [x[0] for x in call("InputMethodGroupInfo", group)[1]]
print("Keyboard စာရင်း:", ", ".join(saved))
sys.exit(1 if mode == "add" and any(x not in saved for x in ours) else 0)
PY
}

stop_fcitx() { command -v fcitx5-remote >/dev/null 2>&1 && fcitx5-remote -e >/dev/null 2>&1; sleep 1; }

# keyboard preview (svg) for the app menu
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
PREVIEW="$DATA/karen-keyboards"
PREVIEW_APP="$DATA/applications/karen-keyboard-preview.desktop"

preview_add() {
  mkdir -p "$PREVIEW" "$DATA/applications"
  for f in $FILES; do
    [ -f "$HERE/${f%.mim}.svg" ] && cp "$HERE/${f%.mim}.svg" "$PREVIEW/"
  done
  {
    echo '<!doctype html><meta charset="utf-8"><title>Karen Keyboard Preview</title><body style="background:#fff;color:#111;font-family:sans-serif">'
    for s in "$PREVIEW"/*.svg; do
      [ -e "$s" ] || continue
      n="${s##*/}"
      echo "<h2>${n%.svg}</h2><img src=\"$n\" style=\"width:100%;max-width:1100px\">"
    done
  } > "$PREVIEW/index.html"
  printf '[Desktop Entry]\nType=Application\nName=Karen Keyboard Preview\nExec=xdg-open "%s"\nIcon=input-keyboard\nCategories=Utility;\n' "$PREVIEW/index.html" > "$PREVIEW_APP"
}

if [ "${1:-}" = "--remove" ]; then
  rm -f "$PREVIEW_APP"; rm -rf "$PREVIEW"
  for f in $FILES; do rm -f "$M17N/$f"; done
  gnome_sources remove 2>/dev/null
  if [ -f "$PROFILE" ]; then fcitx_dbus remove || { stop_fcitx; fcitx_profile remove; }; fi
  rm -f "$CONF/environment.d/90-karen-ime.conf" "$CONF/autostart/karen-ibus.desktop"
  # undo only what install.sh itself added
  [ -f "$STATE/autostart" ] && rm -f "$CONF/autostart/org.fcitx.Fcitx5.desktop"
  if [ -f "$CONF/kxkbrc.karen-bak" ]; then mv "$CONF/kxkbrc.karen-bak" "$CONF/kxkbrc"; reload_kde; fi
  if [ -f "$STATE/kwin-prev" ]; then
    prev="$(cat "$STATE/kwin-prev")"
    if [ -n "$prev" ]; then kw --file kwinrc --group Wayland --key InputMethod "$prev"
    else kw --file kwinrc --group Wayland --key InputMethod --delete; fi
  fi
  rm -rf "$STATE"
  command -v fcitx5 >/dev/null 2>&1 && ! fcitx5-remote >/dev/null 2>&1 && (fcitx5 -d >/dev/null 2>&1)
  echo "ဖယ်ပြီးပါပြီ။ logout/login လုပ်ပါ။"; pause; exit 0
fi

echo "Framework: $FW"
if [ "$DIST" = 3 ]; then
  sudo pacman -S --needed --noconfirm fcitx5 fcitx5-configtool fcitx5-gtk fcitx5-qt fcitx5-m17n m17n-db python ||
    die "install မရပါ။ 'sudo pacman -Syu' လုပ်ပြီး ပြန် run ပါ။"
elif command -v dnf >/dev/null 2>&1; then
  if [ "$FW" = ibus ]; then PKGS="ibus-m17n"; else PKGS="fcitx5 fcitx5-m17n fcitx5-configtool fcitx5-gtk fcitx5-qt fcitx5-autostart"; fi
  grep -q '^ID=fedora' /etc/os-release 2>/dev/null || sudo dnf install -y epel-release
  if ! sudo dnf install -y $PKGS; then
    [ "$FW" = fcitx5 ] || die "ibus-m17n install မရပါ။"
    echo "Fcitx5 မရလို့ IBus ကို သုံးပါမယ်"
    FW=ibus
    sudo dnf install -y ibus ibus-m17n || die "ibus-m17n install မရပါ။"
    echo "Input Method autostart: ~/.config/autostart/karen-ibus.desktop"
    mkdir -p "$CONF/autostart"
    printf '[Desktop Entry]\nType=Application\nName=IBus\nExec=ibus-daemon -drx\n' > "$CONF/autostart/karen-ibus.desktop"
  fi
elif [ "$DIST" = 1 ]; then
  if [ "$FW" = ibus ]; then PKGS="ibus-m17n"; else PKGS="fcitx5 fcitx5-m17n fcitx5-config-qt"; fi
  sudo apt-get update
  sudo apt-get install -y $PKGS || die "install မရပါ။"
  if [ "$FW" = fcitx5 ]; then
    for p in gtk3 gtk4 qt5 qt6; do sudo apt-get install -y fcitx5-frontend-$p >/dev/null 2>&1; done
  fi
else
  die "1, 2, 3 ထဲက ရွေးပါ။"
fi

mkdir -p "$M17N"
for f in $FILES; do cp "$HERE/$f" "$M17N/" || die "copy မရပါ: $f"; done
preview_add

if [ "$FW" = ibus ]; then
  ibus write-cache >/dev/null 2>&1; ibus restart >/dev/null 2>&1
  gnome_sources add || echo "Settings > Keyboard > Input Sources မှာ ကိုယ်တိုင်ထည့်ပါ။"
else
  mkdir -p "$CONF/environment.d" "$CONF/autostart"
  ENVF="$CONF/environment.d/90-karen-ime.conf"
  echo 'XMODIFIERS=@im=fcitx' > "$ENVF"
  [ "${XDG_SESSION_TYPE:-}" = wayland ] || printf 'GTK_IM_MODULE=fcitx\nQT_IM_MODULE=fcitx\n' >> "$ENVF"
  DESK=/usr/share/applications/org.fcitx.Fcitx5.desktop
  case "${XDG_CURRENT_DESKTOP:-}" in
    *KDE*)
      if [ "${XDG_SESSION_TYPE:-}" = wayland ]; then
        K=kwriteconfig6; command -v $K >/dev/null 2>&1 || K=kwriteconfig5
        R=kreadconfig6; command -v $R >/dev/null 2>&1 || R=kreadconfig5
        mkdir -p "$STATE"
        [ -f "$STATE/kwin-prev" ] || $R --file kwinrc --group Wayland --key InputMethod > "$STATE/kwin-prev" 2>/dev/null
        $K --file kwinrc --group Wayland --key InputMethod "$DESK"
        plasma_layouts
        command -v dbus-send >/dev/null 2>&1 && dbus-send --session --dest=org.kde.KWin /KWin org.kde.KWin.reconfigure 2>/dev/null
      fi ;;
  esac
  if [ -f "$DESK" ] && [ ! -f "$CONF/autostart/org.fcitx.Fcitx5.desktop" ]; then
    mkdir -p "$STATE" && touch "$STATE/autostart"
    cp "$DESK" "$CONF/autostart/"
  fi
  (fcitx5 -rd >/dev/null 2>&1); sleep 3
  fcitx_dbus add || { echo "D-Bus နဲ့ မရလို့ profile ကို တိုက်ရိုက်ရေးပါမယ်"; stop_fcitx; fcitx_profile add; (fcitx5 -d >/dev/null 2>&1); }
fi

# verify every selected engine
if [ "$FW" = ibus ]; then
  sleep 2; LIST="$(ibus list-engine 2>/dev/null)"; PRE="m17n:"; SEP=":"
else
  sleep 1
  LIST="$(gdbus call --session --dest org.fcitx.Fcitx5 --object-path /controller --method org.fcitx.Fcitx.Controller1.AvailableInputMethods 2>/dev/null)"; PRE="m17n_"; SEP="_"
fi
n=0; t=0; MISSING=""
for i in $IDS; do
  e="$PRE${i%:*}$SEP${i#*:}"; t=$((t+1))
  if printf '%s' "$LIST" | grep -qw "$e"; then n=$((n+1)); else MISSING="$MISSING $e"; fi
done
echo; echo "Engine $n/$t ပေါ်တယ်"
{ date; echo "distro=$DIST fw=$FW desktop=${XDG_CURRENT_DESKTOP:-?} session=${XDG_SESSION_TYPE:-?}"
  echo "wanted:$IDS"; echo "missing:$MISSING"; ls -l "$M17N"
  [ "$DIST" = 3 ] && pacman -Q fcitx5 fcitx5-m17n m17n-lib m17n-db
  cat "$PROFILE"; } > "$HERE/karen-install.log" 2>&1
[ -z "$MISSING" ] || echo "မပေါ်သေးတာ:$MISSING  (logout/login လုပ်ပြီး ပြန်စစ်ပါ)"
echo "ပြီးပါပြီ။ logout/login လုပ်ပါ (သို့ reboot)။"
[ "$FW" = fcitx5 ] && { echo "ကရင်: Plasma layout ကို English ထားပြီး Ctrl+Space"; plasma_wayland && echo "မြန်မာ: Meta+Alt+K (သို့) taskbar က layout icon"; } || echo "keyboard ပြောင်းရန်: Super+Space"
pause
