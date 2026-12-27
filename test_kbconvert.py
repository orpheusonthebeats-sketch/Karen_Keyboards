#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for kbconvert.py   run:  python3 -m unittest -v test_kbconvert   (same folder)

km2 tests need the kms2km2 compiler (KMS2KM2=/path or ~/keymagic-3/target/release/kms2km2);
they are skipped when it is missing.
"""
import os
import tempfile
import unittest

import kbconvert as k

T = lambda layer, base: (layer, base)  # noqa

TRICKY = {
    (T("", "q"),): "က",
    (T("S", "q"),): "ခ၊",
    (T("", "1"),): "𑛚",                 # non-BMP (UTF-16 surrogate pair)
    (T("S", "1"),): 'a"b',               # quote in output
    (T("", "\\"),): "x\\y",              # backslash key and output
    (T("", "'"),): "'",                  # identity-looking rule on a symbol key
    (T("S", "'"),): '"quoted"',
    (T("", ";"),): "ၚ်",
    (T("G", "q"),): "သ္တ",
    (T("SG", "q"),): "ဥ",
    (T("", " "),): "\u200b",             # zero width space on space bar
    (T("", "a"), T("", "b")): "ၦ",       # key sequence
}


def make_layout():
    L = k.Layout()
    L.name, L.desc, L.stem = "Tricky Test", "Tricky Test layout", "tricky"
    for lhs, out in TRICKY.items():
        L.add(lhs, out)
    return L


def roundtrip(case, key, writer, ext, expect_skip=()):
    L = make_layout()
    data, skip, _notes = writer(L)
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "x" + ext)
        with open(path, "wb") as f:
            f.write(data)
        R, _ = k.load(path)
    exp = {a: b for a, b in L.rules.items()
           if a not in expect_skip and not (key in ("klc", "keylayout") and len(a) == 1 and k.is_default(a[0][0], a[0][1], b))}
    case.assertEqual(R.rules, exp)
    return R


class RoundTrip(unittest.TestCase):
    def test_kms(self):
        roundtrip(self, "kms", k.write_kms, ".kms")

    def test_mim(self):
        roundtrip(self, "mim", k.write_mim, ".mim", )

    def test_kmn_skips_sequences(self):
        roundtrip(self, "kmn", k.write_kmn, ".kmn", expect_skip=[(T("", "a"), T("", "b"))])

    def test_klc(self):
        # '"quoted"' is 8 UTF-16 units: over the 4-unit KLC ligature limit, so it must be skipped
        roundtrip(self, "klc", k.write_klc, ".klc", expect_skip=[(T("", "a"), T("", "b")), (T("S", "'"),)])

    def test_keylayout(self):
        roundtrip(self, "keylayout", k.write_keylayout, ".keylayout", expect_skip=[(T("", "a"), T("", "b"))])

    @unittest.skipUnless(k.find_kms2km2(), "kms2km2 compiler not found")
    def test_km2(self):
        roundtrip(self, "km2", lambda L: k.write_km2(L, interactive=False), ".km2")


class Chart(unittest.TestCase):
    def test_chart_is_valid_svg_with_labels(self):
        import xml.etree.ElementTree as ET
        data, skip, _ = k.write_chart(make_layout())
        root = ET.fromstring(data)
        texts = "".join(t.text or "" for t in root.iter("{http://www.w3.org/2000/svg}text"))
        for out in ("က", "ခ၊", "သ္တ", "ဥ"):
            self.assertIn(out, texts)
        self.assertEqual(sum(skip.values()), 1)       # the key sequence cannot be drawn

    def test_combining_mark_gets_dotted_circle(self):
        L = k.Layout()
        L.name = "m"
        L.add([T("", "q")], "\u102d")
        data, _, _ = k.write_chart(L)
        self.assertIn("\u25cc\u102d", data.decode("utf-8"))


class Parsers(unittest.TestCase):
    def write(self, name, text, enc="utf-8"):
        td = tempfile.mkdtemp()
        p = os.path.join(td, name)
        with open(p, "wb") as f:
            f.write(text.encode(enc))
        return p

    def rules(self, path):
        L, _ = k.load(path)
        return {k.fmt_lhs(a): b for a, b in L.rules.items()}, L

    def test_kmn(self):
        r, L = self.rules(self.write("a.kmn", "c comment\nstore(&NAME) 'N'\nbegin Unicode > use(main)\n"
                                              "group(main) using keys\n+ [K_Q] > U+1000\n+ [SHIFT K_Q] > U+1001 'x'\n"
                                              "+ [RALT K_A] > \"yz\"\n'k' + 'h' > U+1002\n+ [K_B] > use(other)\n+ [CTRL K_C] > U+1003\n"))
        self.assertEqual(r, {"q": "က", "Q": "ခx", "AltGr+a": "yz"})
        self.assertEqual(L.name, "N")
        self.assertEqual(sum(L.skips.values()), 3)

    def test_kms_complex_skipped_not_misread(self):
        r, L = self.rules(self.write("a.kms", '$k = "abc"\n$u = U1000 + U1001\n"q" => $u\n$k[*] => $u[$1]\n'
                                              '"e" + ANY => $1 + "x"\n<VK_CTRL & VK_KEY_Y> => "Y"\n<VK_SHIFT & VK_KEY_R> => "R!"\n'
                                              '"မ" => "m"\n'))
        self.assertEqual(r, {"q": "ကခ", "R": "R!"})
        self.assertEqual(sum(L.skips.values()), 4)

    def test_klc_ligature_and_dead_keys(self):
        text = ("KBD\tTST\t\"T\"\r\n\r\nSHIFTSTATE\r\n\r\n0\r\n1\r\n2\r\n6\r\n7\r\n\r\nLAYOUT\r\n\r\n"
                "10\tQ\t\t0\t1001\t1002\t-1\t%%\t-1\r\n1e\tA\t\t0\ta\tA\t-1\t00e1@\t-1\r\n56\tOEM_102\t\t0\t005c\t007c\t-1\t-1\t-1\r\n"
                "\r\nLIGATURE\r\n\r\nQ\t3\t1000\t103b\r\n\r\nENDKBD\r\n")
        r, L = self.rules(self.write("a.klc", text, "utf-16"))
        self.assertEqual(r, {"q": "ခ", "Q": "ဂ", "AltGr+q": "ကျ"})
        self.assertTrue(any("dead" in x for x in L.skips))

    def test_keylayout_inheritance_caps_command_deadkey(self):
        xml = '''<?xml version="1.0" encoding="UTF-8"?>
<keyboard group="126" id="-1" name="M" maxout="3"><layouts><layout first="0" last="0" modifiers="m" mapSet="s"/></layouts>
<modifierMap id="m" defaultIndex="0">
<keyMapSelect mapIndex="0"><modifier keys=""/></keyMapSelect><keyMapSelect mapIndex="1"><modifier keys="anyShift caps?"/></keyMapSelect>
<keyMapSelect mapIndex="2"><modifier keys="caps"/></keyMapSelect><keyMapSelect mapIndex="3"><modifier keys="command"/></keyMapSelect></modifierMap>
<keyMapSet id="s"><keyMap index="0"><key code="12" output="&#x1000;"/><key code="0" action="d"/><key code="51" output="&#x0008;"/></keyMap>
<keyMap index="1" baseMapSet="s" baseIndex="0"><key code="12" output="&#x1001;"/></keyMap>
<keyMap index="2"><key code="12" output="Z"/></keyMap><keyMap index="3"><key code="12" output="q"/></keyMap></keyMapSet>
<actions><action id="d"><when state="none" next="x"/></action></actions></keyboard>'''
        r, L = self.rules(self.write("a.keylayout", xml))
        self.assertEqual(r, {"q": "က", "Q": "ခ"})
        self.assertIn("dead key", L.skips)

    def test_mim_escapes(self):
        r, _ = self.rules(self.write("a.mim", r'(input-method t x)(map (trans ("\"" "a\"b") ("\\" "c\\d") ("G-q" "x") ("G-Q" "y") ("C-a" "z")))'))
        self.assertEqual(r, {'"': 'a"b', "\\": "c\\d", "AltGr+q": "x", "AltGr+Q": "y"})


class Robustness(unittest.TestCase):
    def test_damaged_km2(self):
        td = tempfile.mkdtemp()
        p = os.path.join(td, "x.km2")
        with open(p, "wb") as f:
            f.write(b"KMKL\x01\x05\x00\x00\x00\x00\x09\x00" + b"\x00" * 6)
        with self.assertRaises(ValueError):
            k.load(p)

    def test_not_km2(self):
        td = tempfile.mkdtemp()
        p = os.path.join(td, "x.km2")
        with open(p, "wb") as f:
            f.write(b"hello")
        with self.assertRaises(ValueError):
            k.load(p)

    def test_dll_message(self):
        td = tempfile.mkdtemp()
        p = os.path.join(td, "x.dll")
        with open(p, "wb") as f:
            f.write(b"MZ\x90\x00")
        with self.assertRaises(ValueError):
            k.load(p)

    def test_broken_xml(self):
        td = tempfile.mkdtemp()
        p = os.path.join(td, "x.keylayout")
        with open(p, "w") as f:
            f.write("<keyboard><oops></keyboard>")
        with self.assertRaises(ValueError):
            k.load(p)


if __name__ == "__main__":
    unittest.main()
