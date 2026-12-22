#!/usr/bin/env python3
"""Find and help resolve IntelliJ IDEA vs macOS keyboard shortcut conflicts.

No third-party packages, Accessibility permission, network access, or changes to
your settings are required. Run with --help for options.
"""

from __future__ import annotations

import argparse
import collections
import copy
import dataclasses
import datetime as dt
import http.server
import json
import os
import pathlib
import plistlib
import re
import secrets
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
import zipfile
import xml.etree.ElementTree as ET
from typing import Sequence

VERSION = "1.2.0"
HOME = pathlib.Path.home()
MOD_SYMBOLS = {"control": "⌃", "option": "⌥", "shift": "⇧", "command": "⌘"}
MOD_ORDER = ("control", "option", "shift", "command")
IDEA_MOD_NAMES = {
    "control": "control", "ctrl": "control", "control".upper(): "control",
    "alt": "option", "option": "option", "opt": "option",
    "shift": "shift", "meta": "command", "command": "command", "cmd": "command",
}
KEY_LABELS = {
    "SPACE": "Space", "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→",
    "PAGE_UP": "Page ↑", "PAGE_DOWN": "Page ↓", "HOME": "Home", "END": "End",
    "ENTER": "↵", "ESCAPE": "⎋", "TAB": "⇥", "BACK_SPACE": "⌫", "DELETE": "⌦",
    "INSERT": "Insert", "BACK_QUOTE": "`", "MINUS": "-", "EQUALS": "=",
    "OPEN_BRACKET": "[", "CLOSE_BRACKET": "]", "SEMICOLON": ";",
    "QUOTE": "'", "COMMA": ",", "PERIOD": ".", "SLASH": "/", "BACK_SLASH": "\\",
    "ADD": "Keypad +", "SUBTRACT": "Keypad -", "MULTIPLY": "Keypad *",
    "DIVIDE": "Keypad /", "DECIMAL": "Keypad .", "CLEAR": "Keypad Clear",
    "NUMPAD_ENTER": "Keypad ↵", "NUMPAD_EQUALS": "Keypad =",
}
KEY_ALIASES = {
    "ESC": "ESCAPE", "RETURN": "ENTER", "BACKSPACE": "BACK_SPACE",
    "DEL": "DELETE", "PGUP": "PAGE_UP", "PAGEUP": "PAGE_UP",
    "PGDN": "PAGE_DOWN", "PAGEDOWN": "PAGE_DOWN", "BACKTICK": "BACK_QUOTE",
    "GRAVE": "BACK_QUOTE", "LEFT_BRACKET": "OPEN_BRACKET",
    "RIGHT_BRACKET": "CLOSE_BRACKET", "BRACELEFT": "OPEN_BRACKET",
    "BRACERIGHT": "CLOSE_BRACKET", "PLUS": "ADD", "NUMPAD_PLUS": "ADD",
    "NUMPAD_MINUS": "SUBTRACT", "NUMPAD_MULTIPLY": "MULTIPLY",
    "NUMPAD_DIVIDE": "DIVIDE", "NUMPAD_DECIMAL": "DECIMAL",
    "KP_UP": "UP", "KP_DOWN": "DOWN", "KP_LEFT": "LEFT", "KP_RIGHT": "RIGHT",
}
CHAR_KEYS = {
    "`": "BACK_QUOTE", "-": "MINUS", "=": "EQUALS", "[": "OPEN_BRACKET",
    "]": "CLOSE_BRACKET", ";": "SEMICOLON", "'": "QUOTE", ",": "COMMA",
    ".": "PERIOD", "/": "SLASH", "\\": "BACK_SLASH", " ": "SPACE",
    "\t": "TAB", "\r": "ENTER", "\n": "ENTER", "\x1b": "ESCAPE", "\x7f": "DELETE",
    "\b": "BACK_SPACE", "←": "LEFT", "→": "RIGHT", "↑": "UP", "↓": "DOWN",
}
# Carbon virtual key codes on the US ANSI layout. Function/navigation keys are layout-independent.
KEYCODE_TO_KEY = {
    0: "A", 1: "S", 2: "D", 3: "F", 4: "H", 5: "G", 6: "Z", 7: "X", 8: "C",
    9: "V", 11: "B", 12: "Q", 13: "W", 14: "E", 15: "R",
    16: "Y", 17: "T", 18: "1", 19: "2", 20: "3", 21: "4", 22: "6", 23: "5",
    24: "EQUALS", 25: "9", 26: "7", 27: "MINUS", 28: "8", 29: "0",
    30: "CLOSE_BRACKET", 31: "O", 32: "U", 33: "OPEN_BRACKET", 34: "I",
    35: "P", 36: "ENTER", 37: "L", 38: "J", 39: "QUOTE", 40: "K",
    41: "SEMICOLON", 42: "BACK_SLASH", 43: "COMMA", 44: "SLASH", 45: "N",
    46: "M", 47: "PERIOD", 48: "TAB", 49: "SPACE", 50: "BACK_QUOTE",
    51: "BACK_SPACE", 52: "ENTER", 53: "ESCAPE", 65: "DECIMAL", 67: "MULTIPLY",
    69: "ADD", 71: "CLEAR", 75: "DIVIDE", 76: "NUMPAD_ENTER", 78: "SUBTRACT",
    81: "NUMPAD_EQUALS", 82: "NUMPAD0", 83: "NUMPAD1", 84: "NUMPAD2", 85: "NUMPAD3",
    86: "NUMPAD4", 87: "NUMPAD5", 88: "NUMPAD6", 89: "NUMPAD7", 91: "NUMPAD8",
    92: "NUMPAD9", 96: "F5", 97: "F6", 98: "F7", 99: "F3", 100: "F8",
    101: "F9", 103: "F11", 105: "F13", 106: "F16", 107: "F14", 109: "F10",
    111: "F12", 113: "F15", 114: "INSERT", 115: "HOME", 116: "PAGE_UP",
    117: "DELETE", 118: "F4", 119: "END", 120: "F2", 121: "PAGE_DOWN",
    122: "F1", 123: "LEFT", 124: "RIGHT", 125: "DOWN", 126: "UP",
    64: "F17", 79: "F18", 80: "F19", 90: "F20",
}

HOTKEY_LABELS = {
    7: "Move focus to the menu bar", 8: "Move focus to the Dock",
    9: "Move focus to the active or next window", 10: "Move focus to the window toolbar",
    11: "Move focus to the floating window", 12: "Turn keyboard access on or off",
    13: "Change the way Tab moves focus", 15: "Turn zoom on or off", 17: "Zoom in",
    19: "Zoom out", 21: "Invert colors", 23: "Turn image smoothing on or off",
    25: "Increase contrast", 26: "Decrease contrast", 27: "Move focus to the next window",
    28: "Save picture of screen as a file", 29: "Copy picture of screen to the clipboard",
    30: "Save picture of selected area as a file",
    31: "Copy picture of selected area to the clipboard", 32: "Mission Control",
    33: "Application windows", 34: "Mission Control (alternate)",
    35: "Application windows (alternate)", 36: "Show Desktop", 37: "Show Desktop (alternate)",
    50: "Character Viewer / Front Row (legacy macOS shortcut)",
    51: "Move focus to the window drawer", 52: "Turn Dock hiding on or off",
    53: "Decrease display brightness", 54: "Increase display brightness",
    55: "Decrease display brightness (alternate)", 56: "Increase display brightness (alternate)",
    57: "Move focus to the status menus", 59: "Turn VoiceOver on or off",
    60: "Select the previous input source", 61: "Select the next input source",
    62: "Show Spotlight search (legacy)", 63: "Show Finder search window (legacy)",
    64: "Show Spotlight search", 65: "Show Finder search window",
    79: "Move left a space", 80: "Move left a space (alternate)",
    81: "Move right a space", 82: "Move right a space (alternate)",
    98: "Show the Help menu", 118: "Switch to Desktop 1", 119: "Switch to Desktop 2",
    120: "Switch to Desktop 3", 121: "Switch to Desktop 4", 122: "Switch to Desktop 5",
    123: "Switch to Desktop 6", 124: "Switch to Desktop 7", 125: "Switch to Desktop 8",
    126: "Switch to Desktop 9", 127: "Switch to Desktop 10", 160: "Show Launchpad",
    162: "Show Launchpad (alternate)", 163: "Show Notification Center",
    175: "Turn Do Not Disturb on or off", 181: "Save picture of the Touch Bar as a file",
    182: "Copy picture of the Touch Bar to the clipboard",
    184: "Screenshot and recording options",
}

FRIENDLY_ACTIONS = {
    "CodeCompletion": "Basic Completion", "SmartTypeCompletion": "Type-Matching Completion",
    "SecondBasicCompletion": "Second Basic Completion", "FindAction": "Find Action",
    "SearchEverywhere": "Search Everywhere", "GotoAction": "Go to Action",
    "GotoClass": "Go to Class", "GotoFile": "Go to File", "GotoSymbol": "Go to Symbol",
    "GotoDeclaration": "Go to Declaration", "Back": "Navigate Back", "Forward": "Navigate Forward",
    "EditorDeleteLine": "Delete Line", "EditorDuplicate": "Duplicate Line or Selection",
    "ReformatCode": "Reformat Code", "OptimizeImports": "Optimize Imports",
    "CommentByLineComment": "Comment with Line Comment", "CommentByBlockComment": "Comment with Block Comment",
    "SurroundWith": "Surround With", "RenameElement": "Rename", "FindUsages": "Find Usages",
    "ShowIntentionActions": "Show Intention Actions", "ParameterInfo": "Parameter Info",
    "QuickJavaDoc": "Quick Documentation", "QuickDocumentation": "Quick Documentation",
    "CompileDirty": "Build Project", "Run": "Run", "Debug": "Debug", "Stop": "Stop",
    "StepOver": "Step Over", "StepInto": "Step Into", "StepOut": "Step Out",
    "ToggleLineBreakpoint": "Toggle Line Breakpoint", "EvaluateExpression": "Evaluate Expression",
    "ActivateProjectToolWindow": "Show Project window", "ActivateTerminalToolWindow": "Show Terminal window",
}


class ScanError(RuntimeError):
    pass


@dataclasses.dataclass(frozen=True)
class Stroke:
    key: str
    mods: frozenset[str] = frozenset()

    @property
    def sort_key(self) -> tuple:
        return self.key, tuple(m for m in MOD_ORDER if m in self.mods)

    def display(self) -> str:
        prefix = "".join(MOD_SYMBOLS[m] for m in MOD_ORDER if m in self.mods)
        return prefix + KEY_LABELS.get(self.key, self.key.replace("NUMPAD", "Keypad "))

    def idea(self) -> str:
        names = {"control": "control", "shift": "shift", "option": "alt", "command": "meta"}
        ordered = [names[m] for m in ("control", "shift", "option", "command") if m in self.mods]
        return " ".join(ordered + [self.key])


@dataclasses.dataclass(frozen=True)
class Binding:
    action: str
    first: Stroke
    second: Stroke | None
    keymap: str

    def display(self) -> str:
        return self.first.display() + (", then " + self.second.display() if self.second else "")

    def action_name(self) -> str:
        if self.action in FRIENDLY_ACTIONS:
            return FRIENDLY_ACTIONS[self.action]
        name = self.action.rsplit(".", 1)[-1]
        name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
        return name.replace("_", " ").strip() or self.action


@dataclasses.dataclass(frozen=True)
class SystemShortcut:
    label: str
    stroke: Stroke
    kind: str = "system"  # system, service, or menu
    source: str = "macOS keyboard shortcuts"
    identifier: str | None = None


@dataclasses.dataclass
class ParsedKeymap:
    name: str
    parent: str | None
    actions: dict[str, list[Binding]]
    source: str
    raw_actions: dict[str, ET.Element] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class ScanData:
    config: pathlib.Path | None
    app: pathlib.Path | None
    keymap_name: str
    bindings: list[Binding]
    system: list[SystemShortcut]
    warnings: list[str]
    action_count: int
    applied: list[str] = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class Conflict:
    binding: Binding
    shortcuts: list[SystemShortcut]
    suggestions: list[Stroke]
    related: list[Binding] = dataclasses.field(default_factory=list)

    @property
    def kind(self) -> str:
        if self.related:
            return "intellij"
        if any(s.kind == "system" for s in self.shortcuts):
            return "system"
        if any(s.kind == "service" for s in self.shortcuts):
            return "service"
        return "menu"


def normalize_key(token: str) -> str:
    if token in CHAR_KEYS:
        return CHAR_KEYS[token]
    upper = token.upper()
    upper = KEY_ALIASES.get(upper, upper)
    if len(upper) == 1 and upper.isascii() and upper.isalnum():
        return upper
    return upper


def parse_idea_stroke(text: str) -> Stroke | None:
    parts = [p for p in text.strip().split() if p and p.lower() != "pressed"]
    if not parts:
        return None
    mods: set[str] = set()
    for part in parts[:-1]:
        mod = IDEA_MOD_NAMES.get(part.lower())
        if not mod:
            return None
        mods.add(mod)
    return Stroke(normalize_key(parts[-1]), frozenset(mods))


def stroke_from_keycode(keycode: int, modifiers: int, ascii_code: int = 65535) -> Stroke | None:
    key = KEYCODE_TO_KEY.get(keycode)
    if key is None and 0 <= ascii_code < 128:
        char = chr(ascii_code)
        if char.isprintable() or char in CHAR_KEYS:
            key = normalize_key(char.lower() if char.isalpha() else char)
    if key is None:
        return None
    mods = set()
    if modifiers & (1 << 17):
        mods.add("shift")
    if modifiers & (1 << 18):
        mods.add("control")
    if modifiers & (1 << 19):
        mods.add("option")
    if modifiers & (1 << 20):
        mods.add("command")
    # Fn and hardware-specific high bits are deliberately ignored for matching.
    return Stroke(key, frozenset(mods))


def parse_keymap_xml(data: bytes, source: str) -> ParsedKeymap:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ScanError(f"Invalid keymap XML in {source}: {exc}") from exc
    if root.tag != "keymap" or not root.get("name"):
        raise ScanError(f"Not an IntelliJ keymap: {source}")
    actions: dict[str, list[Binding]] = {}
    raw_actions: dict[str, ET.Element] = {}
    name = root.get("name", "")
    for action in root.findall("action"):
        action_id = action.get("id")
        if not action_id:
            continue
        bindings: list[Binding] = []
        for item in action.findall("keyboard-shortcut"):
            raw_first = item.get("first-keystroke")
            if not raw_first or "INSERT" in raw_first.upper():
                continue
            first = parse_idea_stroke(raw_first)
            if not first:
                continue
            raw_second = item.get("second-keystroke")
            second = parse_idea_stroke(raw_second) if raw_second else None
            bindings.append(Binding(action_id, first, second, name))
        # An empty action is meaningful: it clears every inherited shortcut.
        actions[action_id] = bindings
        raw_actions[action_id] = action
    return ParsedKeymap(name, root.get("parent"), actions, source, raw_actions)


def parse_plist_bytes(data: bytes, source: str) -> dict:
    try:
        value = plistlib.loads(data)
    except Exception as exc:
        raise ScanError(f"Cannot parse property list {source}: {exc}") from exc
    return value if isinstance(value, dict) else {}


def symbolic_hotkeys(preferences: dict) -> list[SystemShortcut]:
    hotkeys = preferences.get("AppleSymbolicHotKeys", {})
    if not isinstance(hotkeys, dict):
        return []
    result = []
    for raw_id, entry in hotkeys.items():
        try:
            hotkey_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if not isinstance(entry, dict) or not entry.get("enabled"):
            continue
        value = entry.get("value", {})
        params = value.get("parameters", []) if isinstance(value, dict) else []
        if not isinstance(params, (list, tuple)) or len(params) < 3:
            continue
        try:
            ascii_code, keycode, modifiers = (int(params[0]), int(params[1]), int(params[2]))
        except (TypeError, ValueError):
            continue
        stroke = stroke_from_keycode(keycode, modifiers, ascii_code)
        if stroke:
            result.append(SystemShortcut(
                HOTKEY_LABELS.get(hotkey_id, f"macOS shortcut #{hotkey_id}"), stroke,
                source=f"System Settings → Keyboard → Keyboard Shortcuts (ID {hotkey_id})",
                identifier=str(hotkey_id),
            ))
    return result


def parse_apple_equivalent(value: str) -> Stroke | None:
    if not value:
        return None
    mods: set[str] = set()
    key_char = ""
    markers = {"@": "command", "$": "shift", "~": "option", "^": "control"}
    for index, char in enumerate(value):
        if char in markers and index < len(value) - 1:
            mods.add(markers[char])
        else:
            key_char = char
    if not key_char:
        return None
    code = ord(key_char)
    special = {
        0xF700: "UP", 0xF701: "DOWN", 0xF702: "LEFT", 0xF703: "RIGHT",
        0xF727: "INSERT", 0xF728: "DELETE", 0xF729: "HOME", 0xF72B: "END",
        0xF72C: "PAGE_UP", 0xF72D: "PAGE_DOWN", 0xF746: "INSERT",
    }
    key = special.get(code)
    if key is None and 0xF704 <= code <= 0xF726:
        key = f"F{code - 0xF703}"
    if key is None:
        if key_char.isalpha() and key_char.isupper():
            mods.add("shift")
        key = normalize_key(key_char.lower() if key_char.isalpha() else key_char)
    return Stroke(key, frozenset(mods))


def services_from_preferences(preferences: dict) -> list[SystemShortcut]:
    status = preferences.get("NSServicesStatus", {})
    if not isinstance(status, dict):
        return []
    result = []
    for name, entry in status.items():
        if not isinstance(entry, dict):
            continue
        raw = entry.get("key_equivalent") or entry.get("keyEquivalent")
        if not isinstance(raw, str) or not raw:
            continue
        if entry.get("enabled_services_menu") is False and entry.get("enabled_context_menu") is False:
            continue
        stroke = parse_apple_equivalent(raw)
        if stroke:
            result.append(SystemShortcut(f"Service: {name}", stroke, "service", "macOS Services (pbs.plist)"))
    return result


def menu_overrides(preferences: dict, scope: str) -> list[SystemShortcut]:
    equivalents = preferences.get("NSUserKeyEquivalents", {})
    if not isinstance(equivalents, dict):
        return []
    result = []
    for menu_title, raw in equivalents.items():
        if not isinstance(raw, str):
            continue
        stroke = parse_apple_equivalent(raw)
        if stroke:
            result.append(SystemShortcut(
                f"Menu override: {menu_title}", stroke, "menu",
                f"{scope} NSUserKeyEquivalents (only applies when that menu item exists)",
            ))
    return result


def reserved_shortcuts() -> list[SystemShortcut]:
    # These are not consistently represented by AppleSymbolicHotKeys.
    definitions = [
        ("App Switcher: next app", "meta TAB"),
        ("App Switcher: previous app", "meta shift TAB"),
        ("Force Quit Applications", "meta alt ESCAPE"),
        ("Lock Screen", "control meta Q"),
        ("Log out", "meta shift Q"),
    ]
    return [SystemShortcut(label, parse_idea_stroke(raw), source="Reserved macOS shortcut")
            for label, raw in definitions if parse_idea_stroke(raw)]


def defaults_export(domain: str) -> tuple[dict, str | None]:
    try:
        proc = subprocess.run(["defaults", "export", domain, "-"], capture_output=True, timeout=15)
        if proc.returncode == 0 and proc.stdout:
            return parse_plist_bytes(proc.stdout, f"defaults domain {domain}"), None
        message = proc.stderr.decode(errors="replace").strip()
        return {}, message or f"Could not export {domain}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {}, str(exc)


def collect_macos_shortcuts(system_plist: str | None, bundle_id: str | None) -> tuple[list[SystemShortcut], list[str]]:
    result = reserved_shortcuts()
    warnings: list[str] = []
    if system_plist:
        path = pathlib.Path(system_plist).expanduser()
        try:
            result.extend(symbolic_hotkeys(parse_plist_bytes(path.read_bytes(), str(path))))
        except OSError as exc:
            raise ScanError(f"Cannot read {path}: {exc}") from exc
    elif sys.platform == "darwin":
        prefs, warning = defaults_export("com.apple.symbolichotkeys")
        if warning:
            warnings.append(f"Could not read live symbolic hotkeys: {warning}")
            path = HOME / "Library/Preferences/com.apple.symbolichotkeys.plist"
            if path.exists():
                try:
                    prefs = parse_plist_bytes(path.read_bytes(), str(path))
                    warnings.append("Used the on-disk hotkey plist; it may be older than live preferences.")
                except (OSError, ScanError) as exc:
                    warnings.append(str(exc))
        result.extend(symbolic_hotkeys(prefs))
        pbs, warning = defaults_export("pbs")
        if warning:
            warnings.append("macOS Services were not scanned.")
        result.extend(services_from_preferences(pbs))
        global_prefs, warning = defaults_export("NSGlobalDomain")
        if not warning:
            result.extend(menu_overrides(global_prefs, "Global"))
        if bundle_id:
            app_prefs, warning = defaults_export(bundle_id)
            if not warning:
                result.extend(menu_overrides(app_prefs, "IntelliJ"))
    else:
        raise ScanError("Live scanning requires macOS. For offline analysis, supply --system-plist.")
    # Preserve distinct actions but remove duplicate records.
    return list(dict.fromkeys(result)), warnings


def config_sort_key(path: pathlib.Path) -> float:
    active = path / "options/keymap.xml"
    try:
        return (active if active.exists() else path).stat().st_mtime
    except OSError:
        return 0.0


def discover_configs() -> list[pathlib.Path]:
    roots = [HOME / "Library/Application Support/JetBrains"]
    configs: list[pathlib.Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.iterdir():
            if not path.is_dir() or not re.match(r"(?:IntelliJIdea|IdeaIC)", path.name, re.I):
                continue
            if (path / "options").is_dir() or (path / "keymaps").is_dir():
                configs.append(path)
    return sorted(configs, key=config_sort_key, reverse=True)


def app_bundle_id(app: pathlib.Path) -> str | None:
    try:
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        return info.get("CFBundleIdentifier")
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None


def discover_apps() -> list[pathlib.Path]:
    candidates = [
        pathlib.Path("/Applications/IntelliJ IDEA.app"),
        pathlib.Path("/Applications/IntelliJ IDEA CE.app"),
        pathlib.Path("/Applications/IntelliJ IDEA Ultimate.app"),
        pathlib.Path("/Applications/IntelliJ IDEA Community Edition.app"),
        HOME / "Applications/IntelliJ IDEA.app",
        HOME / "Applications/IntelliJ IDEA CE.app",
        HOME / "Applications/IntelliJ IDEA Ultimate.app",
        HOME / "Applications/IntelliJ IDEA Community Edition.app",
    ]
    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["mdfind", "kMDItemDisplayName == 'IntelliJ IDEA*'"],
                capture_output=True, text=True, timeout=15,
            )
            candidates.extend(pathlib.Path(line) for line in proc.stdout.splitlines() if line.endswith(".app"))
        except (OSError, subprocess.TimeoutExpired):
            pass
    unique = []
    seen = set()
    for app in candidates:
        try:
            resolved = app.resolve()
        except OSError:
            resolved = app
        if str(resolved) not in seen and app.is_dir() and (app / "Contents/lib").is_dir():
            bundle_id = app_bundle_id(app)
            if bundle_id is None or bundle_id.startswith("com.jetbrains.intellij"):
                unique.append(app)
                seen.add(str(resolved))
    try:
        return sorted(unique, key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return unique


def select_app(apps: list[pathlib.Path], config: pathlib.Path | None) -> pathlib.Path | None:
    if not apps:
        return None
    if config and re.match(r"IdeaIC", config.name, re.I):
        for app in apps:
            if app_bundle_id(app) == "com.jetbrains.intellij.ce":
                return app
    if config and re.match(r"IntelliJIdea", config.name, re.I):
        for app in apps:
            if app_bundle_id(app) == "com.jetbrains.intellij":
                return app
    return apps[0]


def read_active_keymap(config: pathlib.Path | None) -> tuple[str, list[str]]:
    warnings: list[str] = []
    if config:
        path = config / "options/keymap.xml"
        if path.exists():
            try:
                root = ET.parse(path).getroot()
                active = root.find(".//active_keymap")
                if active is not None and active.get("name"):
                    return active.get("name", ""), warnings
            except (OSError, ET.ParseError) as exc:
                warnings.append(f"Could not read {path}: {exc}; using the macOS default keymap.")
    warnings.append("No active keymap was recorded; inferred the IntelliJ default 'Mac OS X 10.5+'.")
    return "Mac OS X 10.5+", warnings


def load_custom_keymaps(config: pathlib.Path | None) -> tuple[dict[str, ParsedKeymap], list[str]]:
    keymaps: dict[str, ParsedKeymap] = {}
    warnings: list[str] = []
    if not config:
        return keymaps, warnings
    directory = config / "keymaps"
    if not directory.is_dir():
        return keymaps, warnings
    for path in sorted(directory.glob("*.xml")):
        try:
            keymap = parse_keymap_xml(path.read_bytes(), str(path))
            keymaps[keymap.name] = keymap
            keymaps.setdefault(path.stem, keymap)
        except (OSError, ScanError) as exc:
            warnings.append(str(exc))
    return keymaps, warnings


def jar_candidates(app: pathlib.Path, include_plugins: bool = False) -> list[pathlib.Path]:
    lib = app / "Contents/lib"
    prioritized = []
    resources = lib / "resources.jar"
    if resources.is_file():
        prioritized.append(resources)
    for pattern in ("modules/*.jar", "*.jar"):
        prioritized.extend(sorted(lib.glob(pattern)))
    if include_plugins:
        plugins = app / "Contents/plugins"
        prioritized.extend(sorted(plugins.glob("*/lib/*.jar")))
        prioritized.extend(sorted(plugins.glob("*/lib/modules/*.jar")))
    unique = []
    seen = set()
    for path in prioritized:
        if path not in seen and path.is_file():
            unique.append(path)
            seen.add(path)
    return unique


def load_builtin_keymaps(app: pathlib.Path | None, include_plugins: bool = False) -> tuple[dict[str, ParsedKeymap], list[str]]:
    keymaps: dict[str, ParsedKeymap] = {}
    warnings: list[str] = []
    if not app:
        return keymaps, warnings
    for jar in jar_candidates(app, include_plugins):
        try:
            with zipfile.ZipFile(jar) as archive:
                for entry in archive.infolist():
                    normalized = entry.filename.replace("\\", "/")
                    if not normalized.lower().endswith(".xml") or "keymaps/" not in normalized.lower():
                        continue
                    try:
                        data = archive.read(entry)
                        keymap = parse_keymap_xml(data, f"{jar}!/{entry.filename}")
                        keymaps.setdefault(keymap.name, keymap)
                    except (KeyError, ScanError, RuntimeError):
                        continue
        except (OSError, zipfile.BadZipFile, RuntimeError):
            continue
    return keymaps, warnings


def resolve_effective_keymap(
    selected: str, custom: dict[str, ParsedKeymap], builtin: dict[str, ParsedKeymap]
) -> tuple[list[Binding], list[str], int, str]:
    warnings: list[str] = []
    aliases = {"Default for Mac OS X": "Mac OS X", "macOS": "Mac OS X 10.5+"}
    selected = aliases.get(selected, selected)
    maps = dict(builtin)
    maps.update(custom)
    if selected not in maps:
        insensitive = {name.lower(): name for name in maps}
        if selected.lower() in insensitive:
            selected = insensitive[selected.lower()]
        else:
            available = ", ".join(sorted(set(maps))) or "none"
            raise ScanError(f"Cannot find keymap '{selected}'. Available keymaps: {available}")
    chain: list[ParsedKeymap] = []
    seen: set[str] = set()
    current: str | None = selected
    while current:
        current = aliases.get(current, current)
        if current in seen:
            warnings.append(f"Stopped a parent-keymap cycle at '{current}'.")
            break
        seen.add(current)
        keymap = maps.get(current)
        if not keymap:
            warnings.append(
                f"Parent keymap '{current}' was not found. The report may be incomplete; "
                "use --app to point to the matching IntelliJ installation."
            )
            break
        chain.append(keymap)
        current = keymap.parent
    effective: dict[str, list[Binding]] = {}
    for keymap in reversed(chain):
        # IntelliJ replaces the whole action entry in a child keymap, including an
        # empty entry that explicitly removes all inherited keyboard shortcuts.
        effective.update(keymap.actions)
    bindings = [binding for action_bindings in effective.values() for binding in action_bindings]
    bindings.sort(key=lambda b: (b.first.sort_key, b.second.sort_key if b.second else (), b.action))
    return bindings, warnings, len(effective), selected


def find_internal_conflicts(bindings: list[Binding], occupied_by_os: set[Stroke]) -> list[Conflict]:
    # Collapse accidental duplicate XML entries for the same action before looking
    # for genuinely different actions that claim the same shortcut.
    unique = {(b.action, b.first, b.second): b for b in bindings}
    related: dict[tuple[str, Stroke, Stroke | None], set[Binding]] = collections.defaultdict(set)

    def connect(left: Binding, right: Binding) -> None:
        if left.action == right.action:
            return
        left_key = (left.action, left.first, left.second)
        right_key = (right.action, right.first, right.second)
        related[left_key].add(right)
        related[right_key].add(left)

    exact: dict[tuple[Stroke, Stroke | None], list[Binding]] = collections.defaultdict(list)
    by_first: dict[Stroke, list[Binding]] = collections.defaultdict(list)
    for binding in unique.values():
        exact[(binding.first, binding.second)].append(binding)
        by_first[binding.first].append(binding)
    for group in exact.values():
        if len({b.action for b in group}) > 1:
            for index, binding in enumerate(group):
                for other in group[index + 1:]:
                    connect(binding, other)
    # A single-stroke action can also prevent a two-stroke action with the same
    # first keystroke from being reached. Different second strokes alone are OK.
    for group in by_first.values():
        singles = [b for b in group if b.second is None]
        multistroke = [b for b in group if b.second is not None]
        for single in singles:
            for multi in multistroke:
                connect(single, multi)
    used = {binding.first for binding in bindings}
    conflicts = []
    for (action, first, second), others in related.items():
        binding = unique[(action, first, second)]
        ordered_others = sorted(others, key=lambda b: (b.action, b.first.sort_key, b.second.sort_key if b.second else ()))
        suggestions = suggest_replacements(first, used, occupied_by_os)
        conflicts.append(Conflict(binding, [], suggestions, ordered_others))
    return conflicts


def find_conflicts(bindings: list[Binding], system: list[SystemShortcut]) -> list[Conflict]:
    by_stroke: dict[Stroke, list[SystemShortcut]] = collections.defaultdict(list)
    for shortcut in system:
        by_stroke[shortcut.stroke].append(shortcut)
    used = {binding.first for binding in bindings}
    conflicts = []
    for binding in bindings:
        shortcuts = by_stroke.get(binding.first)
        if not shortcuts:
            continue
        suggestions = suggest_replacements(binding.first, used, set(by_stroke))
        conflicts.append(Conflict(binding, shortcuts, suggestions))
    conflicts.extend(find_internal_conflicts(bindings, set(by_stroke)))
    category = {"system": 0, "intellij": 1, "service": 2, "menu": 3}
    return sorted(conflicts, key=lambda c: (category[c.kind], c.binding.first.sort_key, c.binding.action, c.binding.second.sort_key if c.binding.second else ()))


def suggest_replacements(original: Stroke, used: set[Stroke], occupied_by_os: set[Stroke]) -> list[Stroke]:
    # Minimal, local variations are easier to remember than unrelated keys.
    candidates: list[Stroke] = []
    for mod in ("option", "shift", "command", "control"):
        if mod not in original.mods:
            candidates.append(Stroke(original.key, original.mods | {mod}))
    # Then try every other modifier set on the same key, preferring fewer changes.
    all_mods = set(MOD_ORDER)
    for size in range(len(all_mods) + 1):
        for mods in itertools_combinations(sorted(all_mods), size):
            candidate = Stroke(original.key, frozenset(mods))
            if candidate != original and candidate not in candidates:
                candidates.append(candidate)
    result = []
    for candidate in sorted(candidates, key=lambda c: (len(c.mods ^ original.mods), len(c.mods), c.sort_key)):
        if candidate.mods and candidate not in used and candidate not in occupied_by_os:
            result.append(candidate)
        if len(result) == 2:
            break
    return result


def itertools_combinations(items: Sequence[str], size: int):
    # Tiny local implementation keeps the script's imports and startup minimal.
    if size == 0:
        yield ()
        return
    if size > len(items):
        return
    for index in range(len(items) - size + 1):
        for rest in itertools_combinations(items[index + 1:], size - 1):
            yield (items[index],) + rest


def perform_scan(args: argparse.Namespace) -> tuple[ScanData, list[Conflict]]:
    config = pathlib.Path(args.config).expanduser() if args.config else None
    app = pathlib.Path(args.app).expanduser() if args.app else None
    if config and not config.is_dir():
        raise ScanError(f"Configuration directory does not exist: {config}")
    if app and not (app / "Contents/lib").is_dir():
        raise ScanError(f"Not an IntelliJ .app bundle: {app}")
    if config is None:
        configs = discover_configs()
        config = configs[0] if configs else None
    if app is None:
        app = select_app(discover_apps(), config)
    if config is None and app is None:
        raise ScanError(
            "Could not find IntelliJ IDEA. Use --config '/path/to/JetBrains/config' and/or "
            "--app '/Applications/IntelliJ IDEA.app'."
        )
    active, warnings = read_active_keymap(config)
    if args.keymap:
        active = args.keymap
    custom, custom_warnings = load_custom_keymaps(config)
    warnings.extend(custom_warnings)
    builtin, _ = load_builtin_keymaps(app)
    needed = {active}
    for keymap in list(custom.values()):
        if keymap.parent:
            needed.add(keymap.parent)
    if app and any(name not in builtin and name not in custom for name in needed):
        deeper, _ = load_builtin_keymaps(app, include_plugins=True)
        for name, keymap in deeper.items():
            builtin.setdefault(name, keymap)
    bindings, resolve_warnings, action_count, active = resolve_effective_keymap(active, custom, builtin)
    warnings.extend(resolve_warnings)
    system, system_warnings = collect_macos_shortcuts(args.system_plist, app_bundle_id(app) if app else None)
    warnings.extend(system_warnings)
    data = ScanData(config, app, active, bindings, system, warnings, action_count)
    return data, find_conflicts(bindings, system)


def atomic_write(path: pathlib.Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.shortcut-doctor-{os.getpid()}.tmp")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


class BackupManager:
    def __init__(self, base: str | None = None):
        timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        root = pathlib.Path(base).expanduser() if base else HOME / ".intellij-shortcut-doctor/backups"
        self.root = root / f"{timestamp}-{os.getpid()}"
        self.count = 0

    def backup_file(self, path: pathlib.Path) -> None:
        if not path.exists():
            return
        destination = self.root / "files" / f"{self.count:02d}-{path.name}"
        self.count += 1
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(path.read_bytes())

    def backup_preferences(self, domain: str, data: bytes) -> None:
        destination = self.root / f"{domain}-before.plist"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)


def intellij_is_running() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        return subprocess.run(["pgrep", "-x", "idea"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        # Failing closed prevents an IDE shutdown from overwriting edited XML.
        return True


def xml_bytes(root: ET.Element) -> bytes:
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


class IntelliJKeymapEditor:
    def __init__(self, data: ScanData, backup_root: str | None = None):
        if not data.config:
            raise ScanError("IntelliJ resolution requires a configuration directory; supply --config.")
        self.data = data
        self.config = data.config
        self.backup_root = backup_root
        custom, _ = load_custom_keymaps(self.config)
        builtin, _ = load_builtin_keymaps(data.app, include_plugins=True)
        self.maps = dict(builtin)
        self.maps.update(custom)
        active = data.keymap_name
        selected = custom.get(active)
        if selected and pathlib.Path(selected.source).is_file():
            self.target_name = active
            self.target_path = pathlib.Path(selected.source)
            self.new_target = False
        else:
            self.target_name = f"{active} (Shortcut Doctor)"
            self.target_path = self.config / "keymaps" / f"{self.target_name}.xml"
            self.new_target = True
            if self.target_path.exists():
                self.target_name += " " + dt.datetime.now().strftime("%Y%m%d-%H%M%S")
                self.target_path = self.config / "keymaps" / f"{self.target_name}.xml"
        self.raw_actions: dict[str, ET.Element] = {}
        chain: list[ParsedKeymap] = []
        current: str | None = active
        seen: set[str] = set()
        while current and current in self.maps and current not in seen:
            seen.add(current)
            keymap = self.maps[current]
            chain.append(keymap)
            current = keymap.parent
        for keymap in reversed(chain):
            self.raw_actions.update(keymap.raw_actions)

    def apply(self, binding: Binding, replacement: Stroke | None) -> str:
        if intellij_is_running():
            raise ScanError("Quit IntelliJ IDEA before applying keymap changes, then rerun --resolve. This prevents the IDE from overwriting the edit on exit.")
        action_bindings = [b for b in self.data.bindings if b.action == binding.action]
        if not any(b.first == binding.first and b.second == binding.second for b in action_bindings):
            raise ScanError("The IntelliJ binding changed since the scan; rescan before resolving it.")
        remaining = [b for b in action_bindings if not (b.first == binding.first and b.second == binding.second)]
        if replacement:
            remaining.append(Binding(binding.action, replacement, binding.second, self.target_name))
        if self.target_path.exists():
            try:
                root = ET.parse(self.target_path).getroot()
            except ET.ParseError as exc:
                raise ScanError(f"Cannot edit malformed keymap {self.target_path}: {exc}") from exc
        else:
            root = ET.Element("keymap", {
                "name": self.target_name, "parent": self.data.keymap_name,
                "version": "1", "disable-mnemonics": "true",
            })
        action = next((a for a in root.findall("action") if a.get("id") == binding.action), None)
        if action is None:
            action = ET.SubElement(root, "action", {"id": binding.action})
        for child in list(action):
            action.remove(child)
        inherited = self.raw_actions.get(binding.action)
        if inherited is not None:
            for child in inherited:
                if child.tag != "keyboard-shortcut":
                    action.append(copy.deepcopy(child))
        for item in sorted(remaining, key=lambda b: (b.first.sort_key, b.second.sort_key if b.second else ())):
            attributes = {"first-keystroke": item.first.idea()}
            if item.second:
                attributes["second-keystroke"] = item.second.idea()
            ET.SubElement(action, "keyboard-shortcut", attributes)
        options_path = self.config / "options/keymap.xml"
        options_root: ET.Element | None = None
        if self.new_target:
            if options_path.exists():
                try:
                    options_root = ET.parse(options_path).getroot()
                except ET.ParseError as exc:
                    raise ScanError(f"Cannot edit malformed {options_path}: {exc}") from exc
            else:
                options_root = ET.Element("application")
            component = next((c for c in options_root.findall("component") if c.get("name") == "KeymapManager"), None)
            if component is None:
                component = ET.SubElement(options_root, "component", {"name": "KeymapManager"})
            active = component.find("active_keymap")
            if active is None:
                active = ET.SubElement(component, "active_keymap")
            active.set("name", self.target_name)
        backup = BackupManager(self.backup_root)
        backup.backup_file(self.target_path)
        if options_root is not None:
            backup.backup_file(options_path)
        atomic_write(self.target_path, xml_bytes(root))
        if options_root is not None:
            atomic_write(options_path, xml_bytes(options_root))
        operation = f"Changed IntelliJ {binding.action} to {replacement.display()}" if replacement else f"Disabled IntelliJ {binding.action} binding {binding.display()}"
        return f"{operation}\n  Keymap: {self.target_path}\n  Backup: {backup.root}"


KEY_TO_KEYCODE: dict[str, int] = {}
for _code, _key in KEYCODE_TO_KEY.items():
    KEY_TO_KEYCODE.setdefault(_key, _code)


def macos_parameters(stroke: Stroke) -> list[int]:
    keycode = KEY_TO_KEYCODE.get(stroke.key)
    if keycode is None:
        raise ScanError(f"macOS key-code conversion does not support '{stroke.key}'. Choose a standard letter, number, punctuation, function, or navigation key.")
    if not stroke.mods:
        raise ScanError("A global macOS shortcut needs at least one modifier; a plain key would be unsafe.")
    modifiers = 0
    for name, bit in (("shift", 17), ("control", 18), ("option", 19), ("command", 20)):
        if name in stroke.mods:
            modifiers |= 1 << bit
    punctuation = {
        "BACK_QUOTE": 96, "MINUS": 45, "EQUALS": 61, "OPEN_BRACKET": 91,
        "CLOSE_BRACKET": 93, "SEMICOLON": 59, "QUOTE": 39, "COMMA": 44,
        "PERIOD": 46, "SLASH": 47, "BACK_SLASH": 92, "SPACE": 32, "TAB": 9,
        "ENTER": 13, "ESCAPE": 27, "BACK_SPACE": 8,
    }
    if len(stroke.key) == 1 and stroke.key.isascii() and stroke.key.isalnum():
        ascii_code = ord(stroke.key.lower())
    else:
        ascii_code = punctuation.get(stroke.key, 65535)
    return [ascii_code, keycode, modifiers]


class MacOSHotkeyEditor:
    def __init__(self, system_plist: str | None, backup_root: str | None = None):
        self.fixture = pathlib.Path(system_plist).expanduser() if system_plist else None
        self.backup_root = backup_root

    @staticmethod
    def editable_shortcuts(conflict: Conflict) -> list[SystemShortcut]:
        system = [s for s in conflict.shortcuts if s.kind == "system"]
        if not system or any(not s.identifier for s in system):
            raise ScanError("This macOS shortcut is reserved or not represented by AppleSymbolicHotKeys; change it manually or resolve the IntelliJ side.")
        return system

    def apply(self, conflict: Conflict, replacement: Stroke | None) -> str:
        shortcuts = self.editable_shortcuts(conflict)
        if replacement:
            macos_parameters(replacement)  # Validate before writing anything.
        domain = "com.apple.symbolichotkeys"
        if self.fixture:
            original = self.fixture.read_bytes()
            preferences = parse_plist_bytes(original, str(self.fixture))
        else:
            preferences, warning = defaults_export(domain)
            if warning:
                raise ScanError(f"Cannot back up live macOS hotkeys: {warning}")
            original = plistlib.dumps(preferences)
        hotkeys = preferences.get("AppleSymbolicHotKeys")
        if not isinstance(hotkeys, dict):
            raise ScanError("AppleSymbolicHotKeys is missing; refusing to recreate the preferences domain.")
        for shortcut in shortcuts:
            entry = hotkeys.get(shortcut.identifier)
            if not isinstance(entry, dict):
                raise ScanError(f"macOS hotkey {shortcut.identifier} disappeared; rescan before changing it.")
            if replacement is None:
                entry["enabled"] = False
            else:
                entry["enabled"] = True
                value = entry.setdefault("value", {})
                if not isinstance(value, dict):
                    raise ScanError(f"macOS hotkey {shortcut.identifier} has an unsupported value format.")
                value["parameters"] = macos_parameters(replacement)
                value.setdefault("type", "standard")
        updated = plistlib.dumps(preferences)
        backup = BackupManager(self.backup_root)
        backup.backup_preferences(domain, original)
        if self.fixture:
            atomic_write(self.fixture, updated)
        else:
            try:
                proc = subprocess.run(["defaults", "import", domain, "-"], input=updated, capture_output=True, timeout=15)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise ScanError(f"Could not update macOS preferences: {exc}") from exc
            if proc.returncode:
                message = proc.stderr.decode(errors="replace").strip()
                raise ScanError(f"macOS rejected the preference update: {message}")
        names = ", ".join(s.label for s in shortcuts)
        operation = f"Changed macOS hotkey(s) to {replacement.display()}" if replacement else "Disabled macOS hotkey(s)"
        note = "" if self.fixture else "\n  macOS may require log out/in or a restart before the new hotkey takes effect."
        return f"{operation}: {names}\n  Backup: {backup.root}{note}"


def validate_replacement(candidate: Stroke, conflict: Conflict, data: ScanData, for_macos: bool) -> Stroke:
    supported = set(KEY_LABELS) | set(KEYCODE_TO_KEY.values())
    if not (candidate.key in supported or re.fullmatch(r"(?:F(?:[1-9]|[12][0-9]|3[0-5])|[A-Z0-9]|NUMPAD[0-9])", candidate.key)):
        raise ScanError(f"Unsupported key name: {candidate.key}")
    if candidate == conflict.binding.first:
        raise ScanError("That is the existing conflicting shortcut; choose a different one.")
    if candidate in {b.first for b in data.bindings}:
        raise ScanError(f"{candidate.display()} is already used by IntelliJ.")
    if candidate in {s.stroke for s in data.system}:
        raise ScanError(f"{candidate.display()} is already used by macOS or a custom shortcut.")
    if for_macos:
        macos_parameters(candidate)
    return candidate


def choose_replacement(conflict: Conflict, data: ScanData, for_macos: bool) -> Stroke:
    print("Suggested unused replacements:")
    for index, suggestion in enumerate(conflict.suggestions, 1):
        print(f"  {index}. {suggestion.display()}  [{suggestion.idea()}]")
    raw = input("Choose a number, or type an IntelliJ-style keystroke (for example 'control alt SPACE'): ").strip()
    if raw.isdigit() and 1 <= int(raw) <= len(conflict.suggestions):
        candidate = conflict.suggestions[int(raw) - 1]
    else:
        candidate = parse_idea_stroke(raw)
        if not candidate:
            raise ScanError("Could not parse that keystroke. Use forms such as 'control alt SPACE' or 'meta shift F12'.")
    return validate_replacement(candidate, conflict, data, for_macos)


def confirm(prompt: str) -> bool:
    return input(prompt + " [y/N] ").strip().lower() in {"y", "yes"}


def resolve_interactively(args: argparse.Namespace, data: ScanData, conflicts: list[Conflict]) -> tuple[ScanData, list[Conflict]]:
    if not sys.stdin.isatty():
        raise ScanError("--resolve is interactive; run it from a terminal.")
    print("\nGuided resolution — no change is made until you confirm it. Press q at the conflict list to finish.")
    while conflicts:
        print("\nConflicts:")
        for index, conflict in enumerate(conflicts, 1):
            print(f"  {index}. {conflict.binding.display()} — {conflict.binding.action_name()} [{conflict.kind}]")
        choice = input("Conflict to resolve (or q to finish): ").strip().lower()
        if choice in {"q", "quit", "exit", ""}:
            break
        if not choice.isdigit() or not 1 <= int(choice) <= len(conflicts):
            print("Choose a listed conflict number.")
            continue
        conflict = conflicts[int(choice) - 1]
        print(f"\n{conflict.binding.display()} — {conflict.binding.action_name()} ({conflict.binding.action})")
        for shortcut in conflict.shortcuts:
            print(f"  {shortcut.stroke.display()} — {shortcut.label}")
        for other_binding in conflict.related:
            print(f"  Also bound to: {other_binding.action_name()} ({other_binding.action})")
        print("  1. Disable this IntelliJ binding")
        print("  2. Change this IntelliJ binding")
        print("  3. Disable the macOS hotkey")
        print("  4. Change the macOS hotkey")
        print("  5. Back")
        action = input("Resolution: ").strip()
        if action == "5" or not action:
            continue
        try:
            if action in {"1", "2"}:
                replacement = choose_replacement(conflict, data, False) if action == "2" else None
                description = f"change IntelliJ to {replacement.display()}" if replacement else "disable this IntelliJ binding"
                if not confirm(f"Confirm: {description}?"):
                    continue
                message = IntelliJKeymapEditor(data, args.backup_root).apply(conflict.binding, replacement)
            elif action in {"3", "4"}:
                replacement = choose_replacement(conflict, data, True) if action == "4" else None
                description = f"change macOS to {replacement.display()}" if replacement else "disable the macOS hotkey"
                if not confirm(f"Confirm: {description}?"):
                    continue
                message = MacOSHotkeyEditor(args.system_plist, args.backup_root).apply(conflict, replacement)
            else:
                print("Choose 1–5.")
                continue
            print("Applied: " + message)
            args._applied.append(message)
            data, conflicts = perform_scan(args)
            print(f"Rescan complete: {len(conflicts)} conflict(s) remain.")
        except ScanError as exc:
            print(f"Could not apply the change: {exc}")
    return data, conflicts


def markdown_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(data: ScanData, conflicts: list[Conflict]) -> str:
    direct = [c for c in conflicts if c.kind == "system"]
    internal = [c for c in conflicts if c.kind == "intellij"]
    services = [c for c in conflicts if c.kind == "service"]
    menus = [c for c in conflicts if c.kind == "menu"]
    lines = [
        "# IntelliJ IDEA ↔ macOS shortcut conflict report",
        "",
        f"Generated: {dt.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}",
        "",
        "## Scan",
        "",
        f"- **Active keymap:** {data.keymap_name}",
        f"- **IntelliJ configuration:** `{data.config or 'not found'}`",
        f"- **Application bundle:** `{data.app or 'not found'}`",
        f"- **Effective keyboard shortcuts:** {len(data.bindings)} across {data.action_count} configured actions",
        f"- **Enabled macOS/custom shortcuts scanned:** {len(data.system)}",
        "",
        "## Results",
        "",
        f"**{len(direct)} direct macOS conflict(s), {len(internal)} IntelliJ internal conflict(s), "
        f"{len(services)} service conflict(s), and {len(menus)} possible menu-override conflict(s).**",
        "",
    ]
    if data.applied:
        lines.extend(["## Changes applied in this session", ""] + [f"- {change.replace(chr(10), ' — ')}" for change in data.applied] + [""])
    if not conflicts:
        lines.extend([
            "No collisions were found between the effective IntelliJ keymap and the scanned macOS shortcuts.",
            "",
        ])
    sections = [
        ("Direct macOS conflicts", direct,
         "macOS can consume these keystrokes before IntelliJ receives them. For a two-stroke IntelliJ shortcut, the conflict is with its first stroke."),
        ("IntelliJ internal conflicts", internal,
         "Different IntelliJ actions claim the same complete shortcut, or a single-stroke action shares the first stroke of a multi-stroke action. These are often intentional because actions can have different editor contexts; review them before changing anything."),
        ("macOS Services conflicts", services,
         "Services are contextual. These can intercept the listed keystroke when the service is available."),
        ("Possible menu-override conflicts", menus,
         "These are potential, not guaranteed, conflicts: an NSUserKeyEquivalents entry applies only when its exact menu title exists and is enabled."),
    ]
    for title, items, explanation in sections:
        if not items:
            continue
        lines.extend([f"## {title}", "", explanation, ""])
        other_heading = "Other IntelliJ action(s)" if title == "IntelliJ internal conflicts" else "Conflicting macOS shortcut(s)"
        lines.append(f"| IntelliJ shortcut | IntelliJ action (action ID) | {other_heading} | Suggested free IntelliJ replacement |")
        lines.append("|---|---|---|---|")
        for conflict in items:
            binding = conflict.binding
            if conflict.kind == "intellij":
                systems = "<br>".join(
                    f"{markdown_escape(other.action_name())} (`{other.action}`) — {other.display()}" for other in conflict.related
                )
            else:
                systems = "<br>".join(
                    f"{markdown_escape(s.label)} — {markdown_escape(s.source)}" for s in conflict.shortcuts
                )
            suggestions = ", ".join(f"`{s.display()}` (`{s.idea()}`)" for s in conflict.suggestions) or "Choose manually"
            lines.append(
                f"| **{binding.display()}** | {markdown_escape(binding.action_name())}<br>`{binding.action}` "
                f"| {systems} | {suggestions} |"
            )
        lines.append("")
    lines.extend([
        "## How to apply a fix",
        "",
        "Pick **one** side of each direct conflict; do not change both unnecessarily.",
        "",
        "1. **Change IntelliJ:** open **IntelliJ IDEA → Settings/Preferences → Keymap**. Search by the action ID or use **Find Shortcut**. Remove the conflicting keystroke and add the suggested replacement. IntelliJ will create a custom child keymap automatically.",
        "2. **Change macOS:** open **System Settings → Keyboard → Keyboard Shortcuts**. Locate the named feature, then disable or reassign its shortcut. For input-source conflicts, check **Input Sources**; for screenshots, check **Screenshots**; for Mission Control/Spaces, check **Mission Control**.",
        "3. **Verify:** return to IntelliJ and test the action. If it still fails, temporarily quit global-hotkey utilities and test again.",
        "4. **Rescan:** run this script again. It reads your updated custom keymap and macOS preferences without modifying either.",
        "",
        "The suggested replacements are free in the scanned effective keymap and do not collide with any scanned macOS shortcut. They are ergonomic candidates, not automatic changes.",
        "",
    ])
    if data.warnings:
        lines.extend(["## Scan warnings", ""] + [f"- {warning}" for warning in dict.fromkeys(data.warnings)] + [""])
    lines.extend([
        "## Coverage and limitations",
        "",
        "- Reads enabled `AppleSymbolicHotKeys`, reserved macOS shortcuts, Services, and global/IntelliJ menu-key overrides.",
        "- Resolves custom keymaps through their parent chain. An action in a child keymap replaces the inherited action, including explicit removals.",
        "- Lists duplicate IntelliJ action bindings and single-vs-multi-stroke prefix collisions. These are context-dependent and may be intentional.",
        "- Third-party tools such as Karabiner-Elements, BetterTouchTool, Raycast, Alfred, and window managers are not inspected. Their runtime hooks can create additional conflicts.",
        "- Dynamic/plugin action inheritance and shortcuts registered only at runtime may not appear in keymap XML.",
        "- Matching letter and punctuation key codes assumes a US ANSI keyboard layout. Function and navigation keys are layout-independent.",
        "- A collision does not prove which process wins in every context; it identifies a keystroke that two features claim. Direct macOS conflicts are the highest-priority candidates.",
        "",
    ])
    return "\n".join(lines)


def conflict_to_dict(conflict: Conflict) -> dict:
    return {
        "type": conflict.kind,
        "intellij": {
            "action_id": conflict.binding.action,
            "action_name": conflict.binding.action_name(),
            "shortcut": conflict.binding.display(),
            "first_keystroke": conflict.binding.first.idea(),
            "second_keystroke": conflict.binding.second.idea() if conflict.binding.second else None,
            "defined_in_keymap": conflict.binding.keymap,
        },
        "macos": [dataclasses.asdict(shortcut) | {"stroke": shortcut.stroke.idea(), "display": shortcut.stroke.display()}
                  for shortcut in conflict.shortcuts],
        "suggestions": [{"display": stroke.display(), "first_keystroke": stroke.idea()}
                        for stroke in conflict.suggestions],
        "related_intellij": [{
            "action_id": binding.action,
            "action_name": binding.action_name(),
            "shortcut": binding.display(),
            "defined_in_keymap": binding.keymap,
        } for binding in conflict.related],
    }


def write_json(path: pathlib.Path, data: ScanData, conflicts: list[Conflict]) -> None:
    payload = {
        "generated_at": dt.datetime.now().astimezone().isoformat(),
        "config": str(data.config) if data.config else None,
        "app": str(data.app) if data.app else None,
        "keymap": data.keymap_name,
        "effective_shortcut_count": len(data.bindings),
        "configured_action_count": data.action_count,
        "conflict_count": len(conflicts),
        "direct_conflict_count": sum(c.kind == "system" for c in conflicts),
        "intellij_internal_conflict_count": sum(c.kind == "intellij" for c in conflicts),
        "warnings": list(dict.fromkeys(data.warnings)),
        "applied_changes": data.applied,
        "conflicts": [conflict_to_dict(c) for c in conflicts],
    }
    # Frozen modifier sets need explicit conversion; asdict alone retains them.
    for conflict in payload["conflicts"]:
        for index, shortcut in enumerate(conflict["macos"]):
            stroke = conflict["macos"][index]["stroke"]
            # Remove the dataclass-expanded stroke fields left by asdict.
            for field in ("key", "mods"):
                shortcut.pop(field, None)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def print_terminal(data: ScanData, conflicts: list[Conflict], report: pathlib.Path | None) -> None:
    direct = [c for c in conflicts if c.kind == "system"]
    internal = [c for c in conflicts if c.kind == "intellij"]
    other = [c for c in conflicts if c.kind not in {"system", "intellij"}]
    print("\nIntelliJ Shortcut Doctor")
    print("========================")
    print(f"Keymap:   {data.keymap_name}")
    print(f"Config:   {data.config or 'not found'}")
    print(f"App:      {data.app or 'not found'}")
    print(f"Bindings: {len(data.bindings)} effective IntelliJ keyboard shortcuts")
    print(f"Result:   {len(direct)} direct macOS; {len(internal)} IntelliJ internal; {len(other)} service/menu possibility(ies)")
    if conflicts:
        for index, conflict in enumerate(conflicts, 1):
            binding = conflict.binding
            category = "DIRECT" if conflict.kind == "system" else conflict.kind.upper()
            print(f"\n{index}. [{category}] {binding.display()} — {binding.action_name()} ({binding.action})")
            for shortcut in conflict.shortcuts:
                print(f"   macOS: {shortcut.stroke.display()} — {shortcut.label}")
                print(f"          {shortcut.source}")
            for other_binding in conflict.related:
                print(f"   IntelliJ: {other_binding.display()} — {other_binding.action_name()} ({other_binding.action})")
            if conflict.suggestions:
                print("   Try in IntelliJ: " + " or ".join(
                    f"{s.display()} [{s.idea()}]" for s in conflict.suggestions
                ))
            else:
                print("   No free modifier variation found; choose a replacement manually.")
    else:
        print("\nNo conflicts found in the scanned shortcuts.")
    for warning in dict.fromkeys(data.warnings):
        print(f"\nWarning: {warning}", file=sys.stderr)
    if report:
        print(f"\nFull report and fix steps: {report}")
    if data.applied:
        print(f"\nApplied {len(data.applied)} confirmed change(s) during guided resolution; backups are listed above.")
    else:
        print("No settings were changed.")


def ui_payload(data: ScanData, conflicts: list[Conflict]) -> dict:
    items = []
    for index, conflict in enumerate(conflicts):
        item = conflict_to_dict(conflict)
        system = [s for s in conflict.shortcuts if s.kind == "system"]
        item["id"] = str(index)
        item["mac_editable"] = bool(system) and all(s.identifier for s in system)
        items.append(item)
    return {
        "keymap": data.keymap_name,
        "config": str(data.config) if data.config else None,
        "app": str(data.app) if data.app else None,
        "effective_shortcut_count": len(data.bindings),
        "warnings": list(dict.fromkeys(data.warnings)),
        "applied_changes": data.applied,
        "conflicts": items,
    }


class LocalUIState:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.lock = threading.Lock()
        self.data: ScanData
        self.conflicts: list[Conflict]
        self.refresh()

    def refresh(self) -> dict:
        self.data, self.conflicts = perform_scan(self.args)
        self.data.applied = self.args._applied
        return ui_payload(self.data, self.conflicts)

    def payload(self) -> dict:
        with self.lock:
            return ui_payload(self.data, self.conflicts)

    def rescan(self) -> dict:
        with self.lock:
            return self.refresh()

    def apply(self, operations: object) -> dict:
        with self.lock:
            if not isinstance(operations, list) or not operations or len(operations) > len(self.conflicts):
                raise ScanError("Select at least one valid conflict operation.")
            by_id = {str(index): conflict for index, conflict in enumerate(self.conflicts)}
            allowed = {"idea-disable", "idea-change", "mac-disable", "mac-change"}
            plan = []
            seen_ids: set[str] = set()
            seen_mac_hotkeys: set[str] = set()
            seen_idea_bindings: set[tuple[str, Stroke, Stroke | None]] = set()
            planned_replacements: set[Stroke] = set()
            for operation in operations:
                if not isinstance(operation, dict):
                    raise ScanError("Invalid operation format.")
                conflict_id = str(operation.get("id", ""))
                action = operation.get("action")
                if conflict_id in seen_ids or conflict_id not in by_id or action not in allowed:
                    raise ScanError("The conflict list changed or an operation is invalid. Rescan and try again.")
                seen_ids.add(conflict_id)
                conflict = by_id[conflict_id]
                is_mac = action.startswith("mac-")
                changing = action.endswith("-change")
                replacement: Stroke | None = None
                if changing:
                    raw = operation.get("replacement")
                    if not isinstance(raw, str) or not raw.strip():
                        raise ScanError(f"Enter a replacement for {conflict.binding.action_name()}.")
                    replacement = parse_idea_stroke(raw)
                    if not replacement:
                        raise ScanError(f"Cannot parse replacement '{raw}' for {conflict.binding.action_name()}.")
                    validate_replacement(replacement, conflict, self.data, is_mac)
                    if replacement in planned_replacements:
                        raise ScanError(f"Two planned changes use {replacement.display()}; choose unique replacements.")
                    planned_replacements.add(replacement)
                if is_mac:
                    editable = MacOSHotkeyEditor.editable_shortcuts(conflict)
                    identifiers = {s.identifier for s in editable}
                    if seen_mac_hotkeys & identifiers:
                        raise ScanError("Multiple selected rows target the same macOS hotkey. Resolve that hotkey on one row only.")
                    seen_mac_hotkeys.update(identifiers)
                else:
                    target = (conflict.binding.action, conflict.binding.first, conflict.binding.second)
                    if target in seen_idea_bindings:
                        raise ScanError(f"{conflict.binding.action_name()} is selected more than once. Keep one IntelliJ-side operation for that binding.")
                    seen_idea_bindings.add(target)
                plan.append((conflict, action, replacement))
            if any(not action.startswith("mac-") for _, action, _ in plan) and intellij_is_running():
                raise ScanError("Quit IntelliJ IDEA before applying IntelliJ-side changes, then select Rescan and apply again.")
            results = []
            for original_conflict, action, replacement in plan:
                try:
                    self.data, current_conflicts = perform_scan(self.args)
                    self.data.applied = self.args._applied
                    binding = next(
                        (b for b in self.data.bindings
                         if b.action == original_conflict.binding.action
                         and b.first == original_conflict.binding.first
                         and b.second == original_conflict.binding.second),
                        None,
                    )
                    if action.startswith("mac-"):
                        message = MacOSHotkeyEditor(self.args.system_plist, self.args.backup_root).apply(original_conflict, replacement)
                    else:
                        if binding is None:
                            raise ScanError(f"{original_conflict.binding.action} changed or disappeared; rescan before editing it.")
                        message = IntelliJKeymapEditor(self.data, self.args.backup_root).apply(binding, replacement)
                    self.args._applied.append(message)
                    results.append({"ok": True, "message": message})
                except (ScanError, OSError) as exc:
                    results.append({"ok": False, "message": str(exc)})
            self.data, self.conflicts = perform_scan(self.args)
            self.data.applied = self.args._applied
            response = ui_payload(self.data, self.conflicts)
            response.update({"ok": all(result["ok"] for result in results), "results": results})
            return response


class LocalUIServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler, state: LocalUIState, token: str):
        super().__init__(address, handler)
        self.state = state
        self.token = token


class LocalUIHandler(http.server.BaseHTTPRequestHandler):
    server: LocalUIServer

    def authorized(self, query: dict[str, list[str]]) -> bool:
        supplied = query.get("token", [""])[0]
        return secrets.compare_digest(supplied, self.server.token)

    def send_bytes(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status: int, payload: dict) -> None:
        self.send_bytes(status, "application/json; charset=utf-8", json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        if not self.authorized(query):
            self.send_json(403, {"error": "Invalid or missing local session token."})
            return
        if parsed.path == "/":
            self.send_bytes(200, "text/html; charset=utf-8", UI_HTML.encode("utf-8"))
        elif parsed.path == "/api/state":
            try:
                payload = self.server.state.rescan() if query.get("refresh") == ["1"] else self.server.state.payload()
                self.send_json(200, payload)
            except (ScanError, OSError) as exc:
                self.send_json(500, {"error": str(exc)})
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        if not self.authorized(query):
            self.send_json(403, {"error": "Invalid or missing local session token."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 2_000_000:
                raise ScanError("Request is too large.")
            payload = json.loads(self.rfile.read(length) or b"{}")
            if parsed.path == "/api/apply":
                self.send_json(200, self.server.state.apply(payload.get("operations")))
            elif parsed.path == "/api/shutdown":
                self.send_json(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            else:
                self.send_json(404, {"error": "Not found"})
        except (ScanError, OSError, ValueError, json.JSONDecodeError) as exc:
            self.send_json(400, {"error": str(exc)})
        except Exception as exc:
            self.send_json(500, {"error": f"Unexpected local error: {exc}"})

    def log_message(self, format_string: str, *args) -> None:
        # Do not log query strings: they contain the per-session capability token.
        sys.stderr.write(f"Local UI: {self.command} {urllib.parse.urlparse(self.path).path}\n")


def run_ui(args: argparse.Namespace) -> int:
    state = LocalUIState(args)
    token = secrets.token_urlsafe(32)
    try:
        server = LocalUIServer(("127.0.0.1", 0), LocalUIHandler, state, token)
    except OSError as exc:
        raise ScanError(f"Could not start the local UI: {exc}") from exc
    url = f"http://127.0.0.1:{server.server_port}/?token={urllib.parse.quote(token)}"
    print(f"Shortcut Doctor UI: {url}", flush=True)
    print("Only this local browser session can apply changes. Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\nStopping Shortcut Doctor UI.")
    finally:
        server.server_close()
    return 0


UI_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>Shortcut Doctor — IntelliJ ↔ macOS</title>
<style>
:root {
  --blue: oklch(0.51 0.22 262);
  --blue-dark: oklch(0.43 0.19 262);
  --blue-soft: oklch(0.96 0.025 262);
  --ink: oklch(0.23 0.025 260);
  --muted: oklch(0.47 0.025 260);
  --paper: oklch(0.995 0.002 250);
  --canvas: oklch(0.968 0.006 250);
  --line: oklch(0.89 0.01 250);
  --line-strong: oklch(0.79 0.018 250);
  --good: oklch(0.48 0.13 155);
  --warn: oklch(0.48 0.13 65);
  --bad: oklch(0.5 0.18 25);
  --radius: 10px;
  color-scheme: light;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body {
  margin: 0;
  min-height: 100dvh;
  background: var(--canvas);
  color: var(--ink);
  font: 16px/1.55 Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
button, input, select { font: inherit; }
button, select, input { min-height: 44px; }
button { cursor: pointer; }
button:disabled { cursor: not-allowed; opacity: .5; }
button, select, input {
  border: 1px solid var(--line-strong);
  border-radius: 7px;
  background: var(--paper);
  color: var(--ink);
  transition: border-color .15s ease, background-color .15s ease, color .15s ease, transform .15s ease;
}
button:hover:not(:disabled) { border-color: var(--blue); }
button:active:not(:disabled) { transform: scale(.98); }
:focus-visible { outline: 3px solid var(--blue); outline-offset: 3px; }
.header {
  background: var(--paper);
  border-bottom: 1px solid var(--line);
}
.header-inner {
  max-width: 1480px;
  margin: 0 auto;
  padding: 24px 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
}
h1 { margin: 0; font-size: 28px; line-height: 1.2; letter-spacing: -.025em; }
h2 { margin: 0; font-size: 18px; line-height: 1.3; }
h3 { margin: 0; font-size: 16px; }
p { margin: 0; }
.subtitle { margin-top: 5px; color: var(--muted); }
.local-status {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--muted);
  font-family: "JetBrains Mono", "SFMono-Regular", Consolas, monospace;
  font-size: 12px;
  white-space: nowrap;
}
.local-status::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: var(--good); }
.workspace {
  max-width: 1480px;
  margin: 0 auto;
  padding: 24px 28px 48px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 24px;
  align-items: start;
}
.main { min-width: 0; }
.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 20px;
  margin-bottom: 20px;
  color: var(--muted);
  font-size: 14px;
}
.meta strong { color: var(--ink); font-weight: 600; }
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.search {
  flex: 1 1 240px;
  min-width: 0;
  padding: 0 12px;
}
.filters { display: flex; flex-wrap: wrap; gap: 4px; }
.filter {
  min-height: 44px;
  padding: 0 12px;
  border-color: transparent;
  background: transparent;
  color: var(--muted);
  font-size: 14px;
}
.filter.active { background: var(--blue-soft); color: var(--blue-dark); border-color: var(--blue); }
.bulk {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid var(--line-strong);
}
.bulk-buttons { display: flex; flex-wrap: wrap; gap: 8px; }
.text-button { padding: 0 10px; border-color: transparent; background: transparent; color: var(--blue-dark); font-size: 14px; }
.text-button:hover:not(:disabled) { background: var(--blue-soft); }
.conflict-list { background: var(--paper); border-bottom: 1px solid var(--line); }
.conflict-row {
  display: grid;
  grid-template-columns: 44px minmax(0, 1fr) minmax(230px, 280px);
  gap: 16px;
  padding: 20px 16px;
  border-top: 1px solid var(--line);
  background: var(--paper);
  transition: background-color .2s ease;
}
.conflict-row:first-child { border-top: 0; }
.conflict-row.selected { background: var(--blue-soft); }
.check-wrap { display: flex; justify-content: center; width: 44px; min-height: 44px; cursor: pointer; }
.row-check { margin: 4px 0 0; width: 20px; height: 20px; accent-color: var(--blue); cursor: pointer; }
.row-main { min-width: 0; }
.shortcut-line { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.shortcut {
  font-family: "JetBrains Mono", "SFMono-Regular", Consolas, monospace;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -.02em;
}
.badge {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 1px 7px;
  border: 1px solid var(--line-strong);
  border-radius: 5px;
  color: var(--muted);
  font-family: "JetBrains Mono", "SFMono-Regular", Consolas, monospace;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: .06em;
}
.badge.system { color: var(--bad); border-color: oklch(0.82 0.07 25); }
.badge.intellij { color: var(--warn); border-color: oklch(0.82 0.07 65); }
.action-name { margin-top: 4px; font-weight: 600; }
.action-id, .mac-line, .field-label, .hint {
  font-family: "JetBrains Mono", "SFMono-Regular", Consolas, monospace;
}
.action-id { margin-top: 2px; color: var(--muted); font-size: 12px; overflow-wrap: anywhere; }
.macos { margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--line); }
.mac-line { margin-top: 4px; color: var(--muted); font-size: 12px; overflow-wrap: anywhere; }
.mac-line strong { color: var(--ink); font-weight: 600; }
.row-controls { min-width: 0; }
.field-label { display: block; margin-bottom: 5px; color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .07em; }
.row-action, .replacement { width: 100%; padding: 0 10px; font-size: 14px; }
.replacement { margin-top: 8px; font-family: "JetBrains Mono", "SFMono-Regular", Consolas, monospace; }
.replacement[hidden] { display: none; }
.suggestions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.suggestion {
  min-height: 44px;
  padding: 2px 8px;
  color: var(--blue-dark);
  background: var(--paper);
  border-color: var(--line);
  font-family: "JetBrains Mono", "SFMono-Regular", Consolas, monospace;
  font-size: 12px;
}
.aside { position: sticky; top: 24px; display: grid; gap: 16px; }
.panel { padding: 20px; background: var(--paper); border: 1px solid var(--line); border-radius: var(--radius); }
.panel p { color: var(--muted); font-size: 14px; }
.selection-count { margin: 12px 0 20px; color: var(--ink); }
.selection-count strong { display: block; font-size: 36px; line-height: 1.1; letter-spacing: -.04em; }
.primary {
  width: 100%;
  padding: 0 16px;
  border-color: var(--blue);
  background: var(--blue);
  color: var(--paper);
  font-weight: 650;
}
.primary:hover:not(:disabled) { background: var(--blue-dark); border-color: var(--blue-dark); }
.secondary { padding: 0 13px; background: var(--paper); }
.aside .secondary { width: 100%; margin-top: 8px; }
.hint { margin-top: 12px !important; font-size: 12px !important; }
.status { display: none; margin-bottom: 16px; padding: 12px 14px; border-radius: 7px; border: 1px solid var(--line-strong); background: var(--paper); }
.status.visible { display: block; }
.status.error { color: var(--bad); border-color: oklch(0.82 0.07 25); }
.status.success { color: var(--good); border-color: oklch(0.82 0.06 155); }
.empty { padding: 48px 20px; text-align: center; background: var(--paper); border: 1px dashed var(--line-strong); }
.empty h2 { margin-bottom: 8px; }
.empty p { color: var(--muted); }
.results { max-height: 320px; overflow: auto; margin: 12px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; color: var(--muted); font: 12px/1.55 "JetBrains Mono", "SFMono-Regular", Consolas, monospace; }
dialog {
  width: min(620px, calc(100vw - 32px));
  max-height: 80dvh;
  padding: 0;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--paper);
  color: var(--ink);
  box-shadow: 0 24px 70px oklch(0.2 0.02 260 / .2);
}
dialog::backdrop { background: oklch(0.2 0.02 260 / .45); }
.dialog-body { padding: 24px; }
.dialog-body p { margin-top: 8px; color: var(--muted); }
.confirm-list { max-height: 300px; overflow: auto; margin: 18px 0; padding: 0; list-style: none; border-top: 1px solid var(--line); }
.confirm-list li { padding: 10px 0; border-bottom: 1px solid var(--line); font-size: 14px; }
.confirm-list code { display: block; color: var(--muted); overflow-wrap: anywhere; }
.dialog-actions { display: flex; justify-content: flex-end; gap: 8px; }
.dialog-actions .primary { width: auto; }
.loading { opacity: .65; pointer-events: none; }
@media (max-width: 980px) {
  .workspace { grid-template-columns: minmax(0, 1fr); }
  .aside { position: static; grid-row: 1; }
  .panel { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 16px; align-items: center; }
  .panel h2, .panel .hint { grid-column: 1 / -1; }
  .selection-count { margin: 0; }
}
@media (max-width: 700px) {
  .header-inner, .workspace { padding-left: 16px; padding-right: 16px; }
  .header-inner { align-items: flex-start; }
  .local-status { white-space: normal; text-align: right; }
  .conflict-row { grid-template-columns: 44px minmax(0, 1fr); padding: 16px 4px; gap: 8px; }
  .row-controls { grid-column: 2; }
  .panel { display: block; }
  .selection-count { margin: 12px 0 20px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition: none !important; scroll-behavior: auto !important; }
}
</style>
</head>
<body>
<header class="header">
  <div class="header-inner">
    <div>
      <h1>Shortcut Doctor</h1>
      <p class="subtitle">IntelliJ &amp; macOS shortcut conflict resolver</p>
    </div>
    <div class="local-status">Local session · nothing changes until Apply</div>
  </div>
</header>
<div class="workspace">
  <main class="main">
    <div id="meta" class="meta" aria-live="polite"></div>
    <div id="status" class="status" role="status" aria-live="polite"></div>
    <div class="toolbar">
      <input id="search" class="search" type="search" placeholder="Search action, shortcut, or macOS feature" aria-label="Search conflicts">
      <div class="filters" role="group" aria-label="Filter conflicts">
        <button class="filter active" data-filter="all">All</button>
        <button class="filter" data-filter="system">Direct</button>
        <button class="filter" data-filter="intellij">IntelliJ</button>
        <button class="filter" data-filter="service">Services</button>
        <button class="filter" data-filter="menu">Menu overrides</button>
      </div>
    </div>
    <div class="bulk">
      <span id="visible-count" class="subtitle"></span>
      <div class="bulk-buttons">
        <button id="select-visible" class="text-button">Select visible</button>
        <button id="clear-selection" class="text-button">Clear selection</button>
        <button id="refresh" class="text-button">Rescan</button>
      </div>
    </div>
    <section id="conflicts" class="conflict-list" aria-label="All shortcut conflicts"></section>
  </main>
  <aside class="aside">
    <section class="panel">
      <h2>Your resolution plan</h2>
      <p class="selection-count"><strong id="selected-count">0</strong> conflict(s) selected</p>
      <button id="apply" class="primary" disabled>Review &amp; apply selected</button>
      <button id="finish" class="secondary">Finish local session</button>
      <p class="hint">Choose an action on each selected row. IntelliJ must be quit before IntelliJ-side edits. Backups are created automatically.</p>
    </section>
    <section id="results-panel" class="panel" hidden>
      <h2>Last apply results</h2>
      <pre id="results" class="results"></pre>
    </section>
  </aside>
</div>
<dialog id="confirm-dialog" aria-labelledby="confirm-title">
  <div class="dialog-body">
    <h2 id="confirm-title">Apply these changes?</h2>
    <p>Only the operations below will run. Existing settings are backed up first.</p>
    <ul id="confirm-list" class="confirm-list"></ul>
    <div class="dialog-actions">
      <button id="cancel-apply" class="secondary">Cancel</button>
      <button id="confirm-apply" class="primary">Apply changes</button>
    </div>
  </div>
</dialog>
<script>
const token = new URLSearchParams(location.search).get('token') || '';
const state = {
  conflicts: [], meta: {}, selected: new Set(), actions: new Map(), replacements: new Map(),
  filter: 'all', query: '', busy: false
};
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const actionLabels = {
  'idea-disable': 'Disable in IntelliJ', 'idea-change': 'Change in IntelliJ',
  'mac-disable': 'Disable in macOS', 'mac-change': 'Change in macOS'
};
function api(path, options = {}) {
  return fetch(path + (path.includes('?') ? '&' : '?') + 'token=' + encodeURIComponent(token), {
    ...options, headers: {'Content-Type': 'application/json', ...(options.headers || {})}
  }).then(async response => {
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.error || `Request failed (${response.status})`);
    return body;
  });
}
function showStatus(message, type = '') {
  const node = $('status');
  node.textContent = message;
  node.className = 'status visible' + (type ? ' ' + type : '');
  if (!message) node.className = 'status';
}
function visibleConflicts() {
  const query = state.query.toLowerCase();
  return state.conflicts.filter(c => {
    if (state.filter !== 'all' && c.type !== state.filter) return false;
    if (!query) return true;
    const text = [c.intellij.action_id, c.intellij.action_name, c.intellij.shortcut,
      ...c.macos.flatMap(m => [m.label, m.display, m.source]),
      ...(c.related_intellij || []).flatMap(b => [b.action_id, b.action_name, b.shortcut])].join(' ').toLowerCase();
    return text.includes(query);
  });
}
function replacementFor(c) {
  return state.replacements.get(c.id) || c.suggestions[0]?.first_keystroke || '';
}
function renderMeta() {
  const m = state.meta;
  $('meta').innerHTML = `<span>Keymap <strong>${esc(m.keymap)}</strong></span>
    <span><strong>${esc(m.effective_shortcut_count)}</strong> IntelliJ bindings</span>
    <span><strong>${state.conflicts.length}</strong> conflicts</span>
    <span title="${esc(m.config)}">${esc(m.config || 'Configuration not found')}</span>`;
}
function rowHTML(c) {
  const selected = state.selected.has(c.id);
  const action = state.actions.get(c.id) || '';
  const changing = action.endsWith('-change');
  const suggestions = c.suggestions.map(s => `<button class="suggestion" data-id="${c.id}" data-value="${esc(s.first_keystroke)}" title="Use ${esc(s.first_keystroke)}">${esc(s.display)}</button>`).join('');
  const macos = c.type === 'intellij'
    ? `<p class="mac-line">Also claimed by (context-dependent):</p>` + (c.related_intellij || []).map(b => `<p class="mac-line"><strong>${esc(b.shortcut)}</strong> ${esc(b.action_name)}<br>${esc(b.action_id)} · ${esc(b.defined_in_keymap)}</p>`).join('')
    : c.macos.map(m => `<p class="mac-line"><strong>${esc(m.display)}</strong> ${esc(m.label)}<br>${esc(m.source)}</p>`).join('');
  return `<article class="conflict-row${selected ? ' selected' : ''}" data-row="${c.id}">
    <label class="check-wrap"><input class="row-check" type="checkbox" data-id="${c.id}" ${selected ? 'checked' : ''} aria-label="Select ${esc(c.intellij.action_name)}"></label>
    <div class="row-main">
      <div class="shortcut-line"><span class="shortcut">${esc(c.intellij.shortcut)}</span><span class="badge ${esc(c.type)}">${esc(c.type)}</span></div>
      <p class="action-name">${esc(c.intellij.action_name)}</p>
      <p class="action-id">${esc(c.intellij.action_id)} · ${esc(c.intellij.defined_in_keymap)}</p>
      <div class="macos">${macos}</div>
    </div>
    <div class="row-controls">
      <label class="field-label" for="action-${c.id}">Resolution</label>
      <select id="action-${c.id}" class="row-action" data-id="${c.id}">
        <option value="" ${!action ? 'selected' : ''}>Choose what to change</option>
        <option value="idea-disable" ${action === 'idea-disable' ? 'selected' : ''}>Disable in IntelliJ</option>
        <option value="idea-change" ${action === 'idea-change' ? 'selected' : ''}>Change in IntelliJ</option>
        <option value="mac-disable" ${action === 'mac-disable' ? 'selected' : ''} ${c.mac_editable ? '' : 'disabled'}>Disable in macOS</option>
        <option value="mac-change" ${action === 'mac-change' ? 'selected' : ''} ${c.mac_editable ? '' : 'disabled'}>Change in macOS</option>
      </select>
      <input class="replacement" data-id="${c.id}" value="${esc(replacementFor(c))}" ${changing ? '' : 'hidden'} aria-label="Replacement keystroke" placeholder="control alt SPACE" spellcheck="false">
      <div class="suggestions">${suggestions}</div>
    </div>
  </article>`;
}
function render() {
  renderMeta();
  const visible = visibleConflicts();
  $('visible-count').textContent = `${visible.length} shown · ${state.conflicts.length} total`;
  $('selected-count').textContent = state.selected.size;
  $('apply').disabled = state.busy || state.selected.size === 0;
  document.querySelectorAll('.filter').forEach(button => {
    const filter = button.dataset.filter;
    const count = filter === 'all' ? state.conflicts.length : state.conflicts.filter(c => c.type === filter).length;
    button.classList.toggle('active', filter === state.filter);
    const labels = {all: 'All', system: 'Direct', intellij: 'IntelliJ', service: 'Services', menu: 'Menu overrides'};
    button.textContent = `${labels[filter]} ${count}`;
  });
  if (!visible.length) {
    const message = state.conflicts.length ? 'No conflicts match this search or filter.' : 'No conflicts remain in the scanned shortcuts.';
    $('conflicts').innerHTML = `<div class="empty"><h2>${state.conflicts.length ? 'No matches' : 'All clear'}</h2><p>${message}</p></div>`;
  } else {
    $('conflicts').innerHTML = visible.map(rowHTML).join('');
  }
}
function selectRow(id, checked) {
  if (checked) state.selected.add(id); else state.selected.delete(id);
  render();
}
$('conflicts').addEventListener('change', event => {
  const id = event.target.dataset.id;
  if (event.target.classList.contains('row-check')) selectRow(id, event.target.checked);
  if (event.target.classList.contains('row-action')) {
    state.actions.set(id, event.target.value);
    if (event.target.value) state.selected.add(id);
    render();
  }
});
$('conflicts').addEventListener('input', event => {
  if (event.target.classList.contains('replacement')) state.replacements.set(event.target.dataset.id, event.target.value.trim());
});
$('conflicts').addEventListener('click', event => {
  if (!event.target.classList.contains('suggestion')) return;
  const id = event.target.dataset.id;
  state.replacements.set(id, event.target.dataset.value);
  state.actions.set(id, 'idea-change');
  state.selected.add(id);
  render();
  document.querySelector(`.replacement[data-id="${id}"]`)?.focus();
});
document.querySelectorAll('.filter').forEach(button => button.addEventListener('click', () => {
  state.filter = button.dataset.filter;
  render();
}));
$('search').addEventListener('input', event => { state.query = event.target.value; render(); });
$('select-visible').addEventListener('click', () => { visibleConflicts().forEach(c => state.selected.add(c.id)); render(); });
$('clear-selection').addEventListener('click', () => { state.selected.clear(); render(); });
async function load(clearPlan = false, rescan = false) {
  state.busy = true;
  showStatus('Scanning IntelliJ and macOS…');
  try {
    const payload = await api('/api/state' + (rescan ? '?refresh=1' : ''));
    state.conflicts = payload.conflicts;
    state.meta = payload;
    if (clearPlan) {
      state.selected.clear(); state.actions.clear(); state.replacements.clear();
    } else {
      const ids = new Set(state.conflicts.map(c => c.id));
      state.selected = new Set([...state.selected].filter(id => ids.has(id)));
    }
    showStatus('');
    render();
  } catch (error) { showStatus(error.message, 'error'); }
  finally { state.busy = false; render(); }
}
$('refresh').addEventListener('click', () => load(true, true));
$('apply').addEventListener('click', () => {
  const chosen = state.conflicts.filter(c => state.selected.has(c.id));
  const missingAction = chosen.find(c => !state.actions.get(c.id));
  if (missingAction) {
    showStatus(`Choose a resolution for ${missingAction.intellij.action_name}.`, 'error');
    $(`action-${missingAction.id}`)?.focus();
    return;
  }
  const missingReplacement = chosen.find(c => state.actions.get(c.id).endsWith('-change') && !replacementFor(c));
  if (missingReplacement) {
    showStatus(`Enter a replacement for ${missingReplacement.intellij.action_name}.`, 'error');
    return;
  }
  $('confirm-list').innerHTML = chosen.map(c => {
    const action = state.actions.get(c.id);
    const replacement = action.endsWith('-change') ? ` → ${replacementFor(c)}` : '';
    return `<li><strong>${esc(c.intellij.shortcut)} · ${esc(actionLabels[action])}${esc(replacement)}</strong><code>${esc(c.intellij.action_id)}</code></li>`;
  }).join('');
  $('confirm-dialog').showModal();
});
$('cancel-apply').addEventListener('click', () => $('confirm-dialog').close());
$('confirm-dialog').addEventListener('click', event => {
  if (event.target === $('confirm-dialog')) $('confirm-dialog').close();
});
$('confirm-apply').addEventListener('click', async () => {
  $('confirm-dialog').close();
  const operations = state.conflicts.filter(c => state.selected.has(c.id)).map(c => ({
    id: c.id, action: state.actions.get(c.id), replacement: replacementFor(c)
  }));
  state.busy = true;
  document.body.classList.add('loading');
  showStatus(`Applying ${operations.length} operation(s)…`);
  render();
  try {
    const payload = await api('/api/apply', {method: 'POST', body: JSON.stringify({operations})});
    state.conflicts = payload.conflicts;
    state.meta = payload;
    state.selected.clear(); state.actions.clear(); state.replacements.clear();
    const messages = payload.results.map(r => `${r.ok ? 'OK' : 'ERROR'} · ${r.message}`).join('\n\n');
    $('results').textContent = messages;
    $('results-panel').hidden = false;
    showStatus(payload.ok ? 'Selected changes applied. Rescan complete.' : 'Some operations failed. Review Last apply results.', payload.ok ? 'success' : 'error');
  } catch (error) { showStatus(error.message, 'error'); }
  finally {
    state.busy = false;
    document.body.classList.remove('loading');
    render();
  }
});
$('finish').addEventListener('click', async () => {
  if (!confirm('Close this local Shortcut Doctor session? Any unapplied plan will be discarded.')) return;
  try { await api('/api/shutdown', {method: 'POST', body: '{}'}); } catch (_) {}
  document.body.innerHTML = '<main class="empty" style="max-width:640px;margin:15vh auto"><h1>Session finished</h1><p>You can close this tab.</p></main>';
});
load(true);
</script>
</body>
</html>
"""


def list_installations() -> int:
    configs = discover_configs()
    apps = discover_apps()
    print("IntelliJ configuration directories:")
    for path in configs:
        active, _ = read_active_keymap(path)
        custom = list((path / "keymaps").glob("*.xml")) if (path / "keymaps").is_dir() else []
        print(f"  {path}\n    active: {active}; custom keymaps: {len(custom)}")
    if not configs:
        print("  none found")
    print("\nIntelliJ application bundles:")
    for path in apps:
        print(f"  {path} ({app_bundle_id(path) or 'unknown bundle ID'})")
    if not apps:
        print("  none found")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Find IntelliJ IDEA shortcuts that collide with macOS, and suggest unused replacements.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  python3 intellij-shortcut-doctor.py
  python3 intellij-shortcut-doctor.py --ui
  python3 intellij-shortcut-doctor.py --resolve
  python3 intellij-shortcut-doctor.py --open
  python3 intellij-shortcut-doctor.py --list
  python3 intellij-shortcut-doctor.py --keymap 'Mac OS X 10.5+' --print-only
  python3 intellij-shortcut-doctor.py --config "$HOME/Library/Application Support/JetBrains/IntelliJIdea2026.3" --app "/Applications/IntelliJ IDEA.app"

Scanning is read-only. --ui and --resolve apply only confirmed changes and create backups.
Requires Python 3.10+ and no third-party packages.
""",
    )
    parser.add_argument("--config", help="IntelliJ configuration directory (auto-detected by default)")
    parser.add_argument("--app", help="IntelliJ .app bundle used to read built-in keymaps")
    parser.add_argument("--keymap", help="Keymap name to scan instead of the active keymap")
    parser.add_argument("--list", action="store_true", help="List detected IntelliJ configurations and apps, then exit")
    parser.add_argument("--resolve", action="store_true", help="Interactively disable or reassign conflicting shortcuts in IntelliJ or macOS")
    parser.add_argument("--ui", action="store_true", help="Open a local browser UI showing all conflicts at once")
    parser.add_argument("--no-browser", action="store_true", help="With --ui, print the local URL without opening a browser")
    parser.add_argument("--output", default="IntelliJ Shortcut Conflicts.md", help="Markdown report path")
    parser.add_argument("--json", metavar="PATH", help="Also write machine-readable results to PATH")
    parser.add_argument("--print-only", action="store_true", help="Do not write a Markdown report")
    parser.add_argument("--open", action="store_true", help="Open the Markdown report after scanning (macOS)")
    parser.add_argument("--system-plist", help=argparse.SUPPRESS)  # Offline fixture/advanced use.
    parser.add_argument("--backup-root", help=argparse.SUPPRESS)  # Backup location override.
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.list:
        return list_installations()
    try:
        args._applied = []
        if args.ui and args.resolve:
            raise ScanError("Choose either --ui or --resolve, not both.")
        if args.ui:
            return run_ui(args)
        data, conflicts = perform_scan(args)
        if args.resolve:
            data, conflicts = resolve_interactively(args, data, conflicts)
        data.applied = args._applied
        report_path: pathlib.Path | None = None
        if not args.print_only:
            report_path = pathlib.Path(args.output).expanduser()
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(render_markdown(data, conflicts), encoding="utf-8")
        if args.json:
            json_path = pathlib.Path(args.json).expanduser()
            json_path.parent.mkdir(parents=True, exist_ok=True)
            write_json(json_path, data, conflicts)
        print_terminal(data, conflicts, report_path)
        if args.open:
            if not report_path:
                raise ScanError("--open requires a report; remove --print-only.")
            if sys.platform != "darwin":
                raise ScanError("--open is supported only on macOS.")
            subprocess.run(["open", str(report_path)], check=False)
        return 0
    except ScanError as exc:
        parser.exit(2, f"error: {exc}\n")
    except OSError as exc:
        parser.exit(2, f"error: {exc}\n")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
