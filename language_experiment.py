#!/usr/bin/env python3
"""Evaluate a contributor's language against Japanese with English as reference."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from experiment import MODES, get_sources, parse_lexicon, ranked_words, target_index
from matched_experiment import DESIGNS, RANK_BOUNDS, compare

MAX_SOURCE_BYTES = 64 * 1024 * 1024
SOURCE_FIELDS = {"url", "revision", "sha256", "license"}
MANIFEST_FIELDS = {"id", "name", "dialect", "transcription", "notes", "pronunciations", "frequencies"}


def validate_manifest(manifest):
    if not isinstance(manifest, dict) or set(manifest) != MANIFEST_FIELDS:
        raise ValueError("Manifest must contain exactly: " + ", ".join(sorted(MANIFEST_FIELDS)))
    for field in ("id", "name", "dialect", "transcription", "notes"):
        if not isinstance(manifest[field], str) or not manifest[field].strip():
            raise ValueError(f"Missing text: {field}")
    if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", manifest["id"]) or manifest["id"] == "en":
        raise ValueError("Use a lowercase language/dialect ID other than the reference 'en'")
    if manifest["transcription"] not in ("broad", "narrow"):
        raise ValueError("Transcription must be broad or narrow")
    for kind in ("pronunciations", "frequencies"):
        source = manifest[kind]
        if not isinstance(source, dict) or set(source) != SOURCE_FIELDS:
            raise ValueError(f"Invalid {kind} provenance fields")
        if any(not isinstance(v, str) or not v.strip() for v in source.values()):
            raise ValueError(f"Missing {kind} provenance")
        if not source["url"].startswith("https://"):
            raise ValueError(f"Use an HTTPS provenance URL for {kind}")
        if not re.fullmatch(r"[0-9a-f]{64}", source["sha256"]):
            raise ValueError(f"Invalid SHA-256 for {kind}")
    return manifest


def read_verified(path, source):
    # Paths are chosen explicitly by the CLI operator, never by contributor metadata.
    with path.open("rb") as f:
        raw = f.read(MAX_SOURCE_BYTES + 1)
    if len(raw) > MAX_SOURCE_BYTES:
        raise ValueError(f"Source exceeds {MAX_SOURCE_BYTES} bytes")
    if hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError(f"Source hash mismatch: {path.name}")
    return raw.decode("utf-8-sig")


def run(data, manifest, pronunciations, frequencies, max_rank):
    validate_manifest(manifest)
    if not 1 <= max_rank <= RANK_BOUNDS[-1]:
        raise ValueError("max rank must be between 1 and 50000")
    candidate = manifest["id"]
    lexicon = parse_lexicon(pronunciations)
    en = parse_lexicon(data["en"])
    ja = parse_lexicon(data["ja"])
    for word, variants in parse_lexicon(data["jh"]).items():
        ja[word].update(variants)
    rows = {
        candidate: [r for r in ranked_words(frequencies, lexicon) if r[1] <= max_rank],
        "en": [r for r in ranked_words(data["fe"], en) if r[1] <= max_rank],
    }
    if not all(rows.values()) or not ja:
        raise ValueError("Empty candidate, English reference, or Japanese target")
    report = {
        "language": manifest,
        "reference": "en (American English)",
        "target": "ja (kanji and hiragana)",
        "max_raw_rank": max_rank,
        "rank_band_upper_bounds": list(RANK_BOUNDS),
        "primary_design": "rank_length",
        "weighting": "minimum source count per shared stratum",
        "modes": {},
    }
    for mode in MODES:
        index = target_index(ja, mode)
        report["modes"][mode] = {
            design: compare(rows, index, mode, design, languages=(candidate, "en"))
            for design in DESIGNS
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--pronunciations", required=True, type=Path)
    parser.add_argument("--frequencies", required=True, type=Path)
    parser.add_argument("--offline", action="store_true", help="Use cached baseline data")
    parser.add_argument("--max-rank", type=int, default=50000)
    args = parser.parse_args()
    try:
        manifest = validate_manifest(json.loads(args.manifest.read_text(encoding="utf-8")))
        pronunciations = read_verified(args.pronunciations, manifest["pronunciations"])
        frequencies = read_verified(args.frequencies, manifest["frequencies"])
        report = run(get_sources(args.offline, False), manifest, pronunciations, frequencies, args.max_rank)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"Language experiment: {exc}\n")
    print(json.dumps(report, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
