import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from dictate_config import DEFAULTS, check_model, classify_error, normalize  # noqa: E402


class NormalizeTest(unittest.TestCase):
    def test_defaults_sind_gueltig(self):
        out, warnings = normalize(dict(DEFAULTS))
        self.assertEqual(out, DEFAULTS)
        self.assertEqual(warnings, [])

    def test_unbekanntes_modell_faellt_zurueck(self):
        out, warnings = normalize({**DEFAULTS, "model": "riesig"})
        self.assertEqual(out["model"], "base")
        self.assertEqual(len(warnings), 1)

    def test_modell_ordner_und_repo(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(check_model(d), d)
        self.assertEqual(check_model("org/mein-modell"), "org/mein-modell")
        self.assertEqual(check_model("large-v3"), "large-v3")
        for bad in ("", None, 5, "a b", "../x"):
            self.assertIsNone(check_model(bad))

    def test_sprache(self):
        for raw, want in ((None, None), ("", None), ("auto", None), ("DE", "de"), ("yue", "yue")):
            out, _ = normalize({**DEFAULTS, "language": raw})
            self.assertEqual(out["language"], want, raw)
        out, warnings = normalize({**DEFAULTS, "language": "deutsch"})
        self.assertIsNone(out["language"])
        self.assertTrue(warnings)

    def test_profi_werte(self):
        out, warnings = normalize({**DEFAULTS, "device": "cuda", "compute_type": "float16",
                                   "beam_size": 1, "cpu_threads": 4, "vad_filter": False})
        self.assertEqual(warnings, [])
        self.assertEqual(out["device"], "cuda")
        self.assertFalse(out["vad_filter"])

    def test_ungueltige_profi_werte(self):
        raw = {**DEFAULTS, "device": "tpu", "compute_type": "x", "beam_size": 0,
               "cpu_threads": -1, "vad_filter": "ja"}
        out, warnings = normalize(raw)
        self.assertEqual(len(warnings), 5)
        for k in ("device", "compute_type", "beam_size", "cpu_threads", "vad_filter"):
            self.assertEqual(out[k], DEFAULTS[k])

    def test_bool_ist_keine_zahl(self):
        out, _ = normalize({**DEFAULTS, "beam_size": True})
        self.assertEqual(out["beam_size"], DEFAULTS["beam_size"])

    def test_fremde_schluessel_bleiben(self):
        out, _ = normalize({**DEFAULTS, "pill_width": 300})
        self.assertEqual(out["pill_width"], 300)


class ClassifyTest(unittest.TestCase):
    def code(self, exc, model="base"):
        return classify_error(exc, model)[0]

    def test_speicher(self):
        self.assertEqual(self.code(MemoryError()), "OutOfMemory")

    def test_gpu(self):
        self.assertEqual(self.code(RuntimeError("Library libcublas.so.12 is not found")),
                         "DeviceUnavailable")

    def test_modell_offline(self):
        self.assertEqual(self.code(OSError("An error happened while trying to locate the file "
                                           "on the Hub and we cannot find the requested files "
                                           "in the local cache. Cannot find an appropriate cached snapshot")),
                         "ModelUnavailable")
        self.assertEqual(self.code(ConnectionError("Network is unreachable")), "ModelUnavailable")

    def test_ursache_wird_gelesen(self):
        try:
            try:
                raise ConnectionError("name resolution failed")
            except ConnectionError as e:
                raise RuntimeError("boom") from e
        except RuntimeError as outer:
            self.assertEqual(self.code(outer), "ModelUnavailable")

    def test_modellname_und_sprache(self):
        self.assertEqual(self.code(ValueError("Invalid model size 'x'")), "InvalidModel")
        self.assertEqual(self.code(ValueError("'xx' is not a valid language code")), "InvalidLanguage")

    def test_fehlendes_modul(self):
        self.assertEqual(self.code(ModuleNotFoundError("faster_whisper")), "EngineBroken")

    def test_unbekannt_zeigt_auf_log_ohne_text(self):
        code, msg = classify_error(RuntimeError("geheimer Diktattext"))
        self.assertEqual(code, "Failed")
        self.assertNotIn("geheimer", msg)
        self.assertIn("engine.log", msg)

    def test_meldung_nennt_modell(self):
        self.assertIn("'small'", classify_error(OSError("cannot find an appropriate cached"), "small")[1])


if __name__ == "__main__":
    unittest.main()
