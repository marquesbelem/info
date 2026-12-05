#!/usr/bin/env python3
"""
Zero-token, non-AI CLI to sync/translate PT JSON data files in src/data/pt/
to EN JSON files in src/data/en/ using Google Translate's public HTTP endpoint.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    requests = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = REPO_ROOT / ".cache" / "translate_data.json"
TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"

NON_TRANSLATABLE_KEYS = {
    "id",
    "link",
    "github",
    "url",
    "src",
    "video",
    "image",
    "icon",
    "company",
}

ASSET_EXT_RE = re.compile(
    r"^[\w./-]+\.(png|jpg|jpeg|svg|webp|gif|mp4|webm|json)$", re.IGNORECASE
)

PROTECTED_TERMS = sorted(
    [
        "Camis GameDev",
        "Camis Wiki",
        "Loot Finance",
        "Looot Finance",
        "LootFinance",
        "Feministech",
        "Rogue Snail",
        "Webcore Games",
        "Ambra Gaming",
        "Bitcake Studio",
        "Izotonic Studios",
        "Izotonic Studio",
        "Izocast",
        "ScriptableObjects",
        "UnityWebRequest",
        "Unity Test Framework",
        "MochaJS",
        "Prisma ORM",
        "Next.js",
        "Save the Bloogs",
        "Save The Bloogs",
        "Relic Hunters Legend",
        "Crisálida",
        "Pingoal",
        "PROACOINS",
        "Tika Books",
    ],
    key=len,
    reverse=True,
)

DEFAULT_CATEGORY_MAP = {
    "Todos": "All",
    "Sistemas": "Systems",
    "Embarcados": "Embedded",
    "Mobile": "Mobile",
    "Multiplayer Online": "Multiplayer Online",
    "Single Player": "Single Player",
    "Skills": "Skills",
    "Evento": "Event",
    "Mentoria": "Mentorship",
    "Podcast": "Podcast",
    "Educação": "Education",
    "Palestra": "Talk",
    "Testes Automatizados": "Automated Testing",
    "Liderança": "Leadership",
    "Jogos": "Games",
    "Vibe Coding": "Vibe Coding",
    "Vibe coding": "Vibe coding",
}

TECHNICAL_TAGS = {
    t.lower(): t
    for t in [
        "Unity",
        "Unity DOTS",
        "C#",
        "C++",
        "C",
        ".NET",
        ".Net Core",
        "Node.js",
        "Docker",
        "AWS",
        "Steam",
        "Mobile",
        "CI/CD",
        "MMO",
        "ECS",
        "JSON",
        "OOP",
        "NPC AI",
        "UI/UX",
        "Google Play",
        "Shell Script",
        "Linux",
        "SVN",
        "Angular",
        "FullStack",
        "RESTful API",
        "Spark AR",
        "Instagram",
        "Low-Code",
        "Game Engines",
        "Next.js",
        "Next.js (App Router)",
        "TypeScript",
        "JavaScript",
        "PostgreSQL",
        "Prisma ORM",
        "Recharts",
        "JWT",
        "Vibe coding",
        "Vibe Coding",
        "Skill",
        "Skills",
        "AI",
    ]
}

TAG_GLOSSARY = {
    "Testes Automatizados": "Automated Testing",
    "Integração SDK": "SDK Integration",
    "Integração de API": "API Integration",
    "Refatoração de UI": "UI Refactoring",
    "Arquitetura Modular": "Modular Architecture",
    "Arquitetura": "Architecture",
    "Ferramentas": "Tools",
    "Otimização": "Optimization",
    "Refatoração": "Refactoring",
    "Gravação de Áudio": "Audio Recording",
    "Ativação": "Activation",
}


def setup_console_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")


def normalize_asset(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    s = val.strip()
    if s.startswith("./"):
        s = s[2:]
    elif s.startswith("/"):
        s = s[1:]
    return s


def is_non_translatable_value(val: str) -> bool:
    s = val.strip()
    if not s:
        return True
    if s.startswith(("http://", "https://", "mailto:")):
        return True
    if s.startswith(("assets/", "./assets/", "/assets/", "data/")):
        return True
    if ASSET_EXT_RE.match(s):
        return True
    if not any(ch.isalpha() for ch in s):
        return True
    return False


def protect_terms(text: str) -> tuple[str, dict[int, str]]:
    mapping: dict[int, str] = {}
    pattern = re.compile("|".join(re.escape(t) for t in PROTECTED_TERMS))

    def repl(match: re.Match[str]) -> str:
        idx = len(mapping)
        mapping[idx] = match.group(0)
        return f"[#K{idx}#]"

    return pattern.sub(repl, text), mapping


def restore_terms(text: str, mapping: dict[int, str]) -> str:
    if not mapping:
        return text

    def repl(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        return mapping.get(idx, match.group(0))

    return re.sub(r"\[\s*#\s*K(\d+)\s*#\s*\]", repl, text, flags=re.IGNORECASE)


def normalize_html_tags(text: str) -> str:
    text = re.sub(r"<\s*/\s*([a-zA-Z0-9]+)\s*>", r"</\1>", text)
    text = re.sub(
        r"<\s*(br|span|strong|ul|li|em|b|i)\s*>",
        r"<\1>",
        text,
        flags=re.IGNORECASE,
    )
    return text


def chunk_text(text: str, max_len: int = 3500) -> list[tuple[str, str]]:
    """Split long text on <br><br> or newline boundaries; return [(chunk, sep)]."""
    if len(text) <= max_len:
        return [(text, "")]

    parts = re.split(r"(<br\s*/?>\s*<br\s*/?>|\n)", text, flags=re.IGNORECASE)
    chunks: list[tuple[str, str]] = []
    buf = ""
    pending_sep = ""

    i = 0
    while i < len(parts):
        segment = parts[i]
        sep = parts[i + 1] if i + 1 < len(parts) else ""
        if buf and len(buf) + len(pending_sep) + len(segment) > max_len:
            chunks.append((buf, pending_sep))
            buf = segment
            pending_sep = sep
        else:
            if buf:
                buf = buf + pending_sep + segment
            else:
                buf = segment
            pending_sep = sep
        i += 2

    if buf or not chunks:
        chunks.append((buf, ""))
    return chunks


class HttpTranslator:
    def __init__(
        self,
        source: str,
        target: str,
        string_cache: dict[str, str],
        dry_run: bool = False,
    ) -> None:
        self.source = source
        self.target = target
        self.string_cache = string_cache
        self.dry_run = dry_run
        self.http_calls = 0
        self._last_call = 0.0
        self._session = requests.Session() if requests is not None else None

    def _cache_key(self, text: str) -> str:
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        return f"{self.source}:{self.target}:{digest}"

    def _fetch_chunk(self, text: str) -> str:
        params = {
            "client": "gtx",
            "sl": self.source,
            "tl": self.target,
            "dt": "t",
            "q": text,
        }
        delays = [0.5, 1.0, 2.0]
        last_err: Exception | None = None

        for attempt, delay in enumerate(delays, start=1):
            elapsed = time.monotonic() - self._last_call
            if elapsed < 0.12:
                time.sleep(0.12 - elapsed)
            try:
                self._last_call = time.monotonic()
                self.http_calls += 1
                if self._session is not None:
                    resp = self._session.get(TRANSLATE_URL, params=params, timeout=15)
                    resp.raise_for_status()
                    payload = resp.json()
                else:
                    query = urllib.parse.urlencode(params)
                    req = urllib.request.Request(
                        f"{TRANSLATE_URL}?{query}",
                        headers={"User-Agent": "Mozilla/5.0"},
                    )
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        payload = json.loads(resp.read().decode("utf-8"))
                segments = payload[0] if isinstance(payload, list) and payload else []
                return "".join(seg[0] for seg in segments if seg and seg[0])
            except Exception as exc:
                last_err = exc
                if attempt < len(delays):
                    time.sleep(delay)

        raise RuntimeError(f"Google Translate request failed after retries: {last_err}")

    def translate(self, text: str) -> str:
        if is_non_translatable_value(text):
            return text

        key = self._cache_key(text)
        if key in self.string_cache:
            return self.string_cache[key]

        leading = text[: len(text) - len(text.lstrip())]
        trailing = text[len(text.rstrip()) :]
        core = text.strip()

        protected, mapping = protect_terms(core)
        chunks = chunk_text(protected)
        translated_parts: list[str] = []
        for chunk, sep in chunks:
            if chunk.strip():
                translated_parts.append(self._fetch_chunk(chunk))
            else:
                translated_parts.append(chunk)
            if sep:
                translated_parts.append(sep)

        combined = "".join(translated_parts)
        restored = restore_terms(combined, mapping)
        normalized = normalize_html_tags(restored)
        result = f"{leading}{normalized}{trailing}"

        if not self.dry_run:
            self.string_cache[key] = result
        return result


def build_category_map(pt_dir: Path, en_dir: Path) -> dict[str, str]:
    mapping = dict(DEFAULT_CATEGORY_MAP)
    for fname in ("filters.json", "filters-events.json"):
        pt_file = pt_dir / fname
        en_file = en_dir / fname
        if pt_file.exists() and en_file.exists():
            try:
                pt_list = load_json(pt_file)
                en_list = load_json(en_file)
                if isinstance(pt_list, list) and isinstance(en_list, list) and len(pt_list) == len(en_list):
                    for p, e in zip(pt_list, en_list):
                        if isinstance(p, dict) and isinstance(e, dict):
                            pn = p.get("name")
                            en = e.get("name")
                            if isinstance(pn, str) and isinstance(en, str) and pn and en:
                                mapping[pn] = en
            except Exception:
                pass
    return mapping


def build_project_title_map(pt_dir: Path, en_dir: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    pt_file = pt_dir / "projects.json"
    en_file = en_dir / "projects.json"
    if pt_file.exists() and en_file.exists():
        try:
            pt_list = load_json(pt_file)
            en_list = load_json(en_file)
            if isinstance(pt_list, list) and isinstance(en_list, list):
                for p, e in zip(pt_list, en_list):
                    if isinstance(p, dict) and isinstance(e, dict):
                        pt_t = p.get("title")
                        en_t = e.get("title")
                        if isinstance(pt_t, str) and isinstance(en_t, str) and pt_t and en_t:
                            mapping[pt_t] = en_t
        except Exception:
            pass
    return mapping


def translate_category(
    val: str, category_map: dict[str, str], translator: HttpTranslator
) -> str:
    if val in category_map:
        return category_map[val]
    return translator.translate(val)


def translate_tag(tag: str, translator: HttpTranslator) -> str:
    if tag in TAG_GLOSSARY:
        return TAG_GLOSSARY[tag]
    lower = tag.strip().lower()
    if lower in TECHNICAL_TAGS:
        return TECHNICAL_TAGS[lower]
    if is_non_translatable_value(tag):
        return tag
    return translator.translate(tag)


def translate_value(
    val: Any,
    key: str | None,
    filename: str,
    category_map: dict[str, str],
    project_map: dict[str, str],
    translator: HttpTranslator,
) -> Any:
    if key in NON_TRANSLATABLE_KEYS:
        return val
    if isinstance(val, str):
        if key == "category" or (filename.startswith("filters") and key == "name"):
            return translate_category(val, category_map, translator)
        if filename == "wiki.json" and key == "project":
            return project_map.get(val, val)
        return translator.translate(val)
    if isinstance(val, list):
        if key == "tags":
            return [
                translate_tag(item, translator) if isinstance(item, str) else item
                for item in val
            ]
        return [
            translate_value(item, None, filename, category_map, project_map, translator)
            for item in val
        ]
    if isinstance(val, dict):
        return {
            k: translate_value(v, k, filename, category_map, project_map, translator)
            for k, v in val.items()
        }
    return val


def item_snapshot_key(item: dict[str, Any], index: int) -> str:
    for field in ("id", "github", "link"):
        v = item.get(field)
        if isinstance(v, str) and v.strip():
            return f"{field}:{v.strip()}"
    for field in ("image", "src"):
        v = normalize_asset(item.get(field))
        if v:
            return f"{field}:{v}"
    if isinstance(item.get("company"), str) and isinstance(item.get("date"), str):
        years = "-".join(re.findall(r"\d{4}", item["date"]))
        return f"exp:{item['company'].strip().lower()}:{years}"
    for field in ("title", "name"):
        v = item.get(field)
        if isinstance(v, str) and v.strip():
            return f"{field}:{v.strip()}"
    return f"idx:{index}"


def match_list_items(
    pt_list: list[dict[str, Any]],
    en_list: list[dict[str, Any]],
    filename: str,
    category_map: dict[str, str],
) -> list[int | None]:
    matches: list[int | None] = [None] * len(pt_list)
    used_en: set[int] = set()

    def try_match(predicate) -> None:
        for pi, p in enumerate(pt_list):
            if matches[pi] is not None:
                continue
            for ei, e in enumerate(en_list):
                if ei in used_en:
                    continue
                if predicate(p, e):
                    matches[pi] = ei
                    used_en.add(ei)
                    break

    # Pass 1: exact non-empty id
    try_match(
        lambda p, e: isinstance(p.get("id"), str)
        and p.get("id", "").strip()
        and p.get("id") == e.get("id")
    )
    # Pass 2: exact non-empty github
    try_match(
        lambda p, e: isinstance(p.get("github"), str)
        and p.get("github", "").strip()
        and p.get("github") == e.get("github")
    )
    # Pass 3: normalized non-empty image or src
    try_match(
        lambda p, e: (
            normalize_asset(p.get("image"))
            and normalize_asset(p.get("image")) == normalize_asset(e.get("image"))
        )
        or (
            normalize_asset(p.get("src"))
            and normalize_asset(p.get("src")) == normalize_asset(e.get("src"))
        )
    )
    # Pass 4: exact non-empty link
    try_match(
        lambda p, e: isinstance(p.get("link"), str)
        and p.get("link", "").strip()
        and p.get("link") == e.get("link")
    )
    # Pass 5: company + years in date
    try_match(
        lambda p, e: isinstance(p.get("company"), str)
        and isinstance(e.get("company"), str)
        and p["company"].strip().lower() == e["company"].strip().lower()
        and re.findall(r"\d{4}", str(p.get("date", "")))
        == re.findall(r"\d{4}", str(e.get("date", "")))
    )
    # Pass 6: exact title / name or mapped filter name
    try_match(
        lambda p, e: (
            isinstance(p.get("title"), str)
            and p.get("title", "").strip()
            and p.get("title") == e.get("title")
        )
        or (
            isinstance(p.get("name"), str)
            and p.get("name", "").strip()
            and (
                p.get("name") == e.get("name")
                or (
                    filename.startswith("filters")
                    and category_map.get(p["name"]) == e.get("name")
                )
            )
        )
    )

    # Pass 7: relative order for remaining items without conflicting identifiers
    def compatible_fallback(p: dict[str, Any], e: dict[str, Any]) -> bool:
        for field in ("id", "github", "link"):
            pv = (p.get(field) or "").strip() if isinstance(p.get(field), str) else ""
            ev = (e.get(field) or "").strip() if isinstance(e.get(field), str) else ""
            if pv != ev:
                return False
        for field in ("image", "src"):
            if normalize_asset(p.get(field)) != normalize_asset(e.get(field)):
                return False
        p_cat = p.get("category")
        e_cat = e.get("category")
        if isinstance(p_cat, str) and isinstance(e_cat, str):
            mapped = category_map.get(p_cat)
            if mapped and mapped != e_cat:
                return False
        return True

    try_match(compatible_fallback)
    return matches


def sync_video_list(
    pt_videos: list[Any],
    en_videos: list[Any] | None,
    pt_snap_videos: list[Any] | None,
    force: bool,
    translator: HttpTranslator,
) -> tuple[list[Any], bool]:
    if not pt_videos:
        return [], bool(en_videos)

    en_dicts = [v for v in (en_videos or []) if isinstance(v, dict)]
    snap_by_src: dict[str, dict[str, Any]] = {}
    for sv in pt_snap_videos or []:
        if isinstance(sv, dict):
            s = normalize_asset(sv.get("src") or sv.get("url") or sv.get("video"))
            if s:
                snap_by_src[s] = sv

    en_by_src: dict[str, dict[str, Any]] = {}
    for ev in en_dicts:
        s = normalize_asset(ev.get("src") or ev.get("url") or ev.get("video"))
        if s:
            en_by_src[s] = ev

    result: list[Any] = []
    changed = en_videos is None or len(pt_videos) != len(en_videos)

    for idx, pv in enumerate(pt_videos):
        if isinstance(pv, str):
            result.append(pv)
            continue
        if not isinstance(pv, dict):
            result.append(pv)
            continue

        src_key = normalize_asset(pv.get("src") or pv.get("url") or pv.get("video"))
        ev = en_by_src.get(src_key) if src_key else (en_dicts[idx] if idx < len(en_dicts) else None)
        sv = snap_by_src.get(src_key) if src_key else None

        if ev is None or force:
            out_v = {
                k: (v if k in NON_TRANSLATABLE_KEYS else translator.translate(v) if isinstance(v, str) else v)
                for k, v in pv.items()
            }
            result.append(out_v)
            changed = True
            continue

        out_v: dict[str, Any] = {}
        for k, v in pv.items():
            if k in NON_TRANSLATABLE_KEYS:
                out_v[k] = v
                if ev.get(k) != v:
                    changed = True
            elif isinstance(v, str):
                ev_val = ev.get(k)
                snap_val = sv.get(k) if isinstance(sv, dict) else None
                if (not isinstance(ev_val, str) or not ev_val.strip()) and v.strip():
                    out_v[k] = translator.translate(v)
                    changed = True
                elif sv is not None and snap_val != v:
                    out_v[k] = translator.translate(v)
                    changed = True
                else:
                    out_v[k] = ev_val
            else:
                out_v[k] = v
        result.append(out_v)

    return result, changed


def sync_dict(
    pt_dict: dict[str, Any],
    en_dict: dict[str, Any] | None,
    snap_dict: dict[str, Any] | None,
    filename: str,
    category_map: dict[str, str],
    project_map: dict[str, str],
    force: bool,
    translator: HttpTranslator,
) -> tuple[dict[str, Any], int, int, int]:
    kept = added = updated = 0
    out: dict[str, Any] = {}

    for k, pt_val in pt_dict.items():
        en_val = en_dict.get(k) if isinstance(en_dict, dict) else None
        snap_val = snap_dict.get(k) if isinstance(snap_dict, dict) else None

        if isinstance(pt_val, dict):
            sub_out, sk, sa, su = sync_dict(
                pt_val,
                en_val if isinstance(en_val, dict) else None,
                snap_val if isinstance(snap_val, dict) else None,
                filename,
                category_map,
                project_map,
                force,
                translator,
            )
            out[k] = sub_out
            kept += sk
            added += sa
            updated += su
        elif k in NON_TRANSLATABLE_KEYS:
            out[k] = pt_val
        elif isinstance(pt_val, str):
            if force or not isinstance(en_val, str) or (not en_val.strip() and pt_val.strip()):
                out[k] = translate_value(pt_val, k, filename, category_map, project_map, translator)
                if en_val is None:
                    added += 1
                else:
                    updated += 1
            elif snap_dict is not None and snap_val != pt_val:
                out[k] = translate_value(pt_val, k, filename, category_map, project_map, translator)
                updated += 1
            else:
                out[k] = en_val
                kept += 1
        else:
            out[k] = translate_value(pt_val, k, filename, category_map, project_map, translator)

    return out, kept, added, updated


def sync_list(
    pt_list: list[dict[str, Any]],
    en_list: list[dict[str, Any]],
    snap_items: dict[str, dict[str, Any]],
    filename: str,
    category_map: dict[str, str],
    project_map: dict[str, str],
    force: bool,
    translator: HttpTranslator,
) -> tuple[list[dict[str, Any]], int, int, int]:
    matches = match_list_items(pt_list, en_list, filename, category_map)
    kept = added = updated = 0
    result: list[dict[str, Any]] = []

    for idx, pt_item in enumerate(pt_list):
        en_idx = matches[idx]
        en_item = en_list[en_idx] if en_idx is not None else None
        skey = item_snapshot_key(pt_item, idx)
        snap_item = snap_items.get(skey)

        if en_item is None or force:
            translated_item = translate_value(
                pt_item, None, filename, category_map, project_map, translator
            )
            result.append(translated_item)
            if en_item is None:
                added += 1
            else:
                updated += 1
            continue

        out_item: dict[str, Any] = {}
        item_updated = False

        for k, pt_val in pt_item.items():
            if k in NON_TRANSLATABLE_KEYS:
                out_item[k] = pt_val
                continue

            if k in ("videos", "video") and isinstance(pt_val, list):
                en_vids = en_item.get(k) if isinstance(en_item.get(k), list) else None
                snap_vids = (
                    snap_item.get(k)
                    if isinstance(snap_item, dict) and isinstance(snap_item.get(k), list)
                    else None
                )
                synced_vids, vids_changed = sync_video_list(
                    pt_val, en_vids, snap_vids, force, translator
                )
                out_item[k] = synced_vids
                if vids_changed:
                    item_updated = True
                continue

            en_val = en_item.get(k)
            snap_val = snap_item.get(k) if isinstance(snap_item, dict) else None

            if isinstance(pt_val, str):
                missing_or_empty = (not isinstance(en_val, str)) or (
                    not en_val.strip() and bool(pt_val.strip())
                )
                pt_edited = snap_item is not None and snap_val != pt_val
                if missing_or_empty or pt_edited:
                    out_item[k] = translate_value(
                        pt_val, k, filename, category_map, project_map, translator
                    )
                    item_updated = True
                else:
                    out_item[k] = en_val
            elif isinstance(pt_val, list):
                missing = not isinstance(en_val, list) or (len(en_val) == 0 and len(pt_val) > 0)
                pt_edited = snap_item is not None and snap_val != pt_val
                if missing or pt_edited:
                    out_item[k] = translate_value(
                        pt_val, k, filename, category_map, project_map, translator
                    )
                    item_updated = True
                else:
                    out_item[k] = en_val
            elif isinstance(pt_val, dict):
                sub_out, _, sub_added, sub_updated = sync_dict(
                    pt_val,
                    en_val if isinstance(en_val, dict) else None,
                    snap_val if isinstance(snap_val, dict) else None,
                    filename,
                    category_map,
                    project_map,
                    force,
                    translator,
                )
                out_item[k] = sub_out
                if sub_added or sub_updated:
                    item_updated = True
            else:
                out_item[k] = pt_val

        result.append(out_item)
        if item_updated:
            updated += 1
        else:
            kept += 1

    return result, kept, added, updated


def resolve_targets(
    raw_targets: list[str],
    use_all: bool,
    source_lang: str,
    target_lang: str,
    explicit_out: str | None,
) -> list[tuple[Path, Path]]:
    pt_dir = REPO_ROOT / "src" / "data" / source_lang
    en_dir = REPO_ROOT / "src" / "data" / target_lang

    if use_all or (len(raw_targets) == 1 and raw_targets[0].lower() == "all"):
        if explicit_out:
            raise SystemExit("Error: --out cannot be used with --all.")
        files = sorted(pt_dir.glob("*.json"))
        priority = {"filters.json": 0, "filters-events.json": 1, "projects.json": 2}
        files.sort(key=lambda p: (priority.get(p.name, 10), p.name))
        return [(p, en_dir / p.name) for p in files]

    if explicit_out and len(raw_targets) != 1:
        raise SystemExit("Error: --out can only be used with a single target.")

    resolved: list[tuple[Path, Path]] = []
    for raw in raw_targets:
        candidate = Path(raw)
        if not candidate.suffix:
            pt_path = pt_dir / f"{raw}.json"
            en_path = en_dir / f"{raw}.json"
        elif candidate.parent == Path("."):
            pt_path = pt_dir / candidate.name
            en_path = en_dir / candidate.name
        else:
            full = candidate if candidate.is_absolute() else (Path.cwd() / candidate).resolve()
            # If user passed src/data/en/<name>.json, map source to src/data/pt/<name>.json
            if full.parent.name == target_lang and (pt_dir / full.name).exists():
                pt_path = pt_dir / full.name
                en_path = full
            else:
                pt_path = full
                en_path = en_dir / full.name

        if explicit_out:
            out_p = Path(explicit_out)
            en_path = out_p if out_p.is_absolute() else (Path.cwd() / out_p).resolve()

        if not pt_path.exists():
            raise SystemExit(f"Error: source file not found: {pt_path}")
        resolved.append((pt_path, en_path))

    return resolved


def load_cache() -> dict[str, Any]:
    if CACHE_PATH.exists():
        try:
            data = load_json(CACHE_PATH)
            if isinstance(data, dict):
                data.setdefault("strings", {})
                data.setdefault("snapshots", {})
                return data
        except Exception:
            pass
    return {"strings": {}, "snapshots": {}}


def save_cache(cache: dict[str, Any]) -> None:
    save_json(CACHE_PATH, cache)


def main(argv: list[str] | None = None) -> int:
    setup_console_utf8()

    parser = argparse.ArgumentParser(
        prog="translate_data.py",
        description=(
            "Translate/sync Portuguese JSON files in src/data/pt/ to English in src/data/en/ "
            "without AI tokens (uses Google Translate's public HTTP endpoint + local cache)."
        ),
        epilog=(
            "Examples:\n"
            "  python scripts/translate_data.py projects\n"
            "  python scripts/translate_data.py src/data/pt/projects.json --dry-run\n"
            "  python scripts/translate_data.py --all\n"
            "  python scripts/translate_data.py wiki --force\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "targets",
        nargs="*",
        help="Target file(s): short name (e.g. 'projects'), filename, path, or 'all'.",
    )
    parser.add_argument("-a", "--all", action="store_true", help="Sync all JSON files in src/data/<source>/.")
    parser.add_argument("-o", "--out", help="Explicit output JSON path (single target only).")
    parser.add_argument("-f", "--force", action="store_true", help="Re-translate all fields from scratch.")
    parser.add_argument("-n", "--dry-run", action="store_true", help="Preview changes without writing files.")
    parser.add_argument("--source", default="pt", help="Source language code (default: pt).")
    parser.add_argument("--target", default="en", help="Target language code (default: en).")

    args = parser.parse_args(argv)
    if not args.targets and not args.all:
        parser.print_help()
        return 0

    pairs = resolve_targets(args.targets, args.all, args.source, args.target, args.out)
    cache = load_cache()
    translator = HttpTranslator(
        source=args.source,
        target=args.target,
        string_cache=cache["strings"],
        dry_run=args.dry_run,
    )

    pt_dir = REPO_ROOT / "src" / "data" / args.source
    en_dir = REPO_ROOT / "src" / "data" / args.target

    for pt_path, en_path in pairs:
        category_map = build_category_map(pt_dir, en_dir)
        project_map = build_project_title_map(pt_dir, en_dir)

        pt_data = load_json(pt_path)
        en_exists = en_path.exists()
        en_data = load_json(en_path) if en_exists else None
        file_snaps = cache["snapshots"].get(pt_path.name)

        if isinstance(pt_data, list):
            en_list = en_data if isinstance(en_data, list) else []
            snap_items = file_snaps if isinstance(file_snaps, dict) else {}
            result, kept, added, updated = sync_list(
                pt_data,
                en_list,
                snap_items,
                pt_path.name,
                category_map,
                project_map,
                args.force,
                translator,
            )
            new_snap: Any = {
                item_snapshot_key(item, i): item for i, item in enumerate(pt_data) if isinstance(item, dict)
            }
        elif isinstance(pt_data, dict):
            en_dict = en_data if isinstance(en_data, dict) else None
            snap_dict = file_snaps if isinstance(file_snaps, dict) else None
            result, kept, added, updated = sync_dict(
                pt_data,
                en_dict,
                snap_dict,
                pt_path.name,
                category_map,
                project_map,
                args.force,
                translator,
            )
            new_snap = pt_data
        else:
            result = pt_data
            kept = added = updated = 0
            new_snap = pt_data

        wrote = False
        if not args.dry_run:
            if not en_exists or result != en_data:
                save_json(en_path, result)
                wrote = True
            cache["snapshots"][pt_path.name] = new_snap

        status = "dry-run" if args.dry_run else ("written" if wrote else "unchanged")
        print(
            f"[{status}] {pt_path.name}: kept={kept}, added={added}, updated={updated} -> {en_path}"
        )

    if not args.dry_run:
        save_cache(cache)

    print(f"Done. HTTP translation calls: {translator.http_calls}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
