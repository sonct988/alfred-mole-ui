# Mole UI for Alfred

Clean caches, review project artifacts, inspect disk usage, manage apps, and track live system stats in Alfred.

Mole UI is an independent Alfred 6 workflow for the [Mole CLI](https://github.com/tw93/Mole). It brings five dashboard views into one window. Version **1.0.0** is the first Mole UI release and grew out of [Mole Console Visual](https://github.com/sonct988/mole-console-visual).

![The mo menu in Alfred with Status, Analyze, Clean & Purge, Optimize, Uninstall, History, Config and Diagnostics](docs/images/main-menu.png)

**Quick Status.** Type `mo s` to see CPU, memory, storage, network and power directly in Alfred. Press Return on **Open Status Dashboard** for the full view.

**Light, Dark or Auto.** Use the appearance button in the dashboard to pick a theme or follow macOS. [See Light and Dark compared](docs/screenshots.md#light-and-dark).

[Download Mole UI 1.0.0](https://github.com/sonct988/alfred-mole-ui/releases/tag/v1.0.0) · [Screenshot gallery](docs/screenshots.md) · [Workflow guide](source/README.md)

## Install

1. Use Alfred 6 with Powerpack on macOS 12 or later. Make sure `python3` is available in Alfred’s environment.
2. Install Mole separately with `brew install mole`, then check `mo --version` in Terminal. Mole UI 1.0.0 was verified with Mole CLI 1.77.0.
3. Open `Mole UI.alfredworkflow` from the [GitHub release](https://github.com/sonct988/alfred-mole-ui/releases/tag/v1.0.0) and import it into Alfred. Type `mo` to open the menu. If Mole Console Visual is enabled, disable it or give it a different keyword.

## Shortcuts

| In Alfred | What opens |
|---|---|
| `mo s` | Check CPU, memory, storage, network and power in Alfred. Press Return on **Open Status Dashboard** for the full view. |
| `mo c` or `mo purge` | Review caches, project artifacts and other cleanup candidates. |
| `mo u` | Preview app removal. Personal data stays unchecked by default. |
| `mo o` | Preview maintenance tasks and review manual steps. |
| `mo a` | Explore disk usage as a treemap. Select a file or folder in Finder to start from **Analyze with Mole** in Universal Actions. |
| `mo h`, `mo cfg`, `mo d` | Open history, configuration and diagnostics. |

## Clean & Purge

![Clean & Purge shows expandable categories, with locked cache entries marked In use or Protected](docs/images/clean-purge.jpg)

In Clean, review the full selection before moving files to the Trash. A group checkbox includes eligible items beyond the visible rows. Browser storage can include offline website data and requires explicit confirmation. Clean and Analyze need `/usr/bin/trash` to move files. Use **Uninstall in Terminal…** when removal needs authentication or an interactive CLI prompt.

## Source

The editable workflow is under [source/](source/). Alfred’s **About This Workflow** comes from [ABOUT.md](source/ABOUT.md) and is embedded in `source/info.plist`. The longer workflow guide is available from **Open README** under Config.

- `source/info.plist` holds the workflow graph, metadata and settings.
- `source/scripts/menu.py` and `source/scripts/actions/` hold the Alfred menu and its actions.
- `source/dashboard.alfredui/` holds the five-tab interface and its scripts.

To package the workflow locally on macOS, run these commands from the repository root. The ZIP entries must start at `info.plist`, without a wrapping `source/` directory. Keep the executable file modes when checking out the source.

```sh
plutil -lint source/info.plist
cd source
zip -X -r "../Mole UI-local.alfredworkflow" . -x ABOUT.md '*/.DS_Store' '.DS_Store' 'prefs.plist' '*/prefs.plist' '*__pycache__/*'
unzip -t "../Mole UI-local.alfredworkflow"
```

## Credits and license

Thanks to [Tw93](https://github.com/tw93) and the [Mole CLI contributors](https://github.com/tw93/Mole) for the command-line tool. Thanks to [Chris Grieser](https://github.com/chrisgrieser) for [Alfred Atop](https://github.com/chrisgrieser/alfred-atop), which inspired the CPU and RAM process views.

See the [MIT license](LICENSE) for project-owned code and the [credits and asset notice](source/NOTICE.md).
