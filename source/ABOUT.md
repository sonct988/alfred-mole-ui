# Mole UI

Review cleanup tasks, uninstall apps and monitor your Mac from Alfred.

Requires Alfred 6 with Powerpack, macOS 12 or later and `python3`. Install Mole separately with `brew install mole` and check `mo --version` in Terminal.

## Shortcuts

Type `mo` in Alfred for the menu or use a shortcut and press Return.

| Shortcut | Action |
|---|---|
| `mo c` | Review caches and project files in Clean & Purge |
| `mo u` | Preview apps and related files before uninstalling |
| `mo o` | Preview system optimizations |
| `mo a` | Explore disk usage |
| `mo s` · `mo disk` | Check system activity or storage |
| `mo h` · `mo cfg` · `mo d` | History, configuration and diagnostics |

## Before you confirm

- **Uninstall** remembers **Include personal data**. It starts off. Check the listed files each time.
- **Clean** can select hidden items in a group. Review all paths before moving files to Trash.
- **Empty All Trash** permanently deletes Trash contents on all connected disks.

For the full guide, type `mo cfg` and choose **Open README**.
