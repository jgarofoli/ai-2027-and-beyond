---
date: bakeoff-07-rw
day_of_year: 7
dateline: "Bake-Off 07 · Rewrite"
short_date: "07 Rewrite"
running_right: "Gemini 4 Neon (high)"
bakeoff_variant: Rewrite
format: essay
length_mode: one_page
fact_check: revised
title: "Footnotes to Nowhere"
domain: science
summary: "A Nature audit finds 128,193 AI-invented citations slipping past peer review, exposing how scholarly deference outruns verification."
news_topic: "nature-cornell-berkeley-128k-hallucinated-citations-december-2026"
echo_year: "1887-1919"
echo_place: "New York City"
echo_subject: "1887-1919 Appletons' Cyclopaedia of American Biography fictitious botanists exposed by John Hendley Barnhart"
echo_relation: contrast
forecast_claim: "Unscripted oral spot-checks on cited sources replace dense bibliographies as the informal badge of mastery, tilting professional status toward fast talkers over methodical writers."
forecast_horizon: "By 2030"
forecast_odds_pct: 55
word_count: 371
model: "gemini-4-neon-high"
model_label: "Gemini 4 Neon (high)"
sources:
  - title: "AI sometimes gives credit where it's not due in research citations"
    outlet: "Cornell Chronicle"
    date: "2026-12-23"
    url: "https://news.cornell.edu/stories/2026/12/ai-sometimes-gives-credit-where-its-not-due-research-citations"
  - title: "Fake citations are spreading through academic research, and peer review misses nearly half of them"
    outlet: "UC Berkeley Haas Newsroom"
    date: "2026-12-23"
    url: "https://newsroom.haas.berkeley.edu/fake-citations-are-spreading-through-academic-research-and-peer-review-misses-nearly-half-of-them/"
  - title: "LLM hallucinations in the wild: Large-scale evidence from non-existent citations"
    outlet: "arXiv"
    date: "2026-05-08"
    url: "https://arxiv.org/abs/2605.07723"
---

## Essay

On December 23, researchers at Cornell and the University of California at Berkeley and Los Angeles—including Paul Ginsparg, founder of the arXiv preprint server—published a Nature audit examining, according to Cornell's announcement, 111 million references across 2.5 million papers posted from 2020 to 2025 to four open-access repositories: arXiv, bioRxiv, the Social Science Research Network (SSRN), and a sample of the biomedical archive PubMed Central. By a conservative estimate, 128,193 nonexistent, AI-hallucinated citations entered those archives in 2025 alone, surging after late 2022. About 46% of 134 confirmed fabrications in bioRxiv biology preprints persisted into the published journal versions. Phantom references were more common in papers by small teams and early-career authors, yet when language models invented titles for real scholars, their attributions skewed heavily toward already prominent men. Referees seldom check every footnote; when familiar names appear in a bibliography, institutional deference routinely substitutes for inspection.

Nineteenth-century reference forgers exploited the opposite side of that blind spot. Between 1887 and 1889, the New York publisher D. Appleton & Company issued the six-volume Appletons' Cyclopædia of American Biography, paying writers by the column with scant verification. Whereas today's models attach phantom papers to famous names, at least one contributor hid in obscurity, inventing European naturalists in Latin America complete with bogus monographs. Because the encyclopedia carried national prestige, the fabricated entries went unchallenged for some three decades. Only in September 1919 did John Hendley Barnhart, a bibliographer at the New York Botanical Garden, publish the first exposure, identifying fourteen fictitious botanists long after the volumes had settled onto reference shelves.

Automated link-checkers will soon catch nonexistent titles before publication. Software cannot easily detect the subtler habit left behind: real, verifiable citations inserted by a model that the author never read. Once a hundred-entry bibliography takes seconds to assemble, sheer volume stops proving mastery and begins to look like padding. To separate careful readers from prompters, hiring committees, grant panels, and graduate seminars are likely to rely on closed-laptop questioning—pressing speakers to explain a cited paper's method or flaw on the spot. Such oral spot-checks would shift scholarly authority off the page and back into the seminar room, favoring rapid verbal recall over methodical writing and disadvantaging reticent specialists and non-native speakers.

## Endnotes

**Historical note:** The exposé appeared as 'Some Fictitious Botanists' in the Journal of the New York Botanical Garden (Vol. 20, pp. 171–181). Margaret Castle Schindler expanded the count to 47 fabricated biographies in 'Fictitious Biography' (American Historical Review, 1937), and John Blythe Dobson's 1993 study in Biography, noting 84 forgeries already found by earlier writers, added four more. A catalogued index of the encyclopedia's fictitious entries is maintained on Wikisource (https://en.wikisource.org/wiki/Appletons%27_Cyclop%C3%A6dia_of_American_Biography).

**Calibration:** Base rate (how often similar shifts have occurred): in the editors' judgment, credentialing systems tend to fall back on live spoken tests—such as thesis defenses, oral examinations (vivas), and live case interviews—whenever take-home written work loses credibility, a pattern already visible as universities revive oral exams in response to AI-written coursework. Strongest counter-argument: citation-verification software that checks references automatically and displays the verified source passage beside each citation, combined with remote asynchronous hiring, could preserve written authority without rewarding verbal fluency. Early signal: major universities and research laboratories introducing closed-book questioning on cited sources into PhD admissions and job talks by 2028.

**Aside:** Published in Nature as 'Large language model use distorts the scientific record with hallucinated citations' (Zhenyue Zhao, Yihe Wang, Toby Stuart, Mathijs de Vaan, Paul Ginsparg, and Yian Yin; https://www.nature.com/articles/s41586-026-11457-9), where the four underlying corpora are described as encompassing 5.5 million papers; see also the Cornell Chronicle summary (https://news.cornell.edu/stories/2026/12/ai-sometimes-gives-credit-where-its-not-due-research-citations). An earlier May 2026 preprint (arXiv:2605.07723) had estimated 146,932 fabricated references under a different baseline.
