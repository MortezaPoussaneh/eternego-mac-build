#!/bin/bash
# On a Mac, from a checkout: someone on one release updates to another, the app first and then the
# install script, and each time the ego made before comes back with all her files.
#
#   ci/install-tests/mac-upgrade.sh <from tag> <to tag> <the new Eternego.dmg>     # e.g. v1.3.0 v1.4.0 Eternego.dmg
#
# <from> is the release people have; its dmg comes from the forge. The app is updated as the docs say:
# quit, replaced in Applications, opened again. The install script takes <to> from the forge, so its
# source archive must be there. One who has lived two days under <from> (lived_ego.py) must read back
# as she was. ci/mac-workflow.yml runs this for every signed build, on a candidate before the release.
#
# It prints a `pass` or `FAIL` line per check and exits 1 on any FAIL. Only for a Mac with no Eternego
# of its own: it stops the one that runs, and moves ~/.eternego aside.
#
# Knobs: PORT (5370), OLLAMA_PORT (11434, where fake_ollama.py stands in for her mind).
set -u
FROM="${1:?usage: ci/install-tests/mac-upgrade.sh <from tag> <to tag> <the new Eternego.dmg>}"
TO="${2:?usage: ci/install-tests/mac-upgrade.sh <from tag> <to tag> <the new Eternego.dmg>}"
DMG="${3:?usage: ci/install-tests/mac-upgrade.sh <from tag> <to tag> <the new Eternego.dmg>}"
HERE="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-5370}"; OLLAMA_PORT="${OLLAMA_PORT:-11434}"
FORGE="${ETERNEGO_FORGE:-https://git.eternego.ai}"; REPO="eternego-ai/eternego"
AGENT="gui/$(id -u)/com.eternego"; PLIST="$HOME/Library/LaunchAgents/com.eternego.plist"
APP="$HOME/Applications/Eternego.app"; SOURCE="$HOME/.eternego/source"
WORK="$(mktemp -d)"
FAILED=0

check() { if [ "$2" = 0 ]; then echo "- pass: $1"; else echo "- FAIL: $1"; FAILED=1; fi; }
answers() { curl -fs -m 5 -o /dev/null "http://127.0.0.1:$PORT/ui/"; }
post() { curl -fs -m 120 -X POST -H 'Content-Type: application/json' -d "$2" "http://127.0.0.1:$PORT/api/$1"; }
pid() { launchctl print "$AGENT" 2>/dev/null | awk '$1 == "pid" { print $3; exit }'; }
comes_up() { for _ in $(seq 1 120); do [ -n "$(pid)" ] && [ "$(pid)" != "${1:-}" ] && answers && return 0; sleep 2; done; return 1; }
goes_off() { for _ in $(seq 1 40); do [ -z "$(pid)" ] && ! answers && return 0; sleep 2; done; return 1; }
online() { for _ in $(seq 1 90); do [ -n "$1" ] && post online '{}' | grep -q "$1" && return 0; sleep 2; done; return 1; }
create() {
  post application/create "{\"ego_name\":\"$1\",\"provider_type\":\"local\",\"provider_name\":\"ollama\",\"provider_url\":\"http://127.0.0.1:$OLLAMA_PORT\",\"model_name\":\"stub\"}" \
    | sed -n 's/.*"id": *"\([^"]*\)".*/\1/p'
}
files() { ( cd "$HOME/.eternego/egos/$1" 2>/dev/null && find . -type f | sort ); }
same_files() { # what she had, in <file>, is still there
  files "$1" > "$WORK/now.txt"; GONE="$(comm -23 "$2" "$WORK/now.txt" | tr '\n' ' ')"; [ -s "$2" ] && [ -z "$GONE" ]
}
put_app() { # the app from <dmg> into Applications, in place of the one there
  local rc; mkdir -p "$WORK/mount" "$HOME/Applications"
  hdiutil attach "$1" -nobrowse -readonly -mountpoint "$WORK/mount" >/dev/null || return 1
  rm -rf "${APP:?}"; cp -R "$WORK/mount/Eternego.app" "$HOME/Applications/"; rc=$?
  hdiutil detach "$WORK/mount" >/dev/null; return $rc
}
app_version() { /usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$APP/Contents/Info.plist" 2>/dev/null; }
pep440() { echo "${1#v}" | sed 's/-rc/rc/'; }
clean() { # no Eternego runs or starts, and its home is set aside
  launchctl bootout "$AGENT" 2>/dev/null; pkill -f "Eternego.app/Contents/MacOS/eternego"; goes_off; rm -f "$PLIST"
  [ ! -e "$HOME/.eternego" ] || mv "$HOME/.eternego" "$HOME/.eternego-aside-$(date +%s)"
}
script() { curl -fsSL "$FORGE/repos/$REPO/master/installation/install.sh" | ETERNEGO_VERSION="$1" bash >"/tmp/eternego-mac-upgrade-$2.log" 2>&1; }
script_version() { ( cd /tmp && "$SOURCE/.venv/bin/python" -c 'import importlib.metadata as m; print(m.version("eternego"))' ); }
lived() { ( cd "$WORK" && ETERNEGO_HOME="$WORK/lived" "$SOURCE/.venv/bin/python" "$HERE/lived_ego.py" "$1" "$WORK/lived.json" 2>"/tmp/eternego-mac-upgrade-lived-$1.log" ); }

python3 -I "$HERE/fake_ollama.py" --port "$OLLAMA_PORT" >/dev/null 2>&1 & OLLAMA=$!
trap 'kill $OLLAMA 2>/dev/null' EXIT
for _ in $(seq 1 60); do curl -fs -m 5 -o /dev/null "http://127.0.0.1:$OLLAMA_PORT/" && break; sleep 1; done
clean

echo "## The app"
curl -fsSL "$FORGE/releases/$REPO/$FROM/Eternego.dmg" -o "$WORK/from.dmg" \
  && [ "$(shasum -a 256 "$WORK/from.dmg" | cut -c1-64)" = "$(curl -fsSL "$FORGE/releases/$REPO/$FROM/Eternego.dmg.sha256" | cut -c1-64)" ]
rc=$?; check "$FROM's dmg comes from the forge and matches its sha256" $rc
put_app "$WORK/from.dmg"; rc=$?; v="$(app_version)"
check "$FROM is in Applications (says ${v:-nothing})" "$([ $rc = 0 ] && [ "$v" = "$(pep440 "$FROM")" ]; echo $?)"
open "$APP"; comes_up; check "opened, launchd runs her" $?
ELDER="$(create Elder)"; online "$ELDER"; check "an ego is created and comes online (${ELDER:-none})" $?
files "$ELDER" > "$WORK/app-before.txt"
asked="$(osascript -l JavaScript -e 'ObjC.import("AppKit"); var apps = $.NSRunningApplication.runningApplicationsWithBundleIdentifier("ai.eternego.eternego"); for (var i = 0; i < apps.count; i++) apps.objectAtIndex(i).terminate; apps.count')"
goes_off; rc=$?; check "asked to quit, she is off (${asked:-0} asked)" $rc
put_app "$DMG"; rc=$?; v="$(app_version)"
check "$TO takes its place (says ${v:-nothing})" "$([ $rc = 0 ] && [ "$v" = "$(pep440 "$TO")" ]; echo $?)"
open "$APP"; comes_up; check "opened again, launchd runs her, where she was, on $PORT" $?
online "$ELDER"; check "she comes online" $?
same_files "$ELDER" "$WORK/app-before.txt"; rc=$?; check "every file of hers is there ($(wc -l < "$WORK/app-before.txt" | tr -d ' ') files${GONE:+; gone: $GONE})" $rc
YOUNGER="$(create Younger)"; online "$YOUNGER" && online "$ELDER"; check "a second ego is created and lives beside her" $?
cp "$HOME/.eternego/logs/"*.log "$WORK/" 2>/dev/null; ! grep -q Traceback "$WORK"/*.log; check "nothing it logged is a traceback" $?

echo "## The install script"
clean
script "$FROM" from; rc=$?; v="$(script_version)"
check "$FROM installs (exit $rc, version ${v:-none})" "$([ $rc = 0 ] && [ "$v" = "$(pep440 "$FROM")" ]; echo $?)"
comes_up; check "launchd runs her" $?
ELDER="$(create Elder)"; online "$ELDER"; check "an ego is created and comes online (${ELDER:-none})" $?
files "$ELDER" > "$WORK/script-before.txt"
lived live; check "another has lived two days and a night" $?
before="$(pid)"; script "$TO" to; rc=$?; v="$(script_version)"
check "$TO installs over the running one (exit $rc, version ${v:-none})" "$([ $rc = 0 ] && [ "$v" = "$(pep440 "$TO")" ]; echo $?)"
comes_up "$before"; check "a new one runs, on $PORT" $?
online "$ELDER"; check "she comes online" $?
same_files "$ELDER" "$WORK/script-before.txt"; rc=$?; check "every file of hers is there ($(wc -l < "$WORK/script-before.txt" | tr -d ' ') files${GONE:+; gone: $GONE})" $rc
echo "of the one who has lived:"
lived check; check "she reads back as she was, thinks, acts and sleeps" $?
clean
echo DONE
exit $FAILED
