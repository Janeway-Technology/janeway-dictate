<!-- readme-kopf:anfang (erzeugt: dev/readme-kopf.py) -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Janeway-Technology/.github/main/assets/wortmarken/janeway-dictate-dunkel.svg">
    <img alt="Janeway Dictate" src="https://raw.githubusercontent.com/Janeway-Technology/.github/main/assets/wortmarken/janeway-dictate-hell.svg" width="440">
  </picture>
</p>

<p align="center"><b>Janeway Dictate: Push-to-Talk-Spracherkennung für GNOME und Linux mit faster-whisper</b></p>

<p align="center"><a href="https://github.com/Janeway-Technology">Janeway Technology</a> › <a href="https://github.com/Janeway-Technology#weitere-janeway-projekte">Weitere Janeway Projekte</a> › Dictate</p>
<!-- readme-kopf:ende -->

Push-to-Talk Speech-to-Text for GNOME/Linux.

Click the panel icon or press a hotkey, speak, and your speech is transcribed offline using [faster-whisper](https://github.com/guillaumekln/faster-whisper). The result is copied to your clipboard.

## Features

- **Offline transcription** using faster-whisper (runs entirely on your machine)
- **GNOME Shell Extension** with panel icon (left-click to toggle, right-click for settings)
- **Recording Pill**: floating overlay widget with audio visualization during recording
- **3 animation styles**: Smooth (scale+slide), Bounce (spring physics), Minimal (in-place crossfade)
- **Processing visualization**: pill morphs to spinning circle, shows checkmark on completion
- **5 visualization types**: Bars, Waveform, Pulse, Circle, Equalizer (default: 15 bars)
- **15 built-in notification sounds** with per-sound volume control
- **Full customization** via GNOME Preferences panel (right-click → Settings → Alle Einstellungen)
- **Theme system**: 12 built-in presets (Jaynix (default, matches the Jaynix desktop: blue → magenta → red gradient, tinted glass), Jaynix Hell, Standard, Neon, Minimal, Ocean, Sunset, Aurora, Cherry, Forest, Midnight, Rosé) + custom themes
- **Dark/Light mode**: follows GNOME system color scheme
- **Settings & theme export/import** as JSON
- **Optional GNOME notifications** (disabled by default)
- **Clipboard integration**: Jane copies the text; the extension sets it through GNOME Shell
- **Multiple Whisper models**: tiny / base / small / medium / large-v3 / turbo, optional GPU (`device`, `compute_type`)
- **Plain-language errors, `--check` diagnostics and a log file** (see Advanced configuration)
- **CLI control**: `--toggle`, `--start`, `--stop` forward to `jane diktat ...`
- **D-Bus engine**: `io.janeway.Dictate1.Transcribe(path, language)`; `de.jt.Dictate` stays as an alias

## Demo

Try the interactive browser simulation to preview all settings, animations and themes before installing:

**[Open Demo](https://lpritzkow21.github.io/jt-dictate/simulation.html)** *(or open `simulation.html` locally)*

- Left-click the mic icon to start/stop recording
- Right-click for the context menu
- Configure everything in Settings (Rechtsklick → Alle Einstellungen)
- Export your settings as JSON and import them after installation

## Requirements

- GNOME Shell 45+ (GNOME 45, 46, 47, 48, 49)
- Python 3.10+
- Wayland: `wl-clipboard` / X11: `xclip`

### Supported Distributions

| Distribution | Package Manager | Status |
|---|---|---|
| **Arch Linux** | pacman | Tested |
| **Fedora** | dnf | Untested |
| **Debian** | apt | Untested |
| **Ubuntu** | apt | Untested |
| **openSUSE** | zypper | Untested |

> **Note:** This extension has only been tested on Arch Linux so far. The install script supports Arch, Fedora, Debian, and Ubuntu-based systems, but there may be edge cases on untested distributions. If you run into issues, please open an issue.

## Installation

```bash
git clone https://github.com/lpritzkow21/jt-dictate.git
cd jt-dictate
./install.sh
```

The install script will:
1. Detect your distribution and package manager (pacman, dnf, apt, zypper)
2. Install system dependencies automatically
3. Create a Python virtual environment with all packages
4. Install the GNOME Shell Extension (including preferences panel)
5. Set up autostart and desktop entry

After installation:

```bash
# On Wayland: log out and back in for the extension to load
# On X11: Alt+F2 -> r -> Enter

# The engine starts on demand (D-Bus activation); by hand: jt-dictate --engine
```

### Manual Dependency Installation

If the install script doesn't work for your distro, install these manually:

**Arch:**
```bash
sudo pacman -S python python-pip python-gobject python-dbus libnotify wl-clipboard
```

**Fedora:**
```bash
sudo dnf install python3 python3-pip python3-gobject python3-dbus libnotify wl-clipboard
```

**Debian / Ubuntu:**
```bash
sudo apt install python3 python3-pip python3-venv python3-gi python3-dbus libnotify-bin wl-clipboard
```

Then run `./install.sh` again.

## Usage

### Panel Icon
- **Left-click**: Start/stop recording
- **Right-click**: Open settings menu

### Recording Pill
When recording starts, a floating pill overlay appears on screen with:
- Audio visualization (configurable type)
- Microphone icon (customizable)
- Configurable position, size, colors, and effects

### CLI
```bash
jt-dictate --check      # Check setup: model, dependencies, Jane, clipboard, settings in use
jt-dictate --download   # Fetch the configured model once (needs internet), then work offline
jt-dictate --version
jt-dictate --engine     # Start the engine by hand (normally D-Bus activated)
jt-dictate --toggle     # = jane diktat toggle
jt-dictate --start      # = jane diktat start
jt-dictate --stop       # = jane diktat stop
```

### Hotkey Setup

Jane sets up the shortcut (`Super+D`, command `jane diktat toggle`). Without Jane, add a
custom shortcut in **Settings -> Keyboard -> Keyboard Shortcuts** with that command.

## With Jane

janeway-dictate is the speech recognition engine for Jane (`janeway-device`). Jane records
(`jane diktat toggle`, key, pill click) and sends the file to the engine:

- `io.janeway.Dictate1` on the session bus, path `/io/janeway/Dictate1`:
  `Transcribe(s path, s language) -> (s text, d duration_s)`; signals `ModelProgress(s, d)` and `Done(s id, s text)`.
  Only regular files up to 200 MB under `$XDG_DATA_HOME`, `$XDG_STATE_HOME`, `$XDG_CACHE_HOME` or `/tmp` are accepted. The text never reaches the log.
- The pill listens to `io.janeway.Device1.Dictation` (`Levels`, `State`, `Copied`) and `io.janeway.Dictate1.ModelProgress`; it records nothing itself.
- The old `de.jt.Dictate` name (`Toggle`/`Start`/`Stop`/`Status`) remains as an alias for one year.

## Customization

Open the preferences panel: **Right-click panel icon → Einstellungen → Alle Einstellungen...**

Or via terminal:
```bash
gnome-extensions prefs jt-dictate@jt.tools
```

### Appearance

| Option | Description |
|--------|-------------|
| **Pill width/height** | Size of the recording overlay (100-600 × 24-80 px) |
| **Border radius** | Corner rounding (0-40 px) |
| **Position** | Top/bottom, left/center/right |
| **Margin top** | Distance from screen edge (0-200 px) |
| **Margin horizontal** | Horizontal offset (0-200 px) |
| **Background color** | Pill background (with alpha) |
| **Border color** | Outline color (with alpha) |
| **Border width** | Outline thickness (0-5 px) |
| **Blur** | Backdrop blur intensity (0-40 px) |
| **Shadow intensity** | Drop shadow opacity (0-1) |
| **Recording color** | Icon color during recording |
| **Processing color** | Icon color during transcription |

### Visualization

| Option | Description |
|--------|-------------|
| **Type** | Bars, Waveform, Pulse, Circle, Equalizer |
| **Bar count** | Number of bars (3-20, for Bars/Equalizer) |
| **Gradient** | Color gradient left → right |
| **Color left/right** | Gradient start/end colors |

### Icon

| Option | Description |
|--------|-------------|
| **Icon** | Microphone, Record, Speaker, Music, Smiley, or custom |
| **Custom icon** | Load any SVG/PNG file |
| **Icon color** | Icon tint color |

### Themes

| Theme | Description |
|-------|-------------|
| **Jaynix** (default) | Blue to magenta to red gradient, tinted glass; **Jaynix Hell** for light mode |
| **Standard** | GNOME standard blue-to-red gradient |
| **Neon** | Bright green/pink on dark background |
| **Minimal** | Subtle white, no border/shadow |
| **Ocean** | Blue tones with cyan gradient |
| **Sunset** | Warm orange/yellow gradient |
| **System** | Follows GNOME dark/light mode |

### Export / Import

- **Settings export/import**: Save/load all settings as JSON
- **Theme export/import**: Share theme presets as JSON files

Custom themes are stored in `~/.config/jt-dictate/themes/`.

## Whisper Models

| Model | Size | Speed | Accuracy |
|-------|------|-------|----------|
| `tiny` | ~75 MB | Very fast | Good |
| `base` (default) | ~150 MB | Fast | Very good |
| `small` | ~500 MB | Medium | Excellent |
| `medium` | ~1.5 GB | Slow | Outstanding |
| `large-v3` | ~3 GB | Very slow on CPU | Best |
| `turbo` | ~1.6 GB | Medium (close to `large-v3` quality) | Excellent |

Pick one in the panel menu (Einstellungen → Whisper-Modell) or in `settings.json`. The model is
downloaded on first use; run `jt-dictate --download` beforehand (the installer offers it) so the
first dictation works instantly and offline. Models are cached by Hugging Face under
`~/.cache/huggingface/hub`.

## Advanced configuration

`~/.config/jt-dictate/settings.json` (the extension writes to the same file; unknown keys are kept).
The engine re-reads it before every recognition, no restart needed. Invalid values fall back to the
default and are logged.

| Key | Default | Meaning |
|-----|---------|---------|
| `model` | `"base"` | `tiny`, `base`, `small`, `medium`, `large-v3`, `turbo`, a local model directory or a Hugging Face repo `org/name` |
| `language` | `null` | `null`/`"auto"` detects the language, else a code such as `"de"`, `"en"` (faster and more accurate when you always speak one language) |
| `device` | `"cpu"` | `cpu`, `cuda` or `auto`. If the GPU libraries are missing the engine falls back to the CPU once and logs it |
| `compute_type` | `"int8"` | `int8`, `int8_float16`, `float16`, `float32`, ... (`float16` for GPUs) |
| `cpu_threads` | `0` | `0` = automatic |
| `beam_size` | `5` | 1 (fastest) to 10 |
| `vad_filter` | `true` | Skip silence before recognition |
| `sound_enabled`, `sound_*`, `notifications_enabled` | | Sounds and notifications (see the preferences panel) |

### Logs and diagnostics

- Log file: `~/.local/state/jt-dictate/engine.log` (rotating, never contains dictated text).
  `JT_DICTATE_DEBUG=1 jt-dictate --engine` logs more.
- Errors reach you in clear words (panel menu and a GNOME message, even with notifications off) and on
  D-Bus: the signal `Failed(code, message)` and the error name `io.janeway.Dictate1.Error.<code>`.
  Codes: `ModelUnavailable`, `InvalidModel`, `InvalidLanguage`, `OutOfMemory`, `DeviceUnavailable`,
  `AudioUnreadable`, `EngineBroken`, `InvalidPath`, `Failed`.
- Watch the bus: `busctl --user monitor io.janeway.Dictate1`.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Nothing happens on the key / icon click | `jt-dictate --check`; Jane must be installed (`jane diktat toggle` works in a terminal) |
| "Sprachmodell fehlt" | No internet on first use: run `jt-dictate --download` while online |
| "Zu wenig Speicher" | Choose a smaller model |
| "Grafikkarte lässt sich nicht nutzen" | Set `"device": "cpu"` or install the CUDA libraries |
| Text is not in the clipboard | Wayland needs `wl-clipboard`, X11 `xclip`; the extension itself sets the clipboard through GNOME Shell |
| No sounds | Install `paplay` (libpulse / pulseaudio-utils) or set `"sound_enabled": false` |
| Extension missing after install | Wayland: log out and in. Check with `gnome-extensions list` |

## Architecture

```
jt-dictate.py          # Headless engine (D-Bus service io.janeway.Dictate1, whisper)
dictate_path.py        # Path check for Transcribe (no D-Bus/whisper import)
dictate_config.py      # Settings validation and plain-language error mapping (no D-Bus/whisper import)
dbus/                  # D-Bus activation files (@BIN@ filled in by install.sh)
tests/                 # python3 -m unittest discover tests (test_engine needs python-gobject and python-dbus)
extension/
  extension.js              # GNOME Shell Extension (panel icon, pill overlay, visualizations)
  prefs.js                  # Preferences panel (Adw/GTK4)
  metadata.json             # Extension metadata (uuid, version, shell-version)
  stylesheet.css            # Panel icon styles
install.sh                  # Installation script (multi-distro: pacman, dnf, apt, zypper)
requirements.txt            # Python dependencies
```

The engine runs as a headless GLib MainLoop process, started by D-Bus activation. The GNOME Shell Extension only shows state received as D-Bus signals; `Transcribe` answers asynchronously from a worker thread.

Settings are stored in `~/.config/jt-dictate/settings.json`.

## License

Copyright (c) JT Tools. MIT License.
