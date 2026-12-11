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
