# Contribute a language

Speakers, linguists and developers are welcome to propose a language/dialect, challenge the methodology, or reproduce an existing analysis. We compare pronunciation keys against Japanese, not spelling or meaning. Negative results are just as welcome.

## Submit a language

1. Fork and clone the repository. Create a branch for your language.
2. Find a pronunciation dataset with space-delimited IPA segments and a frequency list for the same language. Record the dialect, transcription convention, stable revision, exact download URL, and applicable **data** license (not merely the software license). Prefer sources that permit research use. Do not scrape private data or submit raw dictionaries here.
3. Copy `languages/spa-la.json` to `languages/<language-id>.json`. Use a lowercase language/dialect identifier, e.g. `fin` or `por-br`. The ID `en` is reserved for our US English reference. Explain corpus/dialect mismatch, filtering and other limitations in notes. Keep every manifest field; SHA-256 hashes must be for the exact input bytes.
4. Prepare UTF-8 inputs: pronunciation TSV with `word<TAB>ipa segments` per line (one row per pronunciation); frequency text with `word count` per line, descending frequency, no header. The original row order defines ranks. Document any conversion and provide reproducible conversion instructions if the source is not already in this format.
5. Save inputs outside tracked files, for example in `.cache/`. Calculate `sha256sum` for both; enter hashes in the manifest. The runner never fetches contributor-supplied URLs; review and download sources yourself.
6. Run the language experiment and unit tests. Commit the manifest and aggregate JSON only, plus any necessary reproducible conversion code or notes. Do not commit caches, raw data or word-level exports. Verify source terms before sharing anything beyond aggregate results.

## Worked example: Latin American Spanish

From the repository root:

```sh
mkdir -p .cache
curl -fL 'https://raw.githubusercontent.com/CUNY-CL/wikipron/d282e848a211ea31cfd730f0ced8bc8cdab9e83d/data/scrape/tsv/spa_latn_la_broad.tsv' -o .cache/spa-pron.txt
curl -fL 'https://raw.githubusercontent.com/hermitdave/FrequencyWords/525f9b560de45753a5ea01069454e72e9aa541c6/content/2018/es/es_50k.txt' -o .cache/spa-freq.txt
python3 language_experiment.py --manifest languages/spa-la.json --pronunciations .cache/spa-pron.txt --frequencies .cache/spa-freq.txt > results/language-spa-la.json
python3 -m unittest discover -s tests -v
```

The runner downloads only the existing pinned baseline sources if missing; use `--offline` once they are cached. A hash mismatch or an empty dictionary/frequency join fails rather than producing a misleading zero rate. The report compares the candidate and American English on shared strata and includes all three normalization methods. Each candidate defines a different overlap population, so do **not** rank languages by these ratios as if their comparison populations were identical.

## Open a PR

Describe the language, dialect, provenance, license, data preparation, observed results for all modes, and caveats. Include the commands you actually ran. Report disagreements or failures; don't tune normalization to make a language win. For methodology changes, explain the rationale and preserve reproducibility of existing experiments. No screenshots are needed for CLI/data changes.

Code licensing for this repository has not yet been selected by the maintainer. Public visibility alone is not an open-source license; clarify contribution terms with the maintainer if needed before submitting code.
