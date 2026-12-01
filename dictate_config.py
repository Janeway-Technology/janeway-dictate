"""Einstellungen pruefen und Fehler verstaendlich machen (ohne D-Bus/whisper importierbar)."""

import os
import re

# Name -> Hugging-Face-Repo (nur fuer die "ist es schon da?"-Pruefung;
# geladen wird von faster-whisper selbst).
MODEL_REPOS = {
    "tiny": "Systran/faster-whisper-tiny",
    "base": "Systran/faster-whisper-base",
    "small": "Systran/faster-whisper-small",
    "medium": "Systran/faster-whisper-medium",
    "large-v3": "Systran/faster-whisper-large-v3",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}
DEVICES = ("auto", "cpu", "cuda")
COMPUTE_TYPES = ("default", "int8", "int8_float16", "int8_float32", "float16", "float32")

DEFAULTS = {
    "model": "base",
    "language": None,
    "device": "cpu",
    "compute_type": "int8",
    "beam_size": 5,
    "vad_filter": True,
    "cpu_threads": 0,
}

_LANG_RE = re.compile(r"^[a-z]{2,3}$")


def check_model(value):
    """Bekannter Name, lokaler Ordner oder Repo-ID (`org/name`); sonst None."""
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if value in MODEL_REPOS or os.path.isdir(os.path.expanduser(value)):
        return value
    if re.fullmatch(r"\w[\w.-]*/\w[\w.-]*", value):
        return value
    return None


def normalize(raw):
    """Gibt (Einstellungen, Warnungen) zurueck; ungueltige Werte fallen auf den Standard."""
    out = dict(raw)
    warnings = []

    def fallback(key, why):
        warnings.append(f"{key}: {why}; verwende {DEFAULTS[key]!r}")
        out[key] = DEFAULTS[key]

    model = check_model(out.get("model", DEFAULTS["model"]))
    if model is None:
        fallback("model", f"unbekanntes Modell {out.get('model')!r}")
    else:
        out["model"] = model

    lang = out.get("language")
    if isinstance(lang, str):
        lang = lang.strip().lower()
    if lang in (None, "", "auto"):
        out["language"] = None
    elif isinstance(lang, str) and _LANG_RE.match(lang):
        out["language"] = lang
    else:
        fallback("language", f"ungueltiger Sprachcode {lang!r}")

    if out.get("device") not in DEVICES:
        fallback("device", f"erlaubt sind {', '.join(DEVICES)}")
    if out.get("compute_type") not in COMPUTE_TYPES:
        fallback("compute_type", f"erlaubt sind {', '.join(COMPUTE_TYPES)}")

    beam = out.get("beam_size")
    if isinstance(beam, bool) or not isinstance(beam, int) or not 1 <= beam <= 10:
        fallback("beam_size", "erlaubt sind 1 bis 10")
    threads = out.get("cpu_threads")
    if isinstance(threads, bool) or not isinstance(threads, int) or not 0 <= threads <= 256:
        fallback("cpu_threads", "erlaubt sind 0 (automatisch) bis 256")
    if not isinstance(out.get("vad_filter"), bool):
        fallback("vad_filter", "erlaubt sind true oder false")
    return out, warnings


def _chain(exc):
    """Die Ausnahme samt Ursachen."""
    seen = []
    while exc is not None and exc not in seen:
        seen.append(exc)
        exc = exc.__cause__ or exc.__context__
    return seen


def classify_error(exc, model="base"):
    """Gibt (Code, deutsche Meldung) zurueck. Der Text der Aufnahme kommt nie vor."""
    chain = _chain(exc)
    names = " ".join(type(e).__module__ + "." + type(e).__name__ for e in chain).lower()
    text = " ".join(str(e) for e in chain).lower()

    if any(isinstance(e, MemoryError) for e in chain) or "out of memory" in text:
        return ("OutOfMemory",
                f"Zu wenig Speicher für das Modell '{model}'. "
                "Wähle ein kleineres Modell (z. B. 'base' oder 'small').")
    if any(k in text for k in ("cuda", "cublas", "cudnn", "libcu")):
        return ("DeviceUnavailable",
                "Die Grafikkarte lässt sich nicht nutzen. "
                "Setze in ~/.config/jt-dictate/settings.json \"device\": \"cpu\".")
    if "not a valid language code" in text or ("language" in text and "is not supported" in text):
        return ("InvalidLanguage",
                "Die eingestellte Sprache wird nicht unterstützt. "
                "Setze \"language\" in ~/.config/jt-dictate/settings.json auf null (automatisch).")
    if "invalid model size" in text or "invalid model" in text:
        return ("InvalidModel",
                f"Unbekanntes Modell '{model}'. Erlaubt: {', '.join(MODEL_REPOS)}.")
    if any(k in names or k in text for k in (
            "localentrynotfound", "offlinemode", "connectionerror", "urlerror",
            "connecttimeout", "maxretryerror", "couldn't connect", "cannot find an appropriate cached",
            "name resolution", "network is unreachable", "hfhubhttperror", "repositorynotfound")):
        return ("ModelUnavailable",
                f"Das Sprachmodell '{model}' fehlt und konnte nicht heruntergeladen werden. "
                "Mit Internetverbindung einmalig laden: jt-dictate --download")
    if names.startswith("av.") or " av." in names or "invaliddata" in names:
        return ("AudioUnreadable",
                "Die Aufnahme ist leer oder beschädigt und konnte nicht gelesen werden.")
    if any(isinstance(e, ModuleNotFoundError) for e in chain):
        return ("EngineBroken",
                "faster-whisper fehlt in der Python-Umgebung. Bitte ./install.sh erneut ausführen.")
    return ("Failed", "Texterkennung fehlgeschlagen. Details: ~/.local/state/jt-dictate/engine.log")


def is_device_error(exc):
    return classify_error(exc)[0] == "DeviceUnavailable"
