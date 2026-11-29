"""Pfadpruefung fuer io.janeway.Dictate1.Transcribe (ohne D-Bus/whisper importierbar)."""

import os

MAX_BYTES = 200 * 1024 * 1024


class InvalidPath(ValueError):
    pass


def allowed_roots(environ=None):
    env = os.environ if environ is None else environ
    home = os.path.expanduser("~")

    def root(var, default):
        value = env.get(var, "")
        # XDG verlangt absolute Pfade, alles andere gilt als nicht gesetzt
        return value if os.path.isabs(value) else os.path.join(home, default)

    return [
        root("XDG_DATA_HOME", ".local/share"),
        root("XDG_STATE_HOME", ".local/state"),
        root("XDG_CACHE_HOME", ".cache"),
        "/tmp",
    ]


def check_audio_path(path, environ=None):
    """Gibt den aufgeloesten Pfad zurueck oder wirft InvalidPath.

    Aufgeloest wird zuerst (realpath), geprueft danach: ein Symlink aus dem
    erlaubten Bereich heraus zaehlt nicht.
    """
    if not isinstance(path, str) or not os.path.isabs(path) or "\0" in path:
        raise InvalidPath("Pfad muss absolut sein")
    real = os.path.realpath(path)
    for root in allowed_roots(environ):
        root = os.path.realpath(root)
        if real.startswith(root + os.sep):
            break
    else:
        raise InvalidPath("Pfad liegt ausserhalb der erlaubten Ordner")
    if not os.path.isfile(real):
        raise InvalidPath("Keine regulaere Datei")
    if os.path.getsize(real) > MAX_BYTES:
        raise InvalidPath("Datei groesser als 200 MB")
    return real
