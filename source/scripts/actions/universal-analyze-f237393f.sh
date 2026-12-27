#!/bin/zsh
# Mole UI
# Action: Universal Action Analyze
# Runs Mole analyze for the selected Universal Action target.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

notify() {
  /usr/bin/osascript - "$1" <<'APPLESCRIPT'
on run argv
  display notification (item 1 of argv) with title "Mole Analyze"
end run
APPLESCRIPT
}

target="${1:-}"

if [[ -z "$target" ]]; then
  notify "No folder selected"
  exit 0
fi

if [[ -f "$target" ]]; then
  target="$(dirname "$target")"
fi

quoted_target="$(printf "%q" "$target")"
command_to_run="mo analyze $quoted_target"

/usr/bin/osascript - "$command_to_run" <<'APPLESCRIPT'
on run argv
  set commandText to item 1 of argv
  tell application "Terminal"
    activate
    do script commandText
  end tell
end run
APPLESCRIPT
