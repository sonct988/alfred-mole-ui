# Mole UI

Mole UI is a unified Alfred workflow for the Mole CLI. It keeps one keyword, `mo`, while splitting the canvas into readable modules for Status, Analyze, Clean, Optimize, Uninstall, History, Config, and Diagnostics. Status groups internal and external storage. The classic volume browser remains available.

## 1. Install Mole CLI first

Requires Alfred 6 with Powerpack and macOS 12 or later. Install Mole separately.

Install Mole with Homebrew:

```bash
brew install mole
```

Then confirm the command is available:

```bash
mo --version
mo --help
```

Mole project page: https://github.com/tw93/mole

## 2. Basic usage

Open Alfred and type `mo`. The main menu appears immediately. You can either select a module or type a short alias.

- `mo status` or `mo s`, then Return: open the Status dashboard for CPU, memory, startup disk, network and power. The classic overview rows are available in the same result list.
- `mo disk` or `mo storage`, then Return: open Status with storage. Type `mo disk <name>` for the classic volume search.
- `mo analyze` or `mo a`: open the Analyze dashboard. Use ⌘R to refresh or use the Finder actions for a specific item.
- `mo clean` or `mo c`: open Clean & Purge to scan and review paths.
- `mo optimize` or `mo o`: open the Optimize dashboard to preview and apply tasks.
- `mo uninstall` or `mo u`: choose **Open Uninstall Dashboard** to review files or **Uninstall in Terminal…** when CLI prompts are needed.
- `mo history` or `mo h`: Mole history, logs, exported JSON, and copied deletion paths.
- `mo config` or `mo cfg`: Clean and Optimize whitelists, the raw Clean list and workflow files.
- `mo diagnostics` or `mo d`: CLI setup, updates, PATH, command help, debug previews and the Analyze cache reset.

Status uses Mole's JSON snapshot for hardware, memory, storage, power draw, network and top processes. The window requests a full refresh every five seconds. Use ⌘R for a manual refresh or ⌘T for Terminal. The appearance button opens a menu with Auto (macOS), Light and Dark. Alfred saves this preference for all five tabs in the same window. Status shows the update time in the footer.

CPU shows a one-second sample with P/E contributions to the total. Load averages cover 1, 5 and 15 minutes. Swap compares used space with currently allocated swap. Storage groups Mole's disk inventory and excludes disk images. Hover capacity for mount details. R/W measures system block-device throughput during collection.

When starting the console, the keyword chooses the first tab. Use the tab bar while the window is open. Close with ⌘W before launching another target.

Use `mo u` to open Uninstall or `mo uninstall` for the Dashboard and Terminal choices. Select Name, App (source), Size, Last Used or Installed to sort. Click the same heading again to reverse direction. Last Used reads Spotlight. Installed prefers a package receipt and falls back to the date added. Missing dates sort last. App versions come from Info.plist. Use ↑/↓ in the list to move the highlight, Space to toggle a checkbox and F or ⌘F to search. Change page size with the control on the right.

**Preview files…** runs a dry run. Leave **Include personal data** unchecked to keep personal data. **Uninstall…** starts a new background Mole session within five minutes of preview. Read the updated plan, then choose **Cancel** or **Confirm removal** and approve the dialog. The live question expires after 90 seconds. No keystroke approves removal until the user confirms. Ambiguous names, different app paths and unsupported prompts block confirmation. A successful result requires the app paths to be gone. After a successful removal with **Include personal data**, a read-only check reports remaining items at common bundle-ID locations, including WebKit caches. It cannot identify every shared or renamed file. Check app status before retrying a partial or unverified result. Inventory sessions are stored in the local workflow cache for up to an hour before the next scan clears them.

### Analyze and Clean

Use `mo a` to scan the startup disk with `mo analyze --json /`. Partial means some usage is missing. Use **Volumes** to choose another disk. Opening the console starts a new scan, but Mole can reuse cached subfolder sizes. Press **⌘R** or click the refresh icon to scan the current folder or disk with an empty temporary cache. This resets the checkboxes. On Volumes the same shortcut refreshes the list only. The original CLI cache is preserved. A fresh scan can still be partial.

For a custom target, select one file or folder in Finder, open Alfred Universal Actions and choose **Analyze with Mole**. A file opens its parent with the row highlighted if returned by Mole. Close an existing console first. **Analyze in Terminal with Mole** keeps the classic route.

Select a folder in the list or proportional treemap. Small areas are grouped to keep the map legible. Use the breadcrumb to navigate back, or right-click an entry for Copy Path, Open in Finder or **Move to Trash…**. The last action reviews only the clicked item, independent of other checks. A file opens its location. Use the checkboxes to select items within one folder. Changing folders starts a new selection.

Open **Clean & Purge** with `mo clean`, `mo c`, `mo purge`, `mo p`. Save open work first. Check **Protected paths** and edit saved exclusions with `mo clean --whitelist` before scanning.

- **Scan for cleanup** runs `mo clean --dry-run` and refreshes clean-list.txt. The CLI estimate is separate from **Additional**, which excludes overlapping paths. Local measurements include browser profiles, selected sandbox caches, app logs, pending updates, AI and developer caches, possible leftovers from app inventory and Mole uninstall records and installers at least 14 days old in Downloads or Desktop.
- Clean, disk storage and Analyze display decimal units (1 GB = 1,000,000,000 bytes). Hover over a group to see its size in bytes. Local measurements use allocated blocks. CLI estimates may already be rounded. Review totals use the same units. Mole 1.77 can also report the scan duration in Analyze.
- Clean groups and their contents are sorted A–Z. The vertical guides follow the open branches, with one guide for a subgroup and two for its items. Expand a group, then expand a browser, app or other source when it has its own section. Each expanded list starts with up to 30 rows. **Show N more** adds up to 50 rows at a time. The filter searches categories, names and paths across the scan, including rows beyond the current page.
- Use the group, section or row checkbox to select items. Group and section checkboxes include eligible hidden rows, and the footer counts any selected rows outside the visible list. A dash shows a partial selection. Locked paths stay unavailable. Select rows marked **Quit** individually.
- **Protected** means a Mole exclusion applies. **In use** means an app or file was detected. Quit related apps before rescanning. **Socket present** protects active services. **Policy error**, **App check error**, **File check error** and **Path check error** identify incomplete verification. Rescan after checking access. A failed shared check can still lock all rows.
- Fontconfig and Goodmeet helper caches are individual choices when idle and permitted. Built-in and saved exclusions apply. Mole 1.77 can report Obsidian and Arduino caches when idle.
- **Purge · Project artifacts** runs `mo purge --dry-run` with private temporary settings. It uses local project folders under your home in `~/.config/mole/purge_paths` or common locations such as Documents/GitHub when that file is absent. Select individual node_modules with a package manifest and lockfile or Swift .build folders with Package.swift. Review local changes first. Dependencies may need rebuilding. Other reported builds stay locked.
- **Aerial videos** lists individual UUID-named movies in `~/Library/Application Support/com.apple.wallpaper/aerials/videos`. This explicit option overrides the general wallpaper exclusion for those files alone. Saved exclusions still apply. macOS may download videos again. Change the screen saver before selecting an active video.
- **Select recommended** replaces all checks, including hidden rows. The starting point is the latest successful `mo clean --dry-run` report. Eligible items include recognised regenerable caches, such as Zalo Cache_Data and macOS Help cache data, and standard logs and diagnostic reports at least 24 hours old. The age limit applies to logs. Older diagnostics can still help troubleshoot problems.
- The new choices cover macOS Help indexes, completed Homebrew bottles and manifests, the current user's Clang module cache, UUID-named Geod temp items and Messages preview cache buckets. Original Messages attachments stay outside this scope. Builds, running services, open files and policy checks can prevent selection. Caches may require rebuilding or downloading again.
- **Quit** beside a row means a recognised desktop app is running. Check the rows you want and click **Review & quit…**. Save your work. **Skip** excludes that app. **Quit** requests a normal exit. The workflow rechecks the files and excludes busy or replaced items. If you cancel the final move, already closed apps stay closed. No system services are terminated. Unrecognised apps stay locked when in use.
- The specific OrbStack NFS warning for `~/OrbStack` leaves unrelated local checks available. This mount stays excluded. Other incomplete file checks remain blocking. `targets.py` defines the extra cache rules. `quit_apps.py` maps approved paths to apps and `quit-app.js` requests permission through macOS.
- Only exact cache locations qualify. The workflow checks descendants for links, mounts, sockets, ownership, sensitive files and changes. Unknown or oversized trees stay out of quick selection. If an app, file or rule changes, a new preview may be required. Extra scans, projects, service worker data, videos, installers, leftovers, system data and Trash stay out of recommendations.
- The workflow uses the locally installed Mole CLI. Its Clean report, Purge output and protection functions are integration points. After upgrading Mole, check a preview before confirming. New or unrecognised paths do not automatically become recommended. The 1.0.0 release was verified with Mole CLI 1.77.0.
- The Trash review lists every selected path, including hidden rows. If any selected item is a `CacheStorage` folder, review the offline data warning and confirm with **Move including offline data**. Quick selection, review and confirmation check activity, exclusions, file identity and the five-minute scan lifetime.
- **Possible app leftovers** compares local app and extension identifiers, Spotlight and removal records. An app can still exist on another disk. Review matches in Finder. The workflow leaves these paths locked, including shared containers.
- Older Homebrew kegs and nested dependencies missed by Mole are for inspection only. Check Homebrew with `brew cleanup -n`. Supplemental project discovery covers up to five levels within configured roots. A 6-second or 12,000-directory limit marks the group partial.
- **System data** and **Managed by macOS** show readable log, Spotlight and CloudKit sizes. **Manage separately** opens OrbStack or LM Studio. These groups and Trash are excluded from Additional. Missing permissions can leave sizes unavailable.
- **Trash** shows local usage. Expand it and choose **Review Trash** to inspect in Finder. **Empty All Trash** requires a separate confirmation within one minute. Finder permanently empties all Trash including connected volumes, regardless of selection. Automation permission may be required. Normal Clean never empties Trash.
- `clean_groups.py` renders the sorted groups, pages and selection counts. The bundle scripts `inventory.py`, `recommended.py`, `care.py` and `selection.py` contain discovery rules, quick eligibility, active-use checks and final verification.
- Locks indicate protection, detected use or review-only data. Close apps and rescan. **Partial scan** means a check was incomplete. Inspect the affected groups and check Alfred permissions in macOS Privacy & Security. The additional safety check requires Homebrew Mole. Rescan after five minutes or after changing rules. Review and confirmation recheck activity and selection. Clean debug previews are in Diagnostics. Whitelist and the raw Clean list are in Config.


**Move to Trash** in Clean and Analyze requires the macOS `/usr/bin/trash` utility. Review the exact list and confirm. System paths, app bundles, links, mount points and changed items are restricted. Analyze offers eligible items under your home folder and mounted disks. Folders include their contents. Space is reclaimed when the Trash is emptied.

Use `mo o` to open Optimize. **Preview tasks** runs `mo optimize --dry-run`. Check skipped and failed tasks. A successful preview with pending tasks enables **Apply optimizations…** for five minutes. Confirm to run Mole again against the current system. Changing the executable or optimization whitelist invalidates the review. No passwords are accepted in the UI.

If **Manual steps** appears, follow the instructions at the top of the report. Retry timeouts. If System Events access fails, check System Settings → Privacy & Security → Automation. Review broken entries in General → Login Items & Extensions. To manage exclusions manually, use `mo optimize --whitelist` and preview again. Those settings persist for Alfred and the CLI. The workflow leaves them unchanged.

### Interface regression checks

Keep menus 8 points below their controls at minimum and restored widths. Native pickers and popup menus previously obscured their triggers. Use the same anchored menu layer for all tabs. Theme choices use only SF Symbols with tooltips and accessibility labels. Check Escape, outside click, search insets, appearance persistence and preview visibility before release.

In the classic disk usage view:

- Enter: browse the selected volume in Alfred.
- `⌥ Enter`: open the selected volume in Finder.
- `⌘ Enter`: open the Mole disk analyzer.
- `⇧ Enter`: open the full `mo status` output in Terminal.

The view reads mounted-volume capacity from macOS and displays free space, used space, total capacity, percentage free, and the mount path. It does not depend on the separate Disk Usage workflow or its bundled executable.

In the CPU and RAM process views:

- Enter to review the application and PID. Confirm to send SIGTERM.
- `⌥ Enter`: open the full `mo status` output in Terminal.
- Protected processes and processes owned by another user cannot be selected for termination.
- Continue typing to filter by app name, for example `mo status cpu zalo` or `mo status ram chatgpt`.

CPU and RAM usage is grouped by the responsible app, including helper processes. The displayed PID is the responsible process contributing the most usage in that group, so terminating it may close the whole app. This follows the useful process-action concept from `de.chris-grieser.atop`, but Mole has its own readable implementation and does not require the atop workflow to be installed.

The status overview uses lightweight native macOS metrics and does not run the slower full `mo status --json` collector. Process names and PID grouping are loaded lazily only inside CPU/RAM views.

## 3. Screenshots

See the [Mole UI 1.0.0 gallery](https://github.com/sonct988/alfred-mole-ui/blob/main/docs/screenshots.md).

## 4. Keyboard modifiers

Many result subtitles include short modifier hints. Hold a modifier key to make Alfred show the full alternate action subtitle, then press Enter while holding that key.

The available modifiers are shown on each result. The dashboard shortcuts `mo c`, `mo o`, `mo u` and `mo a` open their matching tab with Return.

## 5. Safety notes

Review the preview before applying cleanup, optimization or app removal.

The CPU and RAM lists ask for consent before sending SIGTERM. The action rechecks the process identity after confirmation. Save any work you want to keep.

- Use `mo clean --dry-run` before real cleanup.
- Use `mo optimize --dry-run` before real optimization.
- Use `mo uninstall --dry-run` before removing apps.
- Review whitelist settings when you have important caches, app data, developer tools, or project folders.
- The Alfred views do not collect passwords. If Mole needs authentication, check what changed before using a classic Terminal action.

## 6. Mole update check

When update checks are enabled, the main `mo` menu performs a short Homebrew check. If `mole` is outdated, an update item appears at the top of the list.

You can also update manually:

- `mo diagnostics` -> `Update Mole CLI`
- Terminal: `mo update`

The check uses a short timeout so Alfred stays responsive. If Homebrew or the network is slow, the workflow simply skips the notice for that run.

## 7. Editing and sharing

This workflow is built for public sharing. Action objects use External Script files so users can open each object and read the actual script behind the action.

Useful files:

- All five entry points use `dashboard.alfredui/`. The initial argument sets the tab. The shared `scripts/navigate.py` changes panels, handles the pulse and restores appearance.
- Bundle scripts `dashboard.py`, `apps.py`, `interactive.py`, `clean.py`, `analyze.py` and `optimize.py` provide each tab’s data. `work.py` dispatches actions and `selection.py` checks reviewed Trash selections.
- Shared workflow scripts `reports.py`, `stream.py` and `appearance.py` handle readable reports, Clean progress and theme preferences.
- `scripts/cpu_status.py`: per-core sampling by logical ID and the shared CPU snapshot.
- `scripts/menu.py`: Script Filter menu, fast native overview, lazy CPU/RAM PID grouping, app-name filtering, mounted-volume discovery, disk usage results, update notice, and result icons.
- `scripts/actions/status-kill-process-c14b8797.sh`: validates the selected PID and sends SIGTERM.
- `scripts/actions/*.sh`: other visible action scripts generated for Alfred objects.
- `icons/*.png`: module and action icons.
- `README.md`: the guide included with the workflow.

To edit from Alfred:

- `mo config` -> `Open Workflow Folder`
- `mo config` -> `Open Scripts Folder`
- `mo config` -> `Open Icons Folder`
- `mo config` -> `Open README`

To change status icons, replace:

- `icons/status-cpu.png`
- `icons/status-ram.png`
- `icons/status-disk.png`
- `icons/status-network.png`
- `icons/status-power.png`

## 8. Canvas design

The canvas is grouped by module:

`Entry -> Module Router -> Module Router -> Action -> Output`

Each cluster has its own color and notes. Each dashboard route opens its tab in `dashboard.alfredui`. Full Status opens in Terminal. The `dashboard-action` trigger consumes a short-lived ticket from the button and passes its route to the existing workflow actions. Cleanup, optimization, and uninstall actions have confirmation steps. CPU/RAM termination is intentionally routed from the selected result through a dedicated readable action script and a result notification.

## 9. Troubleshooting

If Alfred cannot find `mo`, run `mo diagnostics` -> `Install Mole CLI Help` and confirm your PATH includes Homebrew.

If status rows do not load, run:

```bash
mo status --json
```

If disk volumes do not load, run `df -kP` and confirm the volume appears at `/`, under `/Volumes`, or as a supported virtual mount in your home folder.

If a CPU/RAM row says `Protected`, macOS does not allow the current user to signal that PID. Mole does not request sudo for process termination.

If an app-name filter returns no result, confirm the app is running and edit the query. Filtering searches every grouped app, including apps below the normal unfiltered display threshold.

If cleanup or uninstall behavior looks unexpected, inspect the preview, the final plan and Mole history before retrying.
