#!/usr/bin/env python3
"""Сверяет русские главы с оригиналом из коммита в .translation-base.

Ошибки (ERROR) — то, что обязано совпадать: блоки кода, структура заголовков,
внешние ссылки и картинки. Предупреждения (WARN) — то, что стоит проверить глазами.

    python3 scripts/check_translation.py            # все главы из SUMMARY.md
    python3 scripts/check_translation.py maps.md    # выбранные главы
"""
import collections
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FENCE = re.compile(r"^ {0,3}(```|~~~)")


def base():
    with open(os.path.join(ROOT, ".translation-base")) as f:
        return f.read().strip()


def original(name):
    return subprocess.run(
        ["git", "-C", ROOT, "show", f"{base()}:{name}"],
        capture_output=True, text=True, check=True,
    ).stdout


def split(md):
    """Возвращает (блоки кода, строки текста вне кода)."""
    blocks, prose, cur, fence = [], [], None, None
    for line in md.splitlines():
        m = FENCE.match(line)
        if cur is None:
            if m:
                cur, fence = [line], m.group(1)
            else:
                prose.append(line)
        else:
            cur.append(line)
            if m and line.strip().startswith(fence) and line.strip().strip(fence[0]) == "":
                blocks.append("\n".join(cur))
                cur = None
    if cur is not None:
        blocks.append("\n".join(cur))
    return blocks, prose


def headings(prose):
    return [len(m.group(1)) for l in prose if (m := re.match(r"^(#{1,6})\s", l))]


def links(prose):
    text = "\n".join(prose)
    urls = re.findall(r"\]\(\s*<?([^)\s>]+)", text)
    urls += re.findall(r"""(?:src|href)=["']([^"']+)""", text)
    urls += re.findall(r"^\s*\[[^\]]+\]:\s*(\S+)", text, re.M)
    return urls


def is_anchor(url):
    return url.startswith("#") or (".md#" in url and not url.startswith("http"))


def inline_code(prose):
    return re.findall(r"`[^`\n]+`", "\n".join(prose))


def leftovers(prose):
    """Абзацы, которые выглядят непереведёнными."""
    out, para = [], []
    for line in prose + [""]:
        if line.strip():
            para.append(line)
            continue
        if para:
            text = " ".join(para)
            clean = re.sub(r"`[^`]*`|\]\([^)]*\)|<[^>]+>|https?://\S+", " ", text)
            lat = len(re.findall(r"[A-Za-z]", clean))
            cyr = len(re.findall(r"[А-Яа-яЁё]", clean))
            words = len(re.findall(r"\b[A-Za-z]{2,}\b", clean))
            if words >= 6 and lat > cyr:
                out.append(text[:100])
            para = []
    return out


def check(name):
    errors, warns = [], []
    path = os.path.join(ROOT, name)
    ru = open(path, encoding="utf-8").read()
    en = original(name)
    en_code, en_prose = split(en)
    ru_code, ru_prose = split(ru)

    if not re.search(r"[А-Яа-яЁё]", ru):
        errors.append("в файле нет русского текста")

    if en_code != ru_code:
        errors.append(f"блоки кода отличаются (оригинал {len(en_code)}, перевод {len(ru_code)})")
        for i, (a, b) in enumerate(zip(en_code, ru_code)):
            if a != b:
                errors.append(f"  первое расхождение в блоке №{i + 1}: {a.splitlines()[0][:60]!r}")
                break

    if headings(en_prose) != headings(ru_prose):
        errors.append(f"структура заголовков отличается: {headings(en_prose)} vs {headings(ru_prose)}")

    en_links = collections.Counter(u for u in links(en_prose) if not is_anchor(u))
    ru_links = collections.Counter(u for u in links(ru_prose) if not is_anchor(u))
    if en_links != ru_links:
        missing = list((en_links - ru_links).elements())
        extra = list((ru_links - en_links).elements())
        errors.append(f"ссылки отличаются: нет {missing[:5]}, лишние {extra[:5]}")

    en_anchors = [u for u in links(en_prose) if is_anchor(u)]
    ru_anchors = [u for u in links(ru_prose) if is_anchor(u)]
    if len(en_anchors) != len(ru_anchors):
        warns.append(f"якорных ссылок: оригинал {len(en_anchors)}, перевод {len(ru_anchors)}")

    en_ic = collections.Counter(inline_code(en_prose))
    ru_ic = collections.Counter(inline_code(ru_prose))
    if en_ic != ru_ic:
        missing = list((en_ic - ru_ic).elements())
        extra = list((ru_ic - en_ic).elements())
        warns.append(f"инлайн-код отличается: нет {missing[:6]}, лишний {extra[:6]}")

    for p in leftovers(ru_prose):
        warns.append(f"похоже на непереведённое: {p!r}")

    return errors, warns


def chapters():
    summary = open(os.path.join(ROOT, "SUMMARY.md"), encoding="utf-8").read()
    names = re.findall(r"\(([^)]+\.md)\)", summary)
    return list(dict.fromkeys(names)) + ["SUMMARY.md", "README.md"]


def main():
    names = sys.argv[1:] or chapters()
    failed = 0
    for name in names:
        errors, warns = check(name)
        status = "ERROR" if errors else ("WARN " if warns else "OK   ")
        print(f"{status} {name}")
        for e in errors:
            print(f"    ERROR {e}")
        for w in warns:
            print(f"    WARN  {w}")
        failed += bool(errors)
    print(f"\n{len(names)} файлов, с ошибками: {failed}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
