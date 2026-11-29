import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from dictate_path import InvalidPath, MAX_BYTES, check_audio_path  # noqa: E402


class PfadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(self.tmp.cleanup)
        self.datei = os.path.join(self.tmp.name, "a.oga")
        with open(self.datei, "wb") as f:
            f.write(b"x")

    def test_erlaubt(self):
        self.assertEqual(check_audio_path(self.datei), os.path.realpath(self.datei))

    def test_xdg_data_home(self):
        with tempfile.TemporaryDirectory(dir="/var/tmp") as d:
            p = os.path.join(d, "b.oga")
            open(p, "wb").close()
            with self.assertRaises(InvalidPath):
                check_audio_path(p, {})
            self.assertEqual(check_audio_path(p, {"XDG_DATA_HOME": d}), os.path.realpath(p))

    def test_relativ_und_leer(self):
        for p in ("a.oga", "", "/tmp/a\0b"):
            with self.assertRaises(InvalidPath):
                check_audio_path(p)

    def test_ausserhalb(self):
        with self.assertRaises(InvalidPath):
            check_audio_path("/etc/passwd")

    def test_traversal(self):
        with self.assertRaises(InvalidPath):
            check_audio_path("/tmp/../etc/passwd")

    def test_symlink_hinaus(self):
        link = os.path.join(self.tmp.name, "l.oga")
        os.symlink("/etc/passwd", link)
        with self.assertRaises(InvalidPath):
            check_audio_path(link)

    def test_verzeichnis_und_fehlend(self):
        for p in (self.tmp.name, os.path.join(self.tmp.name, "nein.oga")):
            with self.assertRaises(InvalidPath):
                check_audio_path(p)

    def test_zu_gross(self):
        with open(self.datei, "r+b") as f:
            f.truncate(MAX_BYTES + 1)
        with self.assertRaises(InvalidPath):
            check_audio_path(self.datei)


if __name__ == "__main__":
    unittest.main()
