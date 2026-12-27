#!/bin/zsh
# Mole UI
# Action: Export History JSON
# Exports Mole history to the Desktop as JSON.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"

outfile="$HOME/Desktop/mole-history-$(date +%Y%m%d-%H%M%S).json"
mo history --json --limit 200 > "$outfile" 2>/dev/null
/usr/bin/open -R "$outfile"
printf "History JSON exported to %s" "$outfile"
