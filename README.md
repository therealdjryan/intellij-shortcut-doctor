# IntelliJ Shortcut Doctor

Finds IntelliJ IDEA keyboard shortcuts that collide with macOS (or with each other), suggests free replacements, and can optionally apply the fix for you.

Scanning is read-only. Settings change only through `--ui` or `--resolve`, after you confirm, and existing settings are backed up first.

## Requirements

- macOS
- Python 3.10+ (no third-party packages)
- IntelliJ IDEA Ultimate or Community

No network access or Accessibility permission is needed.

## Quick start

```bash
# Scan, print results, and write "IntelliJ Shortcut Conflicts.md" to the current directory
python3 intellij-shortcut-doctor.py

# Review and fix conflicts in a local browser page
python3 intellij-shortcut-doctor.py --ui

# Review and fix conflicts in the terminal
python3 intellij-shortcut-doctor.py --resolve
```

Quit IntelliJ before applying IntelliJ-side changes. The script refuses to edit the keymap while the IDE is running, because the IDE could overwrite the edit on exit.

## Options

| Option | Description |
|---|---|
| `--ui` | Open a local browser UI showing all conflicts. Cannot be combined with `--resolve`. |
| `--no-browser` | With `--ui`, print the URL without opening a browser |
| `--resolve` | Disable or reassign shortcuts interactively in the terminal |
| `--list` | List detected IntelliJ configurations and apps, then exit |
| `--config PATH` | IntelliJ configuration directory (default: most recently used) |
| `--app PATH` | IntelliJ `.app` bundle to read built-in keymaps from (default: auto-detected) |
| `--keymap NAME` | Scan this keymap instead of the active one |
| `--output PATH` | Markdown report path (default: `IntelliJ Shortcut Conflicts.md`) |
| `--json PATH` | Also write results as JSON |
| `--print-only` | Skip the Markdown report |
| `--open` | Open the Markdown report after scanning |
| `--version` | Print the version |

The report options (`--output`, `--json`, `--print-only`, `--open`) have no effect with `--ui`.

Exit code is `0` when the scan completes, even if conflicts are found, and `2` on error.

### Examples

```bash
# Scan a specific keymap without writing a report
python3 intellij-shortcut-doctor.py --keymap 'Mac OS X 10.5+' --print-only

# Point at a specific installation
python3 intellij-shortcut-doctor.py \
  --config "$HOME/Library/Application Support/JetBrains/IntelliJIdea2026.3" \
  --app "/Applications/IntelliJ IDEA.app"
```

## Conflict types

| Type | Meaning |
|---|---|
| Direct | An enabled or reserved macOS shortcut uses the same keystroke. Fix these first. |
| IntelliJ | Two IntelliJ actions share a shortcut, or a single-stroke shortcut blocks a two-stroke one. Often intentional, since actions can apply in different contexts. |
| Service | A macOS Service uses the keystroke when that service is available |
| Menu | A custom menu shortcut uses the keystroke. Applies only if that menu item exists. |

## What gets changed

- **IntelliJ:** edits your active custom keymap. If the active keymap is built in, it creates and activates a child keymap named `<keymap> (Shortcut Doctor)`.
- **macOS:** updates the `com.apple.symbolichotkeys` preferences. You may need to log out and back in for this to take effect. Reserved shortcuts such as ⌘⇥ and ⌃⌘Q cannot be edited, so change the IntelliJ side instead.

Typed replacements use IntelliJ's format, for example `control alt SPACE` or `meta shift F12` (`meta` is ⌘, `alt` is ⌥).

The UI listens only on `127.0.0.1`, on a random port, with a per-session token in the URL. Don't share that URL while the session is running. Use the page's finish button or Ctrl+C to stop it.

## Undoing a change

Each change gets its own timestamped folder in `~/.intellij-shortcut-doctor/backups/`. There is no restore command, so restore manually:

- **IntelliJ:** select your previous keymap in **Settings > Keymap**. If a custom keymap was edited in place, quit IntelliJ and copy the backup from the `files/` folder over the original in `<config>/keymaps/`, removing the `00-` style prefix from its name.
- **macOS:** import the saved preferences, then log out and back in. This restores all keyboard hotkeys to their state at the time of the backup.

  ```bash
  defaults import com.apple.symbolichotkeys \
    ~/.intellij-shortcut-doctor/backups/<folder>/com.apple.symbolichotkeys-before.plist
  ```

## Limitations

- Does not inspect third-party tools such as Karabiner-Elements, BetterTouchTool, Raycast, Alfred, or window managers.
- Shortcuts that plugins register only at runtime may be missing.
- Letter and punctuation matching assumes a US ANSI keyboard layout.
- A reported conflict means two features claim the same keystroke, not that one always blocks the other.

## Troubleshooting

- **IntelliJ not found, or the wrong version is scanned:** run `--list`, then pass `--config` and `--app`.
- **"Cannot find keymap":** the error lists the available names. Pass one with `--keymap`, or use `--app` to point at the matching installation.
- **No conflict reported, but a shortcut still fails:** quit any global hotkey utilities and test again.
