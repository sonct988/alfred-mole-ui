#!/bin/zsh
# Mole UI
# Action: Clear Analyze Cache
# Removes Mole analyze cache files only.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/mole"
if [[ ! -d "$cache_dir" || -L "$cache_dir" ]]; then
  printf "No local Mole Analyze cache found"
  exit 0
fi

decision=$(/usr/bin/osascript <<'APPLESCRIPT'
try
  set response to display dialog "Clear Mole CLI’s Analyze cache? Mole will rebuild the cache during future scans." buttons {"Cancel", "Clear Cache"} default button "Cancel" cancel button "Cancel" with icon caution giving up after 60
  if button returned of response is "Clear Cache" then return "go"
end try
return "cancel"
APPLESCRIPT
) || exit 0
[[ "$decision" == go ]] || exit 0

if [[ ! -L "$cache_dir" ]] && find "$cache_dir" -maxdepth 1 -type f \( -name 'overview_sizes.json' -o -name '*.cache' \) -delete; then
  printf "Mole Analyze cache cleared"
else
  printf "Could not clear the Mole Analyze cache"
fi
