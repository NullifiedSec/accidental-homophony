# Accidental Homophony

A reproducible exploratory comparison of Bengali (Dhaka), American English and Japanese pronunciation dictionaries.

**Research question:** Does a Bengali word have a higher observed chance of sharing an IPA-derived pronunciation key with a Japanese dictionary entry than an English word?

This is a pilot, not a claim about all speakers, independent native vocabulary, or language ancestry.

## Interactive research explorer

The static explorer at [index.html](index.html) reads the committed aggregate reports directly. It provides the directional heatmap, all four matrix designs, three normalization modes, cell details and interactive summaries of Experiments 001–006. No frontend packages, analytics, backend or build step are required.

Preview from the repository root using a loopback-only server:

```sh
python3 -m http.server 8765 --bind 127.0.0.1
```

Open http://127.0.0.1:8765/ in a browser. Do not expose this development server publicly: a local checkout can contain ignored caches and Git metadata. For static hosting, publish only the tracked website and aggregate JSON files; never publish local caches or match CSVs. The repository root is compatible with GitHub Pages, but Pages is not enabled by this change.

Optional browser smoke test (Node.js 22.4+ and a locally installed Chromium-compatible browser):

```sh
node tests/explorer_smoke.mjs /path/to/chromium
```

It starts a temporary loopback server, exercises all matrix designs and normalization modes, selects a pair, changes experiment controls, checks desktop/mobile overflow and captures QA screenshots in a temporary directory. It does not deploy or modify research data.

## Reproduce

Python 3.10+; standard library only. Network access is required for the first download.

```sh
python3 -m unittest discover -s tests -v
python3 experiment.py
python3 matched_experiment.py
python3 audit_experiment.py
```

The script downloads revision-pinned upstream data into .cache, verifies SHA-256 hashes against sources.json and writes results/pilot.json plus local match CSVs. Use --offline after caching. The committed results are aggregate only; source dictionaries are not redistributed. Do not commit raw caches or match exports without reviewing upstream licensing.

## Pilot design

- Join WikiPron dictionary entries with 2018 FrequencyWords rankings after NFC and casefolding.
- Take the first 2,000 covered word types per source language; also report coverage within the same top 2,000 raw frequency ranks.
- Japanese target: combined kanji and hiragana dictionaries. Excluding katakana reduces but does not eliminate loanwords and nonlexical entries.
- A word is a hit when any listed pronunciation key exists in the Japanese target.
- Report three deterministic normalization schemes; see METHODOLOGY.md.
- No etymological filtering, speaker sampling, inferential significance claim or proof of independent origins.

See results/pilot.json for measured counts and METHODOLOGY.md for caveats.

## Experiment 002: matched comparison

Run `python3 matched_experiment.py --offline` after the source cache exists. It writes `results/matched.json` with overlap-standardized comparisons across frequency-rank, IPA-length and pronunciation-variant strata. The protocol and interpretation limits are in METHODOLOGY.md.

Default rank-and-length standardized results (all 50,000 raw frequency ranks; 191 shared strata):

| IPA matching | Bengali | English | Rate ratio |
| --- | ---: | ---: | ---: |
| Literal | 0.0294% | 0.0452% | 0.65 |
| Canonical | 1.643% | 0.0692% | 23.75 |
| Relaxed | 2.916% | 1.211% | 2.41 |

These are descriptive overlap-standardized rates, not population probabilities. The direction and magnitude depend on the IPA normalization. See the JSON for all controls, support counts and stratum-level aggregates.

## Experiment 003: dictionary-filtering sensitivity

Run `python3 audit_experiment.py` (or `--offline` after the filtered files are cached). It writes aggregate results to `results/filtered-audit.json`. The upstream filtered files are revision-pinned and hash-verified. All rates use the rank-and-length design.

| Scenario | Literal ratio | Canonical ratio | Relaxed ratio |
| --- | ---: | ---: | ---: |
| Unfiltered | 0.65 | 23.75 | 2.41 |
| Source filtered | 0.66 | 19.24 | 2.02 |
| Target filtered | 0.65 | 23.75 | 2.87 |
| Both filtered | 0.66 | 19.24 | 2.43 |
| Both filtered, minimum two IPA tokens | Undefined | 96.46 | 2.74 |

The target filter reduces Japanese word entries from 35,998 to 19,083. In the last scenario, neither source has literal matches, and English has only two canonical hits; the extreme ratio is unstable. This is not native-vocabulary filtering. See METHODOLOGY.md for the protocol and limits.

## Experiment 004: lexical metadata sensitivity

Run `python3 lexical_audit.py` to query Wiktionary categories for canonical match candidates from Experiment 003; use `--offline` to replay the cached metadata. The aggregate report is `results/lexical-audit.json`.

| Candidate policy | Bengali hits | English hits | Standardized ratio |
| --- | ---: | ---: | ---: |
| All candidates | 48 | 15 | 19.24 |
| Exclude flagged source/target spellings | 32 | 4 | 63.70 |
| Also require language-specific category metadata | 32 | 4 | 63.70 |

The denominator stays fixed (2,739 Bengali and 27,313 English words). The audit is spelling-level, does not establish native origin, and the ratio is unstable with only four surviving English hits. Live metadata is mutable: the cached snapshot is not redistributed and the report records its retrieval time and hash. Fresh downloads need not reproduce the historical report. See METHODOLOGY.md.

## Experiment 005: phonetic feature distance

Run `python3 feature_experiment.py` for the top 2,000 raw frequency ranks and `python3 feature_experiment.py --max-rank 50000` for the full-rank sensitivity comparison. Use `--offline` after caching. Both write separate aggregate reports under `results/`. A revision-pinned, SHA-256-verified PanPhon feature table is downloaded on first use; no additional Python packages are needed.

Primary complete-coverage cohort (rank-and-length standardized hit rates):

| Maximum feature edit distance | Bengali, top 2k | English, top 2k | Bengali, top 50k | English, top 50k |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 4.00% | 0.67% | 1.54% | 0.38% |
| 0.125 | 17.77% | 9.01% | 12.56% | 5.86% |
| 0.25 | 45.37% | 24.39% | 30.76% | 18.64% |
| 0.5 | 84.20% | 68.26% | 69.64% | 54.86% |
| 1 | 98.65% | 97.19% | 94.60% | 90.74% |

The full-rank primary cohort retains 2,417 of 2,739 Bengali words and 27,301 of 27,313 English words; unsupported breathy stops disproportionately affect Bengali. The target retains 19,077 of 19,083 spellings. Zero distance means identical feature vectors, not identical speech. No perceptual threshold is implied. See METHODOLOGY.md for the cost definition, coverage limitations and bounded search.

## Experiment 006: randomized pronunciation baselines

Run `python3 randomized_experiment.py --offline` for the full-rank study, and add `--max-rank 2000` for the common-word sensitivity run. Omit `--offline` to fetch the pinned dictionaries on a fresh setup. The default 499 trials per model use a fixed seed. Reports include each trial's standardized rates, gap, null summaries and group mobility. Nondefault seeds and trial counts get distinct output filenames.

| Model | Top 2k observed gap | Top 2k null mean | Upper-tail p | Top 50k observed gap | Top 50k null mean | Upper-tail p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Positional | 3.526 pp | 2.411 pp | 0.012 | 1.570 pp | 1.023 pp | 0.002 |
| Vowel-shape preserving | 3.526 pp | 3.279 pp | 0.254 | 1.570 pp | 1.462 pp | 0.256 |

The stricter null model preserves the per-token vowel-count shape, in addition to positional token frequencies and rank-and-length strata. Its null mean approaches the observed gap; the observed gap is not unusually large under that model. This is exploratory, conditional inference, not evidence of equal population rates or a causal decomposition. The experiment uses one deterministic source pronunciation per word, so its observed rates are not directly interchangeable with the earlier any-variant rates. See METHODOLOGY.md.

## Experiment 007: multilingual comparison matrix

Run `python3 matrix_experiment.py` (or `--offline` after caching). The report `results/multilingual-matrix.json` contains 1,332 directional rates across three normalization modes and four designs. All languages share the same source-stratum weights and target sample budget within each design. Expected target overlap is calculated analytically using hypergeometric absence probabilities, rather than random draws.

| Design | Languages | Shared strata | Target sample per language |
| --- | ---: | ---: | ---: |
| Dictionary | 12 | 15 | 976 |
| Frequency-controlled | 10 | 44 | 374 |
| Dictionary, tone letters removed | 12 | 26 | 1,437 |
| Frequency-controlled, tone letters removed | 10 | 64 | 372 |

In the canonical dictionary design Spanish → Portuguese (0.46781%) and Spanish → Italian (0.38282%) are among the strongest directional overlaps. Against Japanese, Italian (0.02908%), Spanish (0.02457%), Portuguese (0.02205%) and Korean (0.01781%) exceed Bengali (0.01604%), while English is 0.000126%. Vietnamese has zero matches before tone-letter removal, but nonzero matches after it; this diagnostic exposes transcription sensitivity. Hindi and Japanese lack the pinned frequency files and are omitted from frequency-controlled designs. These are conditional dictionary overlap rates, not demonstrated accidental homophones or linguistic relatedness. See METHODOLOGY.md.

## Contribute your language

See [CONTRIBUTING.md](CONTRIBUTING.md) for dataset requirements, a Spanish worked example, and how to submit reproducible aggregate results. The language runner reuses the same comparison engine and validates input hashes.

## Sources

- [WikiPron](https://github.com/CUNY-CL/wikipron) — multilingual pronunciation dictionaries derived from Wiktionary; Lee et al., 2020.
- [FrequencyWords](https://github.com/hermitdave/FrequencyWords) — corpus-derived frequency lists, 2018.
- Exact file URLs and content hashes are in sources.json. Upstream data retains its respective licensing; no new license is asserted over it.

## Next research steps

Audit dictionary noise and etymology; align comparable phonemic transcriptions; improve frequency and length comparability; validate near-homophones with speakers; quantify uncertainty and sensitivity across dialects, target dictionaries, and normalization choices. Keep exploratory and confirmatory analyses separate.
