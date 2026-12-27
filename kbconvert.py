#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kbconvert.py - keyboard layout converter (Arch Linux / any Linux, Python 3.8+, stdlib only)

INPUT  : .mim  .kms  .km2  .kmn  .klc  .keylayout/.layout (XML)   (.dll: not supported yet)
OUTPUT : .kms  .km2  .mim  .kmn  .klc  .keylayout (macOS)  + .svg (keyboard chart picture)

Usage:
    python3 kbconvert.py                       # fully interactive
    python3 kbconvert.py layout.mim            # asks the rest
    python3 kbconvert.py layout.mim --to kms,mim,kmn -o out/ -y   # no questions

How it works: every input is read into one neutral form (a list of
"key press(es) -> text" rules on a US-position keyboard, with the four layers
Base / Shift / AltGr / Shift+AltGr), then written out in the chosen formats.
Rules that depend on context (state, ANY, back-references, dead keys ...)
cannot be moved between formats safely; they are SKIPPED and reported.
"""
import argparse
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zlib
from collections import Counter

# ----------------------------------------------------------------------------
# US keyboard tables
# ----------------------------------------------------------------------------
_SHIFTED = "!@#$%^&*()_+{}|:\"<>?~"
_BASES = "1234567890-=[]\\;',./`"
SHIFT_TO_BASE = dict(zip(_SHIFTED, _BASES))
BASE_TO_SHIFT = {v: k for k, v in SHIFT_TO_BASE.items()}
KEY_ORDER = "`1234567890-=qwertyuiop[]\\asdfghjkl;'zxcvbnm,./ "
LAYERS = ("", "S", "G", "SG")          # base, shift, AltGr, Shift+AltGr


def char_to_key(ch):
    """typed character on a US keyboard -> (layer, base key) or None"""
    if len(ch) != 1 or ord(ch) > 126:
        return None
    if ch.isalpha():
        return ("S", ch.lower()) if ch.isupper() else ("", ch)
    if ch in SHIFT_TO_BASE:
        return ("S", SHIFT_TO_BASE[ch])
    if ch in KEY_ORDER:
        return ("", ch)
    return None


def key_to_char(layer, base):
    shifted = "S" in layer
    if not shifted:
        return base
    return base.upper() if base.isalpha() else BASE_TO_SHIFT.get(base, base)


# base key -> names in the various systems
_OEM = {";": "OEM_1", "=": "OEM_PLUS", ",": "OEM_COMMA", "-": "OEM_MINUS",
        ".": "OEM_PERIOD", "/": "OEM_2", "`": "OEM_3", "[": "OEM_4",
        "\\": "OEM_5", "]": "OEM_6", "'": "OEM_7"}
KMS_VK = {}      # base -> VK_xxx used by KeyMagic
KMS_VK_REV = {}  # name (without VK_) -> base
for _c in KEY_ORDER:
    if _c.isalnum():
        KMS_VK[_c] = "VK_KEY_" + _c.upper()
    elif _c == " ":
        KMS_VK[_c] = "VK_SPACE"
    else:
        KMS_VK[_c] = "VK_" + _OEM[_c]
for _b, _n in KMS_VK.items():
    KMS_VK_REV[_n[3:]] = _b
KMS_VK_REV.update({"COLON": ";", "SEMICOLON": ";", "CFLEX": None})

KLC_VK = {}      # MSKLC writes VK names without the "VK_" prefix: Q, 1, OEM_1, SPACE
for _c in KEY_ORDER:
    if _c.isalnum():
        KLC_VK[_c] = _c.upper()
    elif _c == " ":
        KLC_VK[_c] = "SPACE"
    else:
        KLC_VK[_c] = _OEM[_c]
KLC_SC = {}
for _i, _c in enumerate("1234567890-="):
    KLC_SC[_c] = 0x02 + _i
for _i, _c in enumerate("qwertyuiop[]"):
    KLC_SC[_c] = 0x10 + _i
for _i, _c in enumerate("asdfghjkl;'`"):
    KLC_SC[_c] = 0x1E + _i
KLC_SC["`"] = 0x29
KLC_SC["\\"] = 0x2B
for _i, _c in enumerate("zxcvbnm,./"):
    KLC_SC[_c] = 0x2C + _i
KLC_SC[" "] = 0x39
KLC_SC_REV = {v: k for k, v in KLC_SC.items()}

KMN_KEY = {}
for _c in KEY_ORDER:
    if _c.isalnum():
        KMN_KEY[_c] = "K_" + _c.upper()
KMN_KEY.update({";": "K_COLON", "=": "K_EQUAL", ",": "K_COMMA", "-": "K_HYPHEN",
                ".": "K_PERIOD", "/": "K_SLASH", "`": "K_BKQUOTE", "[": "K_LBRKT",
                "\\": "K_BKSLASH", "]": "K_RBRKT", "'": "K_QUOTE", " ": "K_SPACE"})
KMN_KEY_REV = {v: k for k, v in KMN_KEY.items()}

# macOS virtual key codes (.keylayout) -> US base key
MAC_KEYS = {0: "a", 1: "s", 2: "d", 3: "f", 4: "h", 5: "g", 6: "z", 7: "x", 8: "c",
            9: "v", 11: "b", 12: "q", 13: "w", 14: "e", 15: "r", 16: "y", 17: "t",
            18: "1", 19: "2", 20: "3", 21: "4", 22: "6", 23: "5", 24: "=", 25: "9",
            26: "7", 27: "-", 28: "8", 29: "0", 30: "]", 31: "o", 32: "u", 33: "[",
            34: "i", 35: "p", 37: "l", 38: "j", 39: "'", 40: "k", 41: ";", 42: "\\",
            43: ",", 44: "/", 45: "n", 46: "m", 47: ".", 49: " ", 50: "`"}

# KeyMagic internal "predefined" key numbers (keymagic-core virtual_keys.rs)
KM2_PRE = {}
for _i in range(10):
    KM2_PRE[16 + _i] = str(_i)
for _i in range(26):
    KM2_PRE[26 + _i] = chr(97 + _i)
KM2_PRE.update({12: " ", 86: ";", 87: "=", 88: ",", 89: "-", 90: ".", 91: "/",
                92: "`", 93: "[", 94: "\\", 95: "]", 96: "'"})
KM2_SHIFT = {5, 80, 81}
KM2_ALTGR = {85}


# ----------------------------------------------------------------------------
# neutral layout
# ----------------------------------------------------------------------------
class Layout:
    def __init__(self):
        self.name = ""
        self.desc = ""
        self.lang = None       # m17n language code
        self.mimname = None    # m17n name
        self.rules = {}        # tuple of (layer, base) tokens -> output text
        self.skips = Counter()  # reason -> count (input side)
        self.notes = []
        self.src = ""
        self.stem = "layout"

    def add(self, lhs, out):
        lhs = tuple(lhs)
        if not lhs or out == "":
            self.skips["empty rule"] += 1
            return
        if lhs in self.rules and self.rules[lhs] != out:
            self.notes.append("duplicate key %s: last one wins" % fmt_lhs(lhs))
        self.rules[lhs] = out

    def skip(self, reason):
        self.skips[reason] += 1

    def singles(self):
        return {k[0]: v for k, v in self.rules.items() if len(k) == 1}

    def sequences(self):
        return {k: v for k, v in self.rules.items() if len(k) > 1}


def fmt_lhs(lhs):
    parts = []
    for layer, base in lhs:
        s = key_to_char(layer, base)
        parts.append(("AltGr+" if "G" in layer else "") + s)
    return " ".join(parts)


def is_default(layer, base, out):
    """output equal to what the plain US key (or the space bar) already types"""
    return (layer in ("", "S") and out == key_to_char(layer, base)) or (base == " " and out == " ")


def read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    if b"\x00" in raw[:200]:
        return raw.decode("utf-16-le", "replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


class Unsup(Exception):
    pass


# ----------------------------------------------------------------------------
# PARSERS
# ----------------------------------------------------------------------------
# ---- m17n .mim --------------------------------------------------------------
def _sexp(text):
    i, n = 0, len(text)
    stack, cur = [], []
    esc = {"n": "\n", "t": "\t", "e": "\x1b", "r": "\r"}
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == ";":
            while i < n and text[i] != "\n":
                i += 1
        elif c == "(":
            stack.append(cur)
            cur = []
            i += 1
        elif c == ")":
            if stack:
                done = cur
                cur = stack.pop()
                cur.append(done)
            i += 1
        elif c == '"':
            j, buf = i + 1, []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    e = text[j + 1]
                    m = re.match(r"x([0-9A-Fa-f]{1,6});?|u([0-9A-Fa-f]{4})", text[j + 1:])
                    if m:
                        buf.append(chr(int(m.group(1) or m.group(2), 16)))
                        j += 1 + m.end()
                        continue
                    buf.append(esc.get(e, e))
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            cur.append(("str", "".join(buf)))
            i = j + 1
        elif c == "?":
            if i + 1 < n and text[i + 1] == "\\" and i + 2 < n:
                cur.append(("chr", esc.get(text[i + 2], text[i + 2])))
                i += 3
            elif i + 1 < n:
                cur.append(("chr", text[i + 1]))
                i += 2
            else:
                i += 1
        else:
            j, buf = i, []
            while j < n and text[j] not in " \t\r\n()\";":
                if text[j] == "\\" and j + 1 < n:   # escaped character inside a symbol
                    j += 1
                buf.append(text[j])
                j += 1
            atom = "".join(buf)
            if re.fullmatch(r"-?\d+", atom):
                cur.append(("int", int(atom)))
            elif re.fullmatch(r"0x[0-9A-Fa-f]+", atom):
                cur.append(("int", int(atom, 16)))
            else:
                cur.append(("sym", atom))
            i = j
    while stack:
        done = cur
        cur = stack.pop()
        cur.append(done)
    return cur


def _mim_out(x):
    if isinstance(x, tuple):
        if x[0] == "str":
            return x[1]
        if x[0] == "chr":
            return x[1]
        if x[0] == "int":
            return chr(x[1])
        return None
    if isinstance(x, list) and x and isinstance(x[0], tuple) and x[0][0] == "str":
        return x[0][1]          # candidate list: first candidate
    return None


def _mim_key(key):
    mods = []
    while len(key) > 2 and key[1] == "-" and key[0] in "SCAMGsH":
        mods.append(key[0])
        key = key[2:]
    if not mods:
        toks = []
        for ch in key:
            t = char_to_key(ch)
            if t is None:
                raise Unsup("key is not a US keyboard character")
            toks.append(t)
        return toks
    if set(mods) <= {"G", "S"} and "G" in mods and len(key) == 1:
        t = char_to_key(key)
        if t is None:
            raise Unsup("key is not a US keyboard character")
        shift = ("S" in t[0]) or ("S" in mods)
        return [("SG" if shift else "G", t[1])]
    raise Unsup("modifier keys other than AltGr")


def parse_mim(path):
    L = Layout()
    L.src = "mim"
    for node in _sexp(read_text(path)):
        if not (isinstance(node, list) and node and isinstance(node[0], tuple)):
            continue
        head = node[0][1]
        if head == "input-method" and len(node) >= 3:
            L.lang, L.mimname = node[1][1], node[2][1]
        elif head == "description" and len(node) > 1:
            L.desc = node[1][1]
        elif head == "title" and len(node) > 1:
            L.name = node[1][1]
        elif head == "map":
            for sub in node[1:]:
                if not (isinstance(sub, list) and sub and isinstance(sub[0], tuple)):
                    continue
                if sub[0][1] != "trans":
                    L.skip("extra map '%s' (m17n sub-map)" % sub[0][1])
                    continue
                for ent in sub[1:]:
                    if (isinstance(ent, list) and len(ent) == 2 and isinstance(ent[0], list)
                            and len(ent[0]) == 1 and ent[0][0][0] == "sym"):
                        ent = [("str", ent[0][0][1]), ent[1]]
                    if not (isinstance(ent, list) and len(ent) == 2 and ent[0][0] == "str"):
                        L.skip("m17n rule with an action/special form")
                        continue
                    out = _mim_out(ent[1])
                    if out is None:
                        L.skip("m17n rule with an action/special form")
                        continue
                    try:
                        L.add(_mim_key(ent[0][1]), out)
                    except Unsup as e:
                        L.skip(str(e))
        elif head == "state":
            def trivial(b):
                return all(isinstance(x, list) and len(x) == 1 and x[0] == ("sym", "trans") for x in b[1:])
            if not all(isinstance(b, list) and trivial(b) for b in node[1:]):
                L.skip("m17n (state ...) block with real content")
    return L


# ---- KeyMagic .kms ----------------------------------------------------------
def _strlit(s, i):
    q = s[i]
    j, buf = i + 1, []
    esc = {"n": "\n", "r": "\r", "t": "\t"}
    n = len(s)
    while j < n and s[j] != q:
        if s[j] == "\\" and j + 1 < n:
            m = re.match(r"[ux]([0-9A-Fa-f]{4})", s[j + 1:])
            if m:
                buf.append(chr(int(m.group(1), 16)))
                j += 1 + m.end()
                continue
            buf.append(esc.get(s[j + 1], s[j + 1]))
            j += 2
        else:
            buf.append(s[j])
            j += 1
    return "".join(buf), j + 1


def _kms_strip(text):
    out, meta = [], {}
    i, n = 0, len(text)

    def grab(chunk):
        for m in re.finditer(r'@(\w+)\s*=\s*"([^"]*)"', chunk):
            meta[m.group(1).upper()] = m.group(2)

    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                if text[j] == "\\":
                    j += 1
                j += 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            grab(text[i + 2:j])
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j
            grab(text[i + 2:j])
            i = j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out), meta


def _vk_token(names):
    names = [x.strip().upper().replace("VK_", "", 1) for x in names]
    shift = altgr = False
    key = None
    ctrl = "CTRL" in names or "CONTROL" in names
    alt = "ALT" in names or "MENU" in names
    for nm in names:
        if nm == "SHIFT":
            shift = True
        elif nm in ("ALT_GR", "RMENU"):
            altgr = True
        elif nm in ("CTRL", "CONTROL", "ALT", "MENU"):
            pass
        else:
            if nm not in KMS_VK_REV or KMS_VK_REV[nm] is None or key is not None:
                raise Unsup("special/unknown key <VK_%s>" % nm)
            key = KMS_VK_REV[nm]
    if key is None:
        raise Unsup("modifier-only key rule")
    if (ctrl or alt) and not (ctrl and alt):
        raise Unsup("Ctrl-only/Alt-only key rule")
    if ctrl and alt:
        altgr = True
    return (("S" if shift else "") + ("G" if altgr else ""), key)


def _kms_terms(s, variables):
    i, n, terms = 0, len(s), []
    while i < n:
        c = s[i]
        if c.isspace() or c == "+":
            i += 1
        elif c in "\"'":
            v, i = _strlit(s, i)
            terms.append(("s", v))
        elif c == "<":
            j = s.find(">", i)
            if j < 0:
                raise Unsup("bad <VK> syntax")
            terms.append(("vk", s[i + 1:j].split("&")))
            i = j + 1
        else:
            m = re.match(r"[Uu]([0-9A-Fa-f]{4,6})(?![0-9A-Za-z_])", s[i:])
            if m:
                terms.append(("s", chr(int(m.group(1), 16))))
                i += m.end()
                continue
            if c == "$":
                m = re.match(r"\$(\w+)(\s*\[)?", s[i:])
                if not m or m.group(2) or m.group(1).isdigit():
                    raise Unsup("variable pattern / back-reference")
                v = variables.get(m.group(1))
                if v is None:
                    raise Unsup("unknown variable")
                terms.append(("s", v))
                i += m.end()
                continue
            raise Unsup("pattern/state/keyword (ANY, NULL, state ...)")
    return terms


def parse_kms(path):
    L = Layout()
    L.src = "kms"
    text, meta = _kms_strip(read_text(path))
    L.name = meta.get("NAME", "")
    L.desc = meta.get("DESCRIPTION", "")
    text = re.sub(r"\\[ \t]*\r?\n", " ", text)
    variables = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "=>" in line:
            lhs_s, rhs_s = line.split("=>", 1)
            try:
                lt = _kms_terms(lhs_s, variables)
                rt = _kms_terms(rhs_s, variables)
                if any(t[0] == "vk" for t in rt):
                    raise Unsup("virtual key in output")
                toks = []
                for kind, v in lt:
                    if kind == "s":
                        for ch in v:
                            t = char_to_key(ch)
                            if t is None:
                                raise Unsup("input text is not US keyboard characters")
                            toks.append(t)
                    else:
                        toks.append(_vk_token(v))
                L.add(toks, "".join(v for _, v in rt))
            except Unsup as e:
                L.skip(str(e))
        elif line.startswith("$") and "=" in line:
            name, expr = line[1:].split("=", 1)
            try:
                variables[name.strip()] = "".join(v for k, v in _kms_terms(expr, variables) if k == "s")
            except Unsup:
                pass
    return L


# ---- KeyMagic .km2 (binary) -------------------------------------------------
def _parse_km2(path):
    L = Layout()
    L.src = "km2"
    with open(path, "rb") as f:
        b = f.read()
    if b[:4] != b"KMKL":
        raise ValueError("not a KM2 file (magic KMKL missing)")
    major, minor, sc, ic, rc = struct.unpack_from("<BBHHH", b, 4)
    if major != 1:
        raise ValueError("unsupported KM2 version %d.%d" % (major, minor))
    pos = 12 + (5 if minor >= 5 else 4) + 1   # +1 = C++ struct padding byte
    strings = []
    for _ in range(sc):
        (ln,) = struct.unpack_from("<H", b, pos)
        pos += 2
        strings.append(b[pos:pos + ln * 2].decode("utf-16-le", "replace"))
        pos += ln * 2
    if minor >= 4:
        for _ in range(ic):
            iid, ln = struct.unpack_from("<4sH", b, pos)
            pos += 6
            data = b[pos:pos + ln]
            pos += ln
            if iid == b"eman":
                L.name = data.decode("utf-16-le", "replace")
            elif iid == b"csed":
                L.desc = data.decode("utf-16-le", "replace")

    def ops(data):
        res, k = [], 0
        while k < len(data):
            op = data[k]
            k += 1
            if op == 0xF0:
                ln = data[k]
                k += 1
                res.append(("S", struct.pack("<%dH" % ln, *data[k:k + ln]).decode("utf-16-le", "replace")))
                k += ln
            elif op in (0xF1, 0xF2, 0xF3, 0xF4, 0xF9):
                res.append(({0xF1: "V", 0xF2: "R", 0xF3: "P", 0xF4: "M", 0xF9: "W"}[op], data[k]))
                k += 1
            elif op == 0xF6:
                res.append(("AND", None))
            elif op == 0xF8:
                res.append(("ANY", None))
            else:
                res.append(("?", op))
        return res

    def rd(count):
        nonlocal pos
        arr = []
        for _ in range(count):
            arr.append(struct.unpack_from("<H", b, pos)[0])
            pos += 2
        return arr

    for _ in range(rc):
        (ll,) = struct.unpack_from("<H", b, pos)
        pos += 2
        lhs = ops(rd(ll))
        (rl,) = struct.unpack_from("<H", b, pos)
        pos += 2
        rhs = ops(rd(rl))
        try:
            toks = []
            if lhs and lhs[0][0] == "AND":
                names = lhs[1:]
                if any(k != "P" for k, _ in names):
                    raise Unsup("complex key combination")
                shift = altgr = False
                key = None
                for _, v in names:
                    if v in KM2_SHIFT:
                        shift = True
                    elif v in KM2_ALTGR:
                        altgr = True
                    elif v in KM2_PRE and key is None:
                        key = KM2_PRE[v]
                    else:
                        raise Unsup("modifier/special key rule")
                if key is None:
                    raise Unsup("modifier-only key rule")
                toks.append((("S" if shift else "") + ("G" if altgr else ""), key))
            else:
                for k, v in lhs:
                    if k == "S":
                        s = v
                    elif k == "V" and 1 <= v <= len(strings):
                        s = strings[v - 1]
                    else:
                        raise Unsup("pattern/state/keyword (ANY, state ...)")
                    for ch in s:
                        t = char_to_key(ch)
                        if t is None:
                            raise Unsup("input text is not US keyboard characters")
                        toks.append(t)
            out = []
            for i, (k, v) in enumerate(rhs):
                if k == "S":
                    out.append(v)
                elif k == "V" and 1 <= v <= len(strings) and not (i + 1 < len(rhs) and rhs[i + 1][0] == "M"):
                    out.append(strings[v - 1])
                else:
                    if k == "M" and i > 0 and rhs[i - 1][0] == "V":
                        raise Unsup("indexed variable output")
                    raise Unsup("back-reference/state/NULL output")
            L.add(toks, "".join(out))
        except Unsup as e:
            L.skip(str(e))
    return L


def parse_km2(path):
    try:
        return _parse_km2(path)
    except (struct.error, IndexError, KeyError) as e:
        raise ValueError("km2 ဖိုင် ပျက်စီး/မပြည့်စုံပါဘူး (%s)" % e)


# ---- Keyman .kmn ------------------------------------------------------------
def _kmn_lines(text):
    text = re.sub(r"\\[ \t]*\r?\n", " ", text)
    lines = []
    for line in text.splitlines():
        out, i, n = [], 0, len(line)
        while i < n:
            c = line[i]
            if c in "\"'":
                j = line.find(c, i + 1)
                j = n - 1 if j < 0 else j
                out.append(line[i:j + 1])
                i = j + 1
            elif c == "c" and (i == 0 or line[i - 1].isspace()) and (i + 1 >= n or line[i + 1].isspace()):
                break
            else:
                out.append(c)
                i += 1
        line = "".join(out).strip()
        if line:
            lines.append(line)
    return lines


def _split_outside(s, ch):
    """first index of ch outside quotes/brackets, else -1"""
    q = None
    depth = 0
    for i, c in enumerate(s):
        if q:
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c in "[(":
            depth += 1
        elif c in "])":
            depth -= 1
        elif c == ch and depth == 0:
            return i
    return -1


def parse_kmn(path):
    L = Layout()
    L.src = "kmn"
    for line in _kmn_lines(read_text(path)):
        m = re.match(r"store\s*\(\s*&(\w+)\s*\)\s*(['\"])(.*?)\2", line, re.I)
        if m:
            if m.group(1).upper() == "NAME":
                L.name = m.group(3)
            continue
        if re.match(r"(store|begin|group|match|nomatch|c)\b", line, re.I):
            continue
        g = _split_outside(line, ">")
        if g < 0:
            continue
        lhs, rhs = line[:g].strip(), line[g + 1:].strip()
        p = _split_outside(lhs, "+")
        if p < 0:
            L.skip("rule without '+' (context/matching rule)")
            continue
        if lhs[:p].strip():
            L.skip("context-dependent rule (text before '+')")
            continue
        spec = lhs[p + 1:].strip()
        try:
            m = re.fullmatch(r"\[([^\]]*)\]", spec)
            if m:
                layer_s = layer_g = False
                key = None
                for w in m.group(1).split():
                    w = w.upper()
                    if w == "SHIFT":
                        layer_s = True
                    elif w == "RALT":
                        layer_g = True
                    elif w in ("CAPS", "NCAPS"):
                        pass
                    elif w in KMN_KEY_REV:
                        key = KMN_KEY_REV[w]
                    else:
                        raise Unsup("Ctrl/Alt/special key rule")
                if key is None:
                    raise Unsup("rule without a key")
                toks = [(("S" if layer_s else "") + ("G" if layer_g else ""), key)]
            elif spec[:1] in "\"'" and len(spec) >= 3:
                toks = []
                for ch in spec[1:-1]:
                    t = char_to_key(ch)
                    if t is None:
                        raise Unsup("input text is not US keyboard characters")
                    toks.append(t)
            else:
                raise Unsup("any()/U+ key pattern")
            out, i, n = [], 0, len(rhs)
            while i < n:
                c = rhs[i]
                if c.isspace():
                    i += 1
                elif c in "\"'":
                    j = rhs.find(c, i + 1)
                    if j < 0:
                        raise Unsup("bad string")
                    out.append(rhs[i + 1:j])
                    i = j + 1
                else:
                    mm = re.match(r"[Uu]\+([0-9A-Fa-f]{4,6})|[xX]([0-9A-Fa-f]{2,6})(?![0-9A-Za-z_(])|d(\d+)(?![0-9A-Za-z_(])", rhs[i:])
                    if not mm:
                        raise Unsup("output uses use()/index()/context/deadkey/...")
                    if mm.group(1):
                        out.append(chr(int(mm.group(1), 16)))
                    elif mm.group(2):
                        out.append(chr(int(mm.group(2), 16)))
                    else:
                        out.append(chr(int(mm.group(3))))
                    i += mm.end()
            L.add(toks, "".join(out))
        except Unsup as e:
            L.skip(str(e))
    return L


# ---- MS Keyboard Layout Creator .klc ---------------------------------------
def parse_klc(path):
    L = Layout()
    L.src = "klc"
    section = ""
    states = []
    lig = {}
    rows = []
    for raw in read_text(path).splitlines():
        line = raw.split("//")[0].rstrip()
        if not line.strip() or line.lstrip().startswith(";"):
            continue
        w = line.split()
        head = w[0].upper()
        if head == "KBD":
            m = re.match(r'KBD\s+\S+\s+"(.*)"', line)
            L.name = m.group(1) if m else ""
            continue
        if head in ("SHIFTSTATE", "LAYOUT", "LIGATURE", "DEADKEY", "KEYNAME", "KEYNAME_EXT",
                    "KEYNAME_DEAD", "DESCRIPTIONS", "LANGUAGENAMES", "ENDKBD", "ATTRIBUTES"):
            section = head
            if head == "DEADKEY":
                L.skip("dead key table (DEADKEY)")
            continue
        if head in ("COPYRIGHT", "COMPANY", "LOCALENAME", "LOCALEID", "VERSION"):
            continue
        if section == "SHIFTSTATE" and re.fullmatch(r"\d+", w[0]):
            states.append(int(w[0]))
        elif section == "LAYOUT":
            rows.append(w)
        elif section == "LIGATURE" and len(w) >= 3 and re.fullmatch(r"\d+", w[1]):
            vkname = re.sub(r"^VK_", "", w[0].upper())
            units = [int(x, 16) for x in w[2:]]
            lig[(vkname, int(w[1]))] = struct.pack("<%dH" % len(units), *units).decode("utf-16-le", "replace")

    layer_of = {0: "", 1: "S", 6: "G", 7: "SG"}
    for w in rows:
        if len(w) < 4:
            continue
        try:
            sc = int(w[0], 16)
        except ValueError:
            continue
        base = KLC_SC_REV.get(sc)
        if base is None:
            L.skip("key outside the main US key block")
            continue
        vk = re.sub(r"^VK_", "", w[1].upper())
        cols = w[3:]
        for idx, st in enumerate(states):
            if idx >= len(cols) or st not in layer_of:
                continue
            tok = cols[idx]
            if tok == "-1":
                continue
            if tok == "%%":
                out = lig.get((vk, idx))
                if out is None:
                    L.skip("ligature entry missing")
                    continue
            else:
                if tok.endswith("@"):
                    L.skip("dead key")
                    continue
                if len(tok) == 1:
                    out = tok
                else:
                    try:
                        out = chr(int(tok, 16))
                    except ValueError:
                        L.skip("unreadable column value")
                        continue
            if ord(out[0]) < 32 or ord(out[0]) == 127:
                continue
            layer = layer_of[st]
            # skip entries equal to the plain US character (not a real mapping)
            if is_default(layer, base, out):
                continue
            L.add([(layer, base)], out)
    return L


# ---- macOS / Ukelele .keylayout (XML) ---------------------------------------
_CTRL_REF = re.compile(r"&#x0*(?:[0-8bcefBCEF]|1[0-9a-fA-F]|7[fF]);|&#(?:[0-8]|1[12]|1[4-9]|2[0-9]|3[01]|127);")
_CTRL_MARK = "\U0010fffe"


def parse_keylayout(path):
    L = Layout()
    L.src = "keylayout"
    # Apple files contain control-code references (&#x0008; ...) that XML 1.0 parsers reject
    root = ET.fromstring(_CTRL_REF.sub(_CTRL_MARK, read_text(path)).encode("utf-8"))
    if root.tag != "keyboard":
        raise ValueError("XML file is not a macOS .keylayout (<keyboard> root not found)")
    L.name = root.get("name", "")
    # actions (output through <action>)
    actions = {}
    for a in root.iter("action"):
        for w in a.findall("when"):
            if w.get("state") == "none":
                actions[a.get("id")] = (w.get("output"), w.get("next"))
    mapsets = {}
    for ms in root.iter("keyMapSet"):
        maps = {}
        for km in ms.findall("keyMap"):
            maps[km.get("index")] = km
        mapsets[ms.get("id")] = maps

    def resolve(msid, idx, depth=0):
        km = mapsets.get(msid, {}).get(idx)
        if km is None or depth > 8:
            return {}
        d = {}
        if km.get("baseMapSet") is not None:
            d.update(resolve(km.get("baseMapSet"), km.get("baseIndex"), depth + 1))
        for k in km.findall("key"):
            d[int(k.get("code"))] = (k.get("output"), k.get("action"))
        return d

    layout = root.find("layouts/layout")
    msid = layout.get("mapSet") if layout is not None else None
    modid = layout.get("modifiers") if layout is not None else None
    modmap = None
    for mm in root.iter("modifierMap"):
        if modid is None or mm.get("id") == modid:
            modmap = mm
            break
    if modmap is None or msid is None:
        raise ValueError("keylayout: modifierMap/keyMapSet not found")

    chosen = {}
    for sel in modmap.findall("keyMapSelect"):
        idx = sel.get("mapIndex")
        for mod in sel.findall("modifier"):
            req = [t for t in mod.get("keys", "").split() if not t.endswith("?")]
            if any(t == "caps" for t in req):
                continue
            if any(t.lower().startswith(("command", "control", "anycontrol", "leftcontrol", "rightcontrol", "anycommand")) for t in req):
                continue
            shift = any(t.lower().endswith("shift") or "shift" in t.lower() for t in req)
            opt = any("option" in t.lower() for t in req)
            layer = ("S" if shift else "") + ("G" if opt else "")
            chosen.setdefault(layer, idx)
    for layer, idx in chosen.items():
        for code, (out, act) in resolve(msid, idx).items():
            base = MAC_KEYS.get(code)
            if base is None:
                continue
            nxt = None
            if out is None and act is not None:
                out, nxt = actions.get(act, (None, None))
            if nxt:
                L.skip("dead key")
                continue
            if not out or _CTRL_MARK in out or ord(out[0]) < 32 or ord(out[0]) == 127:
                continue
            if is_default(layer, base, out):
                continue
            L.add([(layer, base)], out)
    if root.find(".//terminators") is not None:
        L.notes.append("dead-key (terminators) table ignored")
    return L


def detect_format(path):
    ext = os.path.splitext(path)[1].lower()
    byext = {".mim": "mim", ".kms": "kms", ".km2": "km2", ".kmn": "kmn", ".klc": "klc",
             ".keylayout": "keylayout", ".layout": "keylayout", ".xml": "keylayout", ".dll": "dll"}
    if ext in byext:
        return byext[ext]
    with open(path, "rb") as f:
        head = f.read(4096)
    if head[:4] == b"KMKL":
        return "km2"
    if head[:2] == b"MZ":
        return "dll"
    t = head.decode("utf-8", "ignore") if head[:2] not in (b"\xff\xfe", b"\xfe\xff") else head.decode("utf-16", "ignore")
    if "<keyboard" in t:
        return "keylayout"
    if "(input-method" in t:
        return "mim"
    if re.search(r"^\s*KBD\s", t, re.M):
        return "klc"
    if "store(&" in t or "begin Unicode" in t:
        return "kmn"
    return "kms"


def load(path):
    fmt = detect_format(path)
    if fmt == "dll":
        raise ValueError(
            "DLL (compile လုပ်ပြီးသား Windows layout) ကို မထောက်ပံ့သေးပါ။\n"
            "  စမ်းသပ်ဖို့ နမူနာ .dll မရှိသေးလို့ မရေးရသေးတာပါ။ Windows မှာ MSKLC နဲ့ .klc ထုတ်ပြီး ဒီမှာသုံးပါ၊\n"
            "  (သို့) နမူနာ .dll တစ်ဖိုင် ပေးရင် ထည့်ရေးပေးပါမယ်။")
    try:
        L = {"mim": parse_mim, "kms": parse_kms, "km2": parse_km2, "kmn": parse_kmn,
             "klc": parse_klc, "keylayout": parse_keylayout}[fmt](path)
    except ET.ParseError as e:
        raise ValueError("XML ဖတ်မရပါ: %s" % e)
    L.stem = re.sub(r"[^\w.-]+", "_", os.path.splitext(os.path.basename(path))[0]) or "layout"
    if not L.name:
        L.name = L.stem
    if not L.desc:
        L.desc = L.name
    return L, fmt


# ----------------------------------------------------------------------------
# WRITERS   each returns (bytes, Counter(reason -> skipped count))
# ----------------------------------------------------------------------------
def _q(s):
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ord(ch) < 32:
            out.append("\\u%04x" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def _clean(s):
    return s.replace('"', "'").replace("*/", "* /").replace("\n", " ")


def prefix_conflicts(L):
    singles = L.singles()
    n = 0
    for lhs in L.sequences():
        for t in lhs[:-1]:
            if t in singles and singles[t] != key_to_char(*t):
                n += 1
                break
    return n


def write_kms(L):
    skip = Counter()
    notes = []
    lines = ["/*", '@NAME = "%s"' % _clean(L.name), '@DESCRIPTION = "%s"' % _clean(L.desc),
             '@US_LAYOUT_BASED = "TRUE"', '@TRACK_CAPSLOCK = "FALSE"', "*/", ""]
    for lhs, out in L.rules.items():
        if len(lhs) == 1:
            layer, base = lhs[0]
            if layer in ("", "S"):
                left = '"%s"' % _q(key_to_char(layer, base))
            elif layer == "G":
                left = "<VK_ALT_GR & %s>" % KMS_VK[base]
            else:
                left = "<VK_SHIFT & VK_ALT_GR & %s>" % KMS_VK[base]
        else:
            if any("G" in t[0] for t in lhs):
                skip["key sequence containing AltGr"] += 1
                continue
            left = '"%s"' % _q("".join(key_to_char(*t) for t in lhs))
        lines.append('%s => "%s"' % (left, _q(out)))
    pc = prefix_conflicts(L)
    if pc:
        notes.append("key အတွဲ rule %d ခုရဲ့ ပထမ key မှာ ကိုယ်ပိုင် rule ရှိနေလို့ KeyMagic မှာ မကိုက်နိုင်ပါ" % pc)
    return ("\n".join(lines) + "\n").encode("utf-8"), skip, notes


def find_kms2km2():
    cands = [os.environ.get("KMS2KM2", ""), shutil.which("kms2km2") or ""]
    for root in (os.getcwd(), os.path.expanduser("~/keymagic-3"), os.path.dirname(os.path.abspath(__file__)),
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), "keymagic-3")):
        cands.append(os.path.join(root, "target/release/kms2km2"))
        cands += glob.glob(os.path.join(root, "*/target/release/kms2km2"))
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def offer_build_compiler(ask=True):
    repo = os.path.expanduser("~/keymagic-3")
    if not (os.path.isdir(repo) and shutil.which("cargo")):
        return None
    if ask:
        a = input("kms2km2 compiler မတွေ့ပါ။ %s ထဲမှာ build လုပ်မလား? [y/N] " % repo).strip().lower()
        if a != "y":
            return None
    r = subprocess.run(["cargo", "build", "--release", "-p", "kms2km2", "--bin", "kms2km2"], cwd=repo)
    p = os.path.join(repo, "target/release/kms2km2")
    return p if r.returncode == 0 and os.path.isfile(p) else None


def write_km2(L, interactive=True):
    data, skip, notes = write_kms(L)
    tool = find_kms2km2()
    if not tool and interactive:
        tool = offer_build_compiler()
    if not tool:
        raise RuntimeError(
            "kms2km2 compiler မတွေ့ပါ။ KeyMagic source ကနေ build လုပ်ပါ -\n"
            "    cd ~/keymagic-3 && cargo build --release -p kms2km2 --bin kms2km2\n"
            "  (သို့) KMS2KM2=/path/to/kms2km2 ထည့်ပြီး run ပါ။ .kms ကိုတော့ ထုတ်ပေးပါမယ်။")
    with tempfile.TemporaryDirectory() as td:
        src, dst = os.path.join(td, "in.kms"), os.path.join(td, "out.km2")
        with open(src, "wb") as f:
            f.write(data)
        r = subprocess.run([tool, src, dst], capture_output=True, text=True)
        if r.returncode != 0 or not os.path.isfile(dst):
            raise RuntimeError("kms2km2 error: " + (r.stderr or r.stdout).strip()[:500])
        with open(dst, "rb") as f:
            return f.read(), skip, notes


def mim_names(L):
    lang = L.lang or "t"
    name = L.mimname or re.sub(r"[^A-Za-z0-9_]+", "-", L.stem).strip("-").lower() or "layout"
    return lang, name


def write_mim(L):
    skip = Counter()
    notes = []
    lang, name = mim_names(L)
    title = L.name if len(L.name) <= 24 else L.name[:24]
    lines = [";; %s-%s.mim - converted by kbconvert.py" % (lang, name),
             ";; License: set before distributing (m17n-db uses LGPL-2.1+)", "",
             "(input-method %s %s)" % (lang, name),
             '(description "%s")' % _q(L.desc), '(title "%s")' % _q(title), "", "(map", " (trans"]
    for lhs, out in L.rules.items():
        if len(lhs) == 1 and lhs[0][0] in ("G", "SG"):
            layer, base = lhs[0]
            key = "G-" + key_to_char("S" if layer == "SG" else "", base)
        elif any("G" in t[0] for t in lhs):
            skip["key sequence containing AltGr"] += 1
            continue
        else:
            key = "".join(key_to_char(*t) for t in lhs)
        if key.startswith("G-") and len(key) > 2:
            # m17n reads "G-a" as three typed characters; AltGr must be a key symbol
            sym = re.sub(r'([()"; \\\t])', r'\\\1', key)
            lines.append('  ((%s) "%s")' % (sym, _q(out)))
        else:
            lines.append('  ("%s" "%s")' % (_q(key), _q(out)))
    lines.append(" ))")
    lines += ["", "(state", " (init", "  (trans)))"]   # m17n needs a state to load
    if any(len(k) == 1 and k[0][0] == "SG" for k in L.rules):
        notes.append('Shift+AltGr ကို "G-Q" ပုံစံနဲ့ ရေးထားတယ် - m17n မှာ စမ်းစစ်ပါ')
    return ("\n".join(lines) + "\n").encode("utf-8"), skip, notes


def write_kmn(L):
    skip = Counter()
    name = re.sub(r"[\r\n\\'\"]", "", L.name)
    lines = ["c Keyman keyboard source - converted by kbconvert.py", "",
             "store(&VERSION) '10.0'", "store(&NAME) '%s'" % name,
             "store(&KEYBOARDVERSION) '1.0'", "store(&TARGETS) 'any'", "",
             "begin Unicode > use(main)", "", "group(main) using keys", ""]
    for lhs, out in L.rules.items():
        if len(lhs) != 1:
            skip["multi-key sequence (context semantics differ in Keyman)"] += 1
            continue
        layer, base = lhs[0]
        mods = ("SHIFT " if "S" in layer else "") + ("RALT " if "G" in layer else "")
        lines.append("+ [%s%s] > %s" % (mods, KMN_KEY[base], " ".join("U+%04X" % ord(c) for c in out)))
    return ("\n".join(lines) + "\n").encode("utf-8"), skip, []


def _klc_cell(ch):
    return ch if ch.isascii() and ch.isalnum() else "%04x" % ord(ch)


def _units(s):
    b = s.encode("utf-16-le")
    return list(struct.unpack("<%dH" % (len(b) // 2), b))


def write_klc(L):
    skip = Counter()
    notes = []
    states = (0, 1, 2, 6, 7)
    layer_for = {0: "", 1: "S", 6: "G", 7: "SG"}
    name = L.name.replace('"', "'")
    ident = re.sub(r"[^A-Za-z0-9]", "", L.stem).upper()[:6] or "KBD"
    out = ["KBD\t%s\t\"%s\"" % (ident, name), "", 'COPYRIGHT\t"(c) converted by kbconvert.py"', "",
           'COMPANY\t"Unknown"', "", 'LOCALENAME\t"en-US"', "", 'LOCALEID\t"00000409"', "",
           "VERSION\t1.0", "", "SHIFTSTATE", ""]
    out += ["0\t//Column 4", "1\t//Column 5 : Shft", "2\t//Column 6 :       Ctrl",
            "6\t//Column 7 :       Ctrl Alt", "7\t//Column 8 : Shft  Ctrl Alt", "",
            "LAYOUT\t\t;an extra '@' at the end is a dead key", "",
            "//SC\tVK_\t\tCap\t0\t1\t2\t6\t7", "//--\t----\t\t----\t----\t----\t----\t----\t----", ""]
    ligs = []
    singles = L.singles()
    for base in KEY_ORDER:
        cells = []
        for idx, st in enumerate(states):
            if st == 2:
                cells.append("-1")
                continue
            layer = layer_for[st]
            tok = (layer, base)
            txt = singles.get(tok)
            if txt is None:
                cells.append(_klc_cell(key_to_char(layer, base)) if layer in ("", "S") else "-1")
            elif len(_units(txt)) == 1:
                cells.append(_klc_cell(txt))
            elif len(_units(txt)) <= 4:
                cells.append("%%")
                ligs.append((KLC_VK[base], idx, _units(txt)))
            else:
                cells.append("-1")
                skip["output longer than 4 UTF-16 units (KLC limit)"] += 1
        out.append("%02x\t%s\t\t0\t%s" % (KLC_SC[base], KLC_VK[base], "\t".join(cells)))
    if len(L.sequences()):
        skip["multi-key sequence (KLC has no such rules)"] += len(L.sequences())
    out += ["", "LIGATURE", "", "//VK_\tMod#\tChar0\tChar1\tChar2\tChar3", "//----\t----\t-----\t-----\t-----\t-----"]
    for vk, idx, units in ligs:
        out.append("%s\t%d\t%s" % (vk, idx, "\t".join("%04x" % u for u in units)))
    if ligs:
        notes.append("ligature (Mod#) ပုံစံကို MSKLC မှာ ဖွင့်ပြီး စစ်ပါ - ကျွန်တော် မစမ်းရသေးပါ")
    out += ["", "KEYNAME", "", "01\tEsc", "0e\tBackspace", "0f\tTab", "1c\tEnter", "1d\tCtrl", "2a\tShift",
            "36\t\"Right Shift\"", "37\t\"Num *\"", "38\tAlt", "39\tSpace", "3a\t\"Caps Lock\"", "", "DESCRIPTIONS", "",
            "0409\t%s" % name, "", "LANGUAGENAMES", "", "0409\tEnglish (United States)", "", "ENDKBD", ""]
    return ("\ufeff" + "\r\n".join(out)).encode("utf-16-le"), skip, notes


def _font_for(t):
    if any(0x1000 <= ord(c) <= 0x109F or 0xA9E0 <= ord(c) <= 0xAA7F for c in t):
        return "Noto Sans Myanmar, Padauk, Myanmar Text, sans-serif"
    return ("Noto Sans Symbols, Noto Sans Symbols 2, DejaVu Sans, sans-serif" if any(ord(c) > 0x2000 for c in t)
            else "Noto Sans, DejaVu Sans, Arial, sans-serif")


def write_chart(L):
    """SVG picture of a US keyboard showing what every key types on 4 layers"""
    from xml.sax.saxutils import escape
    skip = Counter()
    U, GAP, TOP, LEFT = 64, 4, 56, 16
    singles = L.singles()
    n_seq = len(L.sequences())
    if n_seq:
        skip["multi-key sequence (cannot be drawn on a key)"] += n_seq
    rows = [
        [("key", c, 1.0) for c in "`1234567890-="] + [("mod", "Backspace", 2.0)],
        [("mod", "Tab", 1.5)] + [("key", c, 1.0) for c in "qwertyuiop[]"] + [("key", "\\", 1.5)],
        [("mod", "Caps", 1.75)] + [("key", c, 1.0) for c in "asdfghjkl;'"] + [("mod", "Enter", 2.25)],
        [("mod", "Shift", 2.25)] + [("key", c, 1.0) for c in "zxcvbnm,./"] + [("mod", "Shift", 2.75)],
        [("mod", "Ctrl", 1.25), ("mod", "", 1.25), ("mod", "Alt", 1.25), ("key", " ", 6.25),
         ("mod", "AltGr", 1.25), ("mod", "", 1.25), ("mod", "", 1.25), ("mod", "Ctrl", 1.25)],
    ]
    width = int(LEFT * 2 + 15 * U + 14 * GAP)
    height = TOP + 5 * (U + GAP) + 64
    fonts = "Noto Sans Myanmar, Padauk, Myanmar Text, Noto Sans, DejaVu Sans, sans-serif"
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="%s">'
         % (width, height, width, height, fonts),
         '<rect width="100%" height="100%" fill="#ffffff"/>',
         '<text x="%d" y="34" font-size="24" font-weight="bold" fill="#222" font-family="%s">%s</text>'
         % (LEFT, _font_for(L.name), escape(L.name))]
    colours = {"": "#111111", "S": "#b3261e", "G": "#0b57d0", "SG": "#7b1fa2"}

    def label(txt, x, y, layer, anchor, dim):
        if txt is None:
            return
        if unicodedata.category(txt[0]) in ("Mn", "Mc", "Me"):
            txt = "\u25cc" + txt          # dotted circle so a lone vowel sign/tone mark draws correctly
        txt = txt if len(txt) <= 8 else txt[:7] + "…"
        size = 20 if len(txt) == 1 else 16 if len(txt) == 2 else 13 if len(txt) <= 4 else 10
        o.append('<text x="%.1f" y="%.1f" font-size="%d" text-anchor="%s" fill="%s" font-family="%s">%s</text>'
                 % (x, y, size, anchor, "#b0b0b0" if dim else colours[layer], _font_for(txt), escape(txt)))

    for r, row in enumerate(rows):
        x = LEFT
        y = TOP + r * (U + GAP)
        for kind, val, w in row:
            kw = w * U + (w - 1) * GAP
            if kind == "mod":
                o.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="6" fill="#ececec" stroke="#c8c8c8"/>' % (x, y, kw, U))
                if val:
                    o.append('<text x="%.1f" y="%d" font-size="12" text-anchor="middle" fill="#777">%s</text>'
                             % (x + kw / 2, y + U / 2 + 4, val))
            else:
                mapped = any((ly, val) in singles for ly in LAYERS)
                o.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="6" fill="%s" stroke="#9e9e9e"/>'
                         % (x, y, kw, U, "#f4f9ff" if mapped else "#fafafa"))
                if val == " ":
                    label(singles.get(("", " ")), x + kw / 2, y + U / 2 + 6, "", "middle", False)
                else:
                    for layer, ax, ay, anchor in (("", x + 8, y + U - 10, "start"), ("S", x + 8, y + 22, "start"),
                                                  ("G", x + kw - 8, y + U - 10, "end"), ("SG", x + kw - 8, y + 22, "end")):
                        txt = singles.get((layer, val))
                        dim = False
                        if txt is None and layer in ("", "S"):
                            txt, dim = key_to_char(layer, val), True
                        label(txt, ax, ay, layer, anchor, dim)
            x += kw + GAP
    ly = TOP + 5 * (U + GAP) + 24
    lx = LEFT
    for layer, text in (("", "Base"), ("S", "Shift"), ("G", "AltGr"), ("SG", "Shift+AltGr")):
        o.append('<rect x="%d" y="%d" width="14" height="14" rx="3" fill="%s"/>' % (lx, ly - 13, colours[layer]))
        o.append('<text x="%d" y="%d" font-size="15" fill="#333">%s</text>' % (lx + 22, ly, text))
        lx += 140
    o.append('<rect x="%d" y="%d" width="14" height="14" rx="3" fill="#b0b0b0"/>' % (lx, ly - 13))
    o.append('<text x="%d" y="%d" font-size="15" fill="#333">US default (no rule)</text>' % (lx + 22, ly))
    o.append("</svg>")
    return ("\n".join(o) + "\n").encode("utf-8"), skip, []


MAC_CODE = {v: k for k, v in MAC_KEYS.items()}
MAC_FIXED = {36: "\r", 48: "\t", 51: "\x08", 53: "\x1b", 71: "\x1b", 76: "\x03", 114: "\x05",
             115: "\x01", 116: "\x0b", 117: "\x7f", 119: "\x04", 121: "\x0c",
             123: "\x1c", 124: "\x1d", 125: "\x1f", 126: "\x1e",
             65: ".", 67: "*", 69: "+", 75: "/", 78: "-", 81: "=", 82: "0", 83: "1", 84: "2",
             85: "3", 86: "4", 87: "5", 88: "6", 89: "7", 91: "8", 92: "9"}
for _code in (122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111, 105, 107, 113, 106, 64, 79, 80, 90):
    MAC_FIXED[_code] = "\x10"          # function keys
MAC_CTRL = {"[": "\x1b", "\\": "\x1c", "]": "\x1d", "6": "\x1e", "-": "\x1f", " ": " "}


def _xr(s):
    out = []
    for ch in s:
        if ch.isascii() and ch.isprintable() and ch not in "&<>\"'":
            out.append(ch)
        else:
            out.append("&#x%04X;" % ord(ch))
    return "".join(out)


def write_keylayout(L):
    skip = Counter()
    singles = {}
    for lhs, out in L.rules.items():
        if len(lhs) == 1:
            singles[lhs[0]] = out
        else:
            skip["multi-key sequence (needs dead-key states; not generated)"] += 1

    def keymap(idx, layer):
        rows = {}
        for code, ch in MAC_FIXED.items():
            rows[code] = ch
        for base, code in MAC_CODE.items():
            if layer == "cmd":
                rows[code] = base
            elif layer == "ctrl":
                rows[code] = MAC_CTRL.get(base, chr(ord(base) - 96) if base.isalpha() else None)
            else:
                txt = singles.get((layer, base))
                if txt is None and layer in ("", "S"):
                    txt = key_to_char(layer, base)
                if txt is None and base == " ":
                    txt = " "
                rows[code] = txt
        lines = ['\t\t<keyMap index="%d">' % idx]
        for code in sorted(rows):
            if rows[code] is not None:
                lines.append('\t\t\t<key code="%d" output="%s"/>' % (code, _xr(rows[code])))
        lines.append("\t\t</keyMap>")
        return lines

    maxout = max([1] + [len(_units(v)) for v in singles.values()])
    kid = -(100 + zlib.crc32(L.name.encode("utf-8")) % 30000)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<!DOCTYPE keyboard SYSTEM "file://localhost/System/Library/DTDs/KeyboardLayout.dtd">',
           '<keyboard group="126" id="%d" name="%s" maxout="%d">' % (kid, _xr(L.name), maxout),
           "\t<layouts>"]
    for first, last in ((0, 17), (18, 18), (21, 23), (30, 30)):
        out.append('\t\t<layout first="%d" last="%d" mapSet="ANSI" modifiers="modifiers"/>' % (first, last))
    out += ["\t</layouts>", '\t<modifierMap id="modifiers" defaultIndex="0">']
    sel = ["caps?", "anyShift caps?", "anyOption caps?", "anyShift anyOption caps?",
           "command anyShift? anyOption? caps?", "anyControl anyShift? anyOption? caps?"]
    for i, keys in enumerate(sel):
        out += ['\t\t<keyMapSelect mapIndex="%d">' % i, '\t\t\t<modifier keys="%s"/>' % keys, "\t\t</keyMapSelect>"]
    out += ["\t</modifierMap>", '\t<keyMapSet id="ANSI">']
    for i, layer in enumerate(("", "S", "G", "SG", "cmd", "ctrl")):
        out += keymap(i, layer)
    out += ["\t</keyMapSet>", "</keyboard>", ""]
    return "\n".join(out).encode("utf-8"), skip, []


FORMATS = [
    ("kms", ".kms", "KeyMagic script (text)", write_kms),
    ("km2", ".km2", "KeyMagic binary (kms2km2 compiler လိုပါတယ်)", write_km2),
    ("mim", ".mim", "m17n  - ibus-m17n / fcitx5-m17n (Linux)", write_mim),
    ("kmn", ".kmn", "Keyman source (Keyman Developer နဲ့ compile)", write_kmn),
    ("klc", ".klc", "MS Keyboard Layout Creator (Windows)", write_klc),
    ("keylayout", ".keylayout", "macOS (.keylayout)", write_keylayout),
    ("chart", ".svg", "Keyboard layout chart ပုံ (SVG - ဘရောက်ဇာ/Inkscape နဲ့ ဖွင့်)", write_chart),
]

HINTS = {
    "mim": "m17n: mkdir -p ~/.m17n.d && cp *.mim ~/.m17n.d/ && ibus restart  (ပြီးရင် ibus-setup မှာ ထည့်ပါ)",
    "km2": "KeyMagic: keymagic3-gui > Keyboards > Add မှာ .km2 ကို ရွေးပါ",
    "kms": "KeyMagic: keymagic3-gui > Create Keyboard မှာ .kms ကို ဖွင့်ပြီး Try it နဲ့ စမ်းပါ",
    "kmn": "Keyman: Keyman Developer နဲ့ compile လုပ်ပါ (.kmn -> .kmx)",
    "klc": "Windows: MSKLC မှာ .klc ကို ဖွင့်ပြီး Build လုပ်ပါ",
    "chart": "ပုံ: ဘရောက်ဇာနဲ့ ဖွင့်ပါ။ PNG လိုရင် inkscape x.svg -o x.png -w 1600 (Myanmar font လိုပါတယ်: noto-fonts-extra)",
    "keylayout": "macOS: ~/Library/Keyboard Layouts/ ထဲ ထည့်ပြီး log out/in၊ ပြီးရင် System Settings > Keyboard > Input Sources မှာ ထည့်ပါ",
}


def out_filename(L, key, ext):
    if key == "mim":
        lang, name = mim_names(L)
        return "%s-%s.mim" % (lang, name)
    return L.stem + ext


def verify(L, key, ext, data, skip):
    """read the written bytes back and compare with the rules we meant to write"""
    if key == "chart":
        try:
            ET.fromstring(data)
        except ET.ParseError as e:
            return False, "SVG XML မမှန်ပါ: %s" % e
        return True, "SVG မှန်ကန်ပါတယ် (ပုံကို ဖွင့်ကြည့်ပါ)"
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "check" + ext)
        with open(path, "wb") as f:
            f.write(data)
        try:
            R, _ = load(path)
        except Exception as e:  # noqa
            return False, "ပြန်ဖတ်မရပါ: %s" % e
    exp = {k: v for k, v in L.rules.items()
           if not (key in ("klc", "keylayout") and len(k) == 1 and is_default(k[0][0], k[0][1], v))}
    wrong = [fmt_lhs(k) for k, v in R.rules.items() if exp.get(k) != v]
    want = len(exp) - sum(skip.values())
    if wrong:
        return False, "ပြန်ဖတ်တိုက်စစ်တာ မကိုက်ပါ: %s" % ", ".join(wrong[:5])
    if len(R.rules) != want:
        return False, "rule အရေအတွက် မကိုက်ပါ (ရေးမယ်ထင်တာ %d၊ ပြန်ဖတ်ရတာ %d)" % (want, len(R.rules))
    return True, "ပြန်ဖတ်စစ်ပြီး rule %d ခု တူညီပါတယ်" % len(R.rules)


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
def summary(L, fmt):
    one, seq = len(L.singles()), len(L.sequences())
    lay = Counter(t[0][0] or "-" for t in L.rules if len(t) == 1)
    lines = ["", "ဖတ်ပြီးပါပြီ  [%s]  \"%s\"" % (fmt, L.name),
             "  key တစ်ချက်နှိပ် rule : %d   (base %d | Shift %d | AltGr %d | Shift+AltGr %d)" %
             (one, lay.get("-", 0), lay.get("S", 0), lay.get("G", 0), lay.get("SG", 0))]
    if seq:
        lines.append("  key အတွဲ rule        : %d" % seq)
    if L.skips:
        lines.append("  ကူးမရလို့ ကျော်ထားတာ  : %d" % sum(L.skips.values()))
        for r, c in L.skips.most_common():
            lines.append("      - %s  x%d" % (r, c))
    for n in L.notes[:5]:
        lines.append("  note: " + n)
    sample = list(L.rules.items())[:6]
    if sample:
        lines.append("  ဥပမာ:")
        for lhs, out in sample:
            lines.append("      %-14s -> %s" % (fmt_lhs(lhs), out))
    return "\n".join(lines)


def ask_path(msg):
    p = input(msg).strip()
    if len(p) > 1 and p[0] == p[-1] and p[0] in "'\"":
        p = p[1:-1]
    return os.path.expanduser(p.replace("\\ ", " "))


def choose_formats(arg):
    keys = [f[0] for f in FORMATS]
    if arg:
        sel = [x.strip().lower() for x in arg.split(",") if x.strip()]
        if "all" in sel:
            return keys
        bad = [x for x in sel if x not in keys]
        if bad:
            sys.exit("Unknown format: %s  (use: %s)" % (",".join(bad), ",".join(keys)))
        return sel
    print("\nထုတ်ချင်တဲ့ format ကို ရွေးပါ (နံပါတ်တွေကို , နဲ့ ခြားပါ၊ a = အားလုံး):")
    for i, (k, ext, desc, _) in enumerate(FORMATS, 1):
        print("  [%d] %-5s %s" % (i, ext, desc))
    while True:
        s = input("ရွေးချယ်မှု: ").strip().lower()
        if s in ("a", "all"):
            return keys
        try:
            idx = sorted({int(x) for x in s.replace(" ", "").split(",") if x})
            if idx and all(1 <= i <= len(FORMATS) for i in idx):
                return [FORMATS[i - 1][0] for i in idx]
        except ValueError:
            pass
        print("  နံပါတ် 1-%d (သို့) a ကိုပဲ ရိုက်ပါ။" % len(FORMATS))


def main():
    ap = argparse.ArgumentParser(description="Keyboard layout converter (mim/kms/km2/kmn/klc/keylayout)")
    ap.add_argument("input", nargs="?", help="layout file")
    ap.add_argument("--to", help="comma list: kms,km2,mim,kmn,klc or all")
    ap.add_argument("-o", "--out", help="output folder")
    ap.add_argument("-y", "--yes", action="store_true", help="do not ask for confirmation")
    a = ap.parse_args()
    interactive = not (a.to and a.out and a.yes)

    path = os.path.expanduser(a.input) if a.input else ask_path("Layout ဖိုင်လမ်းကြောင်း (.mim .kms .km2 .kmn .klc .keylayout): ")
    if not os.path.isfile(path):
        sys.exit("ဖိုင်မတွေ့ပါ: %s" % path)
    try:
        L, fmt = load(path)
    except Exception as e:  # noqa
        sys.exit("ဖတ်မရပါ: %s" % e)
    print(summary(L, fmt))
    if not L.rules:
        sys.exit("\nပြောင်းလို့ရတဲ့ rule တစ်ခုမှ မတွေ့ပါ။")

    chosen = choose_formats(a.to)
    print("\nအတည်ပြုပါ:  %s  ->  %s" % (os.path.basename(path), ", ".join("." + k for k in chosen)))
    if not a.yes:
        if input("ဆက်လုပ်မလား? [Y/n] ").strip().lower() in ("n", "no"):
            sys.exit("ပယ်ဖျက်လိုက်ပါတယ်။")
    outdir = a.out
    if not outdir:
        default = os.path.join(os.getcwd(), "converted")
        outdir = os.path.expanduser(input("Output folder [%s]: " % default).strip() or default)
    os.makedirs(outdir, exist_ok=True)

    print()
    failed = 0
    written = []
    for key, ext, _, fn in FORMATS:
        if key not in chosen:
            continue
        try:
            data, skip, notes = fn(L, interactive) if key == "km2" else fn(L)
        except Exception as e:  # noqa
            print("  ✗ %-10s %s" % (ext, e))
            failed += 1
            continue
        name = out_filename(L, key, ext)
        dest = os.path.join(outdir, name)
        if os.path.exists(dest) and not a.yes:
            if input("  %s ရှိပြီးသား၊ ထပ်ရေးမလား? [y/N] " % dest).strip().lower() != "y":
                print("  - ကျော်လိုက်တယ်: %s" % name)
                continue
        with open(dest, "wb") as f:
            f.write(data)
        written.append(key)
        extra = ("  (ကျော် %d: %s)" % (sum(skip.values()), "; ".join(skip))) if skip else ""
        ok, msg = verify(L, key, ext, data, skip)
        print("  ✓ %s%s" % (dest, extra))
        print("      %s %s" % ("✔" if ok else "⚠", msg))
        if not ok:
            failed += 1
        for n in notes:
            print("      note: " + n)
    if written:
        print("\nအသုံးပြုပုံ:")
        for key in written:
            print("  - " + HINTS[key])
    print("\nပြီးပါပြီ။" if not failed else "\nအချို့ format မှာ ပြဿနာရှိပါတယ် - အပေါ်က ⚠/✗ ကို ကြည့်ပါ။")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nရပ်လိုက်ပါတယ်။")
