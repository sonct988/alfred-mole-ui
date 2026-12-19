#!/bin/zsh
# Mole UI
# Action: Terminate the selected CPU/RAM process with SIGTERM

pid="${1:-}"

if [[ "$pid" != <-> ]] || (( pid <= 1 )); then
  print -r -- "Cannot terminate invalid or protected PID: ${pid:-empty}"
  exit 0
fi

process_identity="$(/bin/ps -p "$pid" -o lstart= -o comm= 2>/dev/null)"
command_path="$(/bin/ps -p "$pid" -o comm= 2>/dev/null)"
command_path="${command_path#"${command_path%%[![:space:]]*}"}"

if [[ -z "$command_path" || -z "$process_identity" ]]; then
  print -r -- "Process PID $pid is no longer running"
  exit 0
fi

process_name="${command_path:t}"

if ! /bin/kill -0 "$pid" 2>/dev/null; then
  print -r -- "Cannot terminate $process_name (PID $pid): permission denied"
  exit 0
fi

decision=$(/usr/bin/osascript - "$process_name" "$pid" <<'APPLESCRIPT'
on run argv
  set processName to item 1 of argv
  set processPID to item 2 of argv
  try
    set response to display dialog ("Terminate " & processName & " (PID " & processPID & ")? Unsaved work may be lost.") buttons {"Cancel", "Terminate"} default button "Cancel" cancel button "Cancel" with icon caution giving up after 60
    if button returned of response is "Terminate" then return "go"
  end try
  return "cancel"
end run
APPLESCRIPT
) || exit 0
[[ "$decision" == go ]] || exit 0

if [[ "$(/bin/ps -p "$pid" -o lstart= -o comm= 2>/dev/null)" != "$process_identity" ]]; then
  print -r -- "Process PID $pid has changed. Open Status again."
  exit 0
fi

if ! /bin/kill -TERM "$pid" 2>/dev/null; then
  print -r -- "Could not terminate $process_name (PID $pid)"
  exit 0
fi

for _ in {1..10}; do
  /bin/kill -0 "$pid" 2>/dev/null || break
  /bin/sleep 0.05
done

if /bin/kill -0 "$pid" 2>/dev/null; then
  print -r -- "SIGTERM sent to $process_name (PID $pid)"
else
  print -r -- "Terminated $process_name (PID $pid)"
fi
