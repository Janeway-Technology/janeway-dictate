import importlib.util
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)

try:
    spec = importlib.util.spec_from_file_location("jt_dictate", os.path.join(ROOT, "jt-dictate.py"))
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
except ImportError as e:  # dbus/gi fehlen (z. B. ohne System-Pakete)
    engine = None
    SKIP = str(e)


@unittest.skipIf(engine is None, "dbus/gi nicht verfuegbar")
class EngineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        engine.CONFIG_FILE = os.path.join(self.tmp.name, "settings.json")

    def write(self, data):
        with open(engine.CONFIG_FILE, "w") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def test_kaputte_datei_gibt_standard(self):
        self.write("{nicht json")
        self.assertEqual(engine.Settings().get("model"), "base")

    def test_kein_objekt_gibt_standard(self):
        self.write("[1, 2]")
        self.assertEqual(engine.Settings().get("model"), "base")

    def test_ungueltiger_wert_faellt_zurueck_gueltiger_bleibt(self):
        self.write({"model": "gibtsnicht", "language": "de", "device": "cuda"})
        s = engine.Settings()
        self.assertEqual(s.get("model"), "base")
        self.assertEqual(s.get("language"), "de")
        self.assertEqual(s.get("device"), "cuda")

    def test_entfernter_schluessel_wird_standard(self):
        self.write({"model": "small"})
        s = engine.Settings()
        self.assertEqual(s.get("model"), "small")
        self.write({})
        s.load()
        self.assertEqual(s.get("model"), "base")

    def _worker(self, transcribe):
        app = engine.JtDictate.__new__(engine.JtDictate)
        import threading
        app.is_loading_model = False
        app._transcribe_lock = threading.Lock()
        app.settings = engine.Settings()
        app._on_model_progress = lambda *a: None
        calls = []
        engine.GLib.idle_add = lambda fn, *a: calls.append((fn.__name__, a))
        app._new_transcriber_orig = app._new_transcriber

        def fresh(device=None):
            t = app._new_transcriber_orig(device)
            t.transcribe_file = lambda path, lang: transcribe(t)
            return t
        app._new_transcriber = fresh
        app.transcriber = fresh()
        app.transcribe_worker("/tmp/x.oga", "", None, None)
        return app, calls

    def test_erfolg(self):
        self.write({})
        _, calls = self._worker(lambda t: ("hallo", 1.0))
        self.assertEqual([c[0] for c in calls], ["_finish"])

    def test_gpu_fehler_weicht_auf_cpu_aus(self):
        self.write({"device": "cuda"})

        def run(t):
            if t.device != "cpu":
                raise RuntimeError("libcublas.so.12 not found")
            return ("ok", 1.0)
        app, calls = self._worker(run)
        self.assertEqual([c[0] for c in calls], ["_finish"])
        self.assertEqual(app.transcriber.device, "cpu")

    def test_fehler_wird_klassifiziert(self):
        self.write({})

        def run(t):
            raise OSError("Cannot find an appropriate cached snapshot")
        _, calls = self._worker(run)
        self.assertEqual(calls[0][0], "_fail")
        self.assertEqual(calls[0][1][1], "ModelUnavailable")


if __name__ == "__main__":
    unittest.main()
