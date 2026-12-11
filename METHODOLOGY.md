# Pilot protocol

## Units and sampling

A unit is a unique NFC/casefolded source spelling. Pronunciation alternatives are retained as a set. Source words are ordered by their original frequency-list row, skipping duplicates, non-letter-only entries and missing pronunciation entries. The equal-size sample is the first N covered source words (default 2,000), capped at the smaller available sample. The fixed raw-rank subset is also reported independently. Japanese kanji and hiragana spellings are merged by key and pronunciation sets. Matching uses the entire Japanese target index, not a frequency-matched subset.

## Normalization

All modes concatenate space-separated IPA tokens, remove primary/secondary stress and affricate tie bars, and normalize Unicode. Literal mode retains other IPA distinctions. Canonical mode additionally removes combining marks except nasalization, syllabicity and nonsyllabicity, standardizes script-g, uvular nasal and dark l. Relaxed mode additionally maps selected vowel and consonant symbols to approximate shared categories (see RELAXED in code). Long vowels and gemination are retained. These are operational similarity keys, not a validated common phonemic inventory. Removing token boundaries can merge distinct segmentations.

## Outcomes

Primary descriptive outcome: number of word types with at least one target pronunciation key, divided by sampled source word types. Also report unique target keys, mean pronunciation variants and an explicitly arbitrary lexicographically-first-pronunciation sensitivity check. Vowel-segment strata use that same arbitrary first pronunciation; vowel segments are not syllable counts (diphthongs and syllabic consonants complicate this). No statistical hypothesis test is claimed: lexicon coverage, word dependence, differing transcription granularity and exploratory choices invalidate a simple population interpretation.

## Known limitations

Bangla and English frequency coverage is highly unequal; equal covered sample size is not equal frequency rank. Japanese narrow IPA is compared to broad source IPA. Loanwords, proper nouns, letters, dialectal variants, nonstandard readings and homographs remain. More pronunciation alternatives give more opportunities for a hit. Removing diacritics can conflate phonemic distinctions. Some relaxed substitutions are acoustically imperfect; results are sensitive to them. Similarity does not establish borrowing, shared meaning, or ancestry. The frequency lists are corpus-specific and not representative of every speaker.

## Confirmatory follow-up

Pre-register phoneme equivalences and a single primary metric; use independently curated native lexemes, frequency-matched and length-matched samples, comparable dialects and blinded speaker judgments. Report stratified estimates, uncertainty under justified sampling assumptions, and sensitivity to target dictionary size and variants. For distance-based matching use an explicit segment-level phonetic feature metric rather than arbitrary character edit distance. Audit false positives and false negatives before making population claims.

## Experiment 002: overlap-standardized comparison

Use all dictionary-covered source words in the first 50,000 raw corpus ranks, keeping the same target and normalization schemes as the pilot. Compare three nested designs: rank band alone; rank band plus IPA token count and vowel-segment count (primary descriptive design); and those variables plus exact number of listed pronunciation variants. Rank bands have inclusive upper boundaries 100, 500, 1,000, 2,000, 5,000, 10,000, 20,000 and 50,000. Length is measured on the lexicographically first listed IPA transcription for each word, regardless of matching outcome; hits use any listed pronunciation. IPA token and vowel counts are imperfect length proxies, not actual syllable counts.

Within each shared stratum, calculate each language's hit proportion and weight both by the smaller of the two source word counts. Divide the sum of weighted proportions by the sum of the shared weights. Strata with only one language receive zero weight. This direct standardization uses all observations in shared strata instead of randomly discarding excess words. The overlap weight is not a sample size or number of matched pairs. Report unadjusted rates, supported word counts, standardized rates, their difference and ratio (undefined if English has zero hits), and all stratum counts. Each design defines a potentially different overlap population. The variant-count sensitivity analysis does not fix unequal transcription conventions or variant quality.

These are descriptive comparisons of dictionary entries, not population estimates. Rank is corpus-relative, broad/narrow segmentation differs, and matching on the first variant may not reflect the variant responsible for a hit. No significance claim or causal interpretation is justified. Designs and bins were specified before running this follow-up, but the pilot outcomes were already known.

## Experiment 003: dictionary-filtering sensitivity

At the same pinned WikiPron revision, use the upstream phone-inventory-filtered versions of Bengali Dhaka broad, American English broad, Japanese kanji narrow and Japanese hiragana narrow. See [upstream phone inventory documentation](https://github.com/CUNY-CL/wikipron/tree/d282e848a211ea31cfd730f0ced8bc8cdab9e83d/data/phones). The exact file hashes are in filtered-sources.json. Verify that each filtered dictionary is a subset of the corresponding original word-pronunciation pairs after the existing parser's normalization and deduplication.

Reuse Experiment 002's rank-and-length design, all three normalization schemes and fixed top 50,000 raw frequency ranks. Independently substitute the filtered source dictionaries, the filtered Japanese target, or both. A fifth sensitivity scenario removes all pronunciations shorter than two space-delimited IPA tokens from both filtered sources and target, dropping words with no surviving variants. This deliberately excludes some legitimate short words, not just letters or interjections. The token threshold is not an etymological filter or a syllable measure. Recompute strata and weights per scenario; the supported populations can change. Target-only filtering keeps the source cohort and weights fixed.

Report retention counts, target size and all shared stratum aggregates. These comparisons evaluate robustness to the upstream phone whitelist and short-transcription exclusion, not the probability of independent native-word homophony. The upstream filter is not a loanword, proper-name, or lexical-category filter. The sparse English canonical hit counts make ratios unstable; do not interpret extreme ratios as precise population effects. Native-word classification still needs independent lexical metadata and a documented etymological policy.
