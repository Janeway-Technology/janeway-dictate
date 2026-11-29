#!/usr/bin/env python3
"""
JT Dictate - Texterkennungs-Engine fuer Jane (GNOME/Linux)

Headless D-Bus-Dienst: io.janeway.Dictate1.Transcribe(pfad, sprache) erkennt eine
Audiodatei offline mit faster-whisper. Aufnahme, Pegel und Tastenkuerzel liegen bei
jane-dictation (`jane diktat toggle`); die GNOME-Pille zeigt dessen Zustand.
`de.jt.Dictate` bleibt als Alias fuer Toggle/Start/Stop/Status bestehen.

Copyright (c) JT Tools
"""

import sys
import os
import json
import argparse
import shutil

# D-Bus Mainloop MUSS vor allem anderen initialisiert werden
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
DBusGMainLoop(set_as_default=True)

import gi
gi.require_version('Notify', '0.7')

from gi.repository import GLib, Notify
import subprocess
import threading
import signal

from dictate_path import check_audio_path, InvalidPath

# Konstanten
APP_NAME = "JT Dictate"
APP_ID = "jt-dictate"
ENGINE_NAME = "io.janeway.Dictate1"
ENGINE_PATH = "/io/janeway/Dictate1"
ALIAS_NAME = "de.jt.Dictate"
ALIAS_PATH = "/de/jt/Dictate"
DICTATION_IFACE = "io.janeway.Device1.Dictation"
DICTATION_PATH = "/io/janeway/Device1/Dictation"
CONFIG_DIR = os.path.expanduser("~/.config/jt-dictate")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")

# Standard-Einstellungen
DEFAULT_SETTINGS = {
    "model": "base",
    "language": None,
    "sound_enabled": True,
    "sound_start_volume": 0.5,
    "sound_stop_volume": 0.5,
    "sound_finish_volume": 0.7,
    "sound_start": "click",
    "sound_stop": "click",
    "sound_finish": "gentle-ping",
    "notifications_enabled": False,
}

# Pfad zu den Built-in Sounds der Extension
SOUNDS_DIRS = [
    os.path.expanduser("~/.local/share/gnome-shell/extensions/jt-dictate@jt.tools/sounds"),
    "/usr/share/gnome-shell/extensions/jt-dictate@jt.tools/sounds",
]


def jane_command(*args):
    """`jane <args>` ohne Shell starten (D-Bus-Aktivierung hat nur einen kargen PATH)."""
    jane = shutil.which("jane") or "/usr/bin/jane"
    subprocess.Popen([jane, *args], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Settings:
    """Persistente Einstellungsverwaltung."""

    def __init__(self):
        self._settings = DEFAULT_SETTINGS.copy()
        self.load()

    def load(self):
        """Lädt Einstellungen aus Datei."""
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r') as f:
                    saved = json.load(f)
                    self._settings.update(saved)
        except Exception as e:
            print(f"Einstellungen laden fehlgeschlagen: {e}")

    def get(self, key):
        return self._settings.get(key, DEFAULT_SETTINGS.get(key))


class EngineDBus(dbus.service.Object):
    """io.janeway.Dictate1: die Engine fuer jane-dictation."""

    def __init__(self, app, bus):
        self.app = app
        dbus.service.Object.__init__(self, bus, ENGINE_PATH)

    @dbus.service.method(ENGINE_NAME, in_signature='ss', out_signature='sd',
                         async_callbacks=('_success', '_error'))
    def Transcribe(self, path, language, _success, _error):
        # Antwort kommt aus dem Thread; so bleibt die Hauptschleife frei und
        # ModelProgress fliesst waehrend das Modell laedt.
        try:
            real = check_audio_path(str(path))
        except InvalidPath as e:
            _error(dbus.exceptions.DBusException(
                str(e), name=ENGINE_NAME + ".Error.InvalidPath"))
            return
        threading.Thread(target=self.app.transcribe_worker,
                         args=(real, str(language), _success, _error),
                         daemon=True).start()

    @dbus.service.signal(ENGINE_NAME, signature='sd')
    def ModelProgress(self, message, progress):
        """Modell-Lade-Fortschritt (message, 0.0-1.0)."""
        pass

    @dbus.service.signal(ENGINE_NAME, signature='ss')
    def Done(self, id, text):
        """Fertig erkannt; id = Dateiname ohne Endung."""
        pass


class AliasDBus(dbus.service.Object):
    """de.jt.Dictate: bleibt als Alias, steuert jane-dictation."""

    def __init__(self, app, bus):
        self.app = app
        dbus.service.Object.__init__(self, bus, ALIAS_PATH)

    @dbus.service.method(ALIAS_NAME, in_signature='', out_signature='')
    def Toggle(self):
        jane_command("diktat", "toggle")

    @dbus.service.method(ALIAS_NAME, in_signature='', out_signature='')
    def Start(self):
        jane_command("diktat", "start")

    @dbus.service.method(ALIAS_NAME, in_signature='', out_signature='')
    def Stop(self):
        jane_command("diktat", "stop")

    @dbus.service.method(ALIAS_NAME, in_signature='', out_signature='s')
    def Status(self):
        if self.app.is_loading_model:
            return "loading"
        return {"recording": "recording", "transcribing": "processing"}.get(
            self.app.dictation_state, "idle")


class Transcriber:
    """Whisper-Transkription von Audiodateien."""

    def __init__(self, model_size="base", progress_callback=None):
        self.model_size = model_size
        self.model = None
        self._progress_callback = progress_callback

    def _report_progress(self, message, progress):
        if self._progress_callback:
            self._progress_callback(message, progress)

    def _is_model_cached(self):
        """Prüft ob das Modell bereits lokal vorhanden ist."""
        try:
            from huggingface_hub import try_to_load_from_cache
            repo_id = f"Systran/faster-whisper-{self.model_size}"
            return try_to_load_from_cache(repo_id, "model.bin") is not None
        except Exception:
            # besser einmal zu viel Progress zeigen
            return False

    def load_model(self):
        """Lädt das Whisper-Modell (faster-whisper erst hier importiert)."""
        if self.model is None:
            if not self._is_model_cached():
                self._report_progress(
                    f"Lade Modell '{self.model_size}' herunter...", 0.0)
            else:
                self._report_progress(
                    f"Lade Modell '{self.model_size}'...", 0.5)

            from faster_whisper import WhisperModel
            self.model = WhisperModel(
                self.model_size,
                device="cpu",
                compute_type="int8"
            )
            self._report_progress("Modell geladen", 1.0)
        return self.model

    def transcribe_file(self, path, language):
        """Liest die Datei selbst (PyAV) und gibt (text, dauer_s) zurueck."""
        model = self.load_model()
        segments, info = model.transcribe(
            path,
            language=language or None,
            beam_size=5,
            vad_filter=True,
            vad_parameters=dict(
                min_silence_duration_ms=500,
                speech_pad_ms=300
            )
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return text, float(info.duration)


class JtDictate:
    def __init__(self):
        self.is_loading_model = False
        self.dictation_state = "idle"
        self._transcribe_lock = threading.Lock()
        self._mainloop = None
        self.settings = Settings()
        self.transcriber = Transcriber(
            model_size=self.settings.get("model"),
            progress_callback=self._on_model_progress,
        )
        Notify.init(APP_ID)
        self.setup_dbus()

    def setup_dbus(self):
        """Besitzt io.janeway.Dictate1 und den Alias de.jt.Dictate."""
        self._bus = dbus.SessionBus()
        try:
            # BusName-Objekte muessen gehalten werden, sonst gibt der GC den Namen frei
            self._engine_name = dbus.service.BusName(
                ENGINE_NAME, self._bus, do_not_queue=True)
        except dbus.exceptions.NameExistsException:
            print(f"{APP_NAME} läuft bereits.")
            sys.exit(0)
        self.engine = EngineDBus(self, self._bus)
        try:
            self._alias_name = dbus.service.BusName(
                ALIAS_NAME, self._bus, do_not_queue=True)
            self.alias = AliasDBus(self, self._bus)
        except dbus.exceptions.NameExistsException:
            print("Alias de.jt.Dictate gehört einer alten Instanz; übersprungen.")
        self._bus.add_signal_receiver(
            self._on_dictation_state, signal_name='State',
            dbus_interface=DICTATION_IFACE, path=DICTATION_PATH)
        print(f"D-Bus Service gestartet: {ENGINE_NAME}")

    def _on_dictation_state(self, state):
        """Zustand von jane-dictation: Alias-Status und Toene."""
        state = str(state)
        previous, self.dictation_state = self.dictation_state, state
        self.settings.load()
        if state == "recording":
            self._play_sound("start")
        elif state == "transcribing":
            self._play_sound("stop")
        elif state == "idle" and previous == "transcribing":
            self._play_sound("finish")

    def _on_model_progress(self, message, progress):
        """Callback (aus dem Worker-Thread) fuer Modell-Lade-Fortschritt."""
        GLib.idle_add(self.engine.ModelProgress, message, float(progress))
        if progress >= 1.0:
            self.is_loading_model = False

    def transcribe_worker(self, path, language, success, error):
        """Laeuft im Thread; der Text geht nie in Log oder stdout."""
        try:
            with self._transcribe_lock:
                self.settings.load()
                model = self.settings.get("model")
                if model != self.transcriber.model_size:
                    self.transcriber = Transcriber(
                        model_size=model, progress_callback=self._on_model_progress)
                if self.transcriber.model is None:
                    self.is_loading_model = True
                lang = language or self.settings.get("language")
                try:
                    text, duration = self.transcriber.transcribe_file(path, lang)
                finally:
                    self.is_loading_model = False
        except Exception as e:
            print(f"Transkriptionsfehler: {type(e).__name__}")
            GLib.idle_add(error, dbus.exceptions.DBusException(
                "Texterkennung fehlgeschlagen", name=ENGINE_NAME + ".Error.Failed"))
            return
        GLib.idle_add(self._finish, success, path, text, duration)

    def _finish(self, success, path, text, duration):
        success(text, duration)
        self.engine.Done(os.path.splitext(os.path.basename(path))[0], text)
        preview = text[:80] + "..." if len(text) > 80 else text
        self.show_notification("Fertig!", preview or "Kein Text erkannt")

    def _find_sounds_dir(self):
        for d in SOUNDS_DIRS:
            if os.path.isdir(d):
                return d
        return None

    def _resolve_sound_path(self, sound_setting):
        """Löst eine Sound-Einstellung in einen Dateipfad auf."""
        if not sound_setting or sound_setting == "none":
            return None

        sounds_dir = self._find_sounds_dir()

        # builtin:xxx Format
        if sound_setting.startswith("builtin:"):
            sound_id = sound_setting.split(":", 1)[1]
            if sounds_dir:
                path = os.path.join(sounds_dir, f"{sound_id}.wav")
                if os.path.isfile(path):
                    return path
            return None

        # Direkter Dateipfad
        if os.path.isfile(sound_setting):
            return sound_setting

        # Legacy 'default' → gentle-ping; sonst bare name als Built-in Sound
        name = "gentle-ping" if sound_setting == "default" else sound_setting
        if sounds_dir:
            path = os.path.join(sounds_dir, f"{name}.wav")
            if os.path.isfile(path):
                return path
        return None

    def _play_sound(self, sound_type):
        """Spielt einen Start/Stop/Finish-Sound ab."""
        try:
            if not self.settings.get("sound_enabled"):
                return
            volume = self.settings.get(f"sound_{sound_type}_volume")
            if volume is None:
                volume = self.settings.get("sound_volume")
            if volume is None:
                volume = 0.5
            if volume <= 0:
                return

            sound_file = self._resolve_sound_path(self.settings.get(f"sound_{sound_type}"))
            if not sound_file:
                return

            subprocess.Popen(
                ["paplay", f"--volume={int(volume * 65536)}", sound_file],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except Exception:
            pass  # Sound ist nicht kritisch

    def show_notification(self, title, message):
        """Zeigt Notification (nur wenn in Settings aktiviert)."""
        try:
            if not self.settings.get("notifications_enabled"):
                return
            n = Notify.Notification.new(f"{APP_NAME}: {title}", message, "audio-input-microphone")
            n.show()
        except Exception:
            pass

    def quit(self):
        Notify.uninit()
        if self._mainloop:
            self._mainloop.quit()

    def run(self):
        """Startet die GLib Hauptschleife (headless, kein GTK)."""
        signal.signal(signal.SIGINT, lambda s, f: GLib.idle_add(self.quit))
        signal.signal(signal.SIGTERM, lambda s, f: GLib.idle_add(self.quit))
        print(f"{APP_NAME} Engine bereit ({ENGINE_NAME}).")
        self._mainloop = GLib.MainLoop()
        self._mainloop.run()


def main():
    parser = argparse.ArgumentParser(
        description=f"{APP_NAME} - Texterkennungs-Engine für Jane",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Beispiele:
  jt-dictate --engine     Startet die Engine (sonst per D-Bus-Aktivierung)
  jt-dictate --toggle     Entspricht: jane diktat toggle
  jt-dictate --start      Entspricht: jane diktat start
  jt-dictate --stop       Entspricht: jane diktat stop
"""
    )
    parser.add_argument('--engine', action='store_true',
                        help='Engine-Dienst starten (D-Bus-Aktivierung)')
    parser.add_argument('--toggle', action='store_true', help='jane diktat toggle')
    parser.add_argument('--start', action='store_true', help='jane diktat start')
    parser.add_argument('--stop', action='store_true', help='jane diktat stop')
    args = parser.parse_args()

    for name in ("toggle", "start", "stop"):
        if getattr(args, name):
            jane_command("diktat", name)
            return

    JtDictate().run()


if __name__ == "__main__":
    main()
