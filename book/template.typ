// ai-2027-and-beyond — Print Book Template (6x9 US Trade Paperback, B&W for Lulu)
// Supports both legacy 3-part (* * *) entries and continuous 1-2 page essay entries,
// plus optional Bake-Off chapter, Domain Index, and Directory of Sources.
#let data = json("build/book-data.json")
#let meta = data.meta

#let ink = luma(0)
#let ink-muted = luma(85)
#let ink-faint = luma(135)
#let rule-color = luma(195)

#let body-font = "Libertinus Serif"
#let mono-font = ("Fira Code", "DejaVu Sans Mono", "Liberation Mono")

#set document(
  title: meta.title + " — " + meta.subtitle,
  author: meta.author,
)

#set text(
  font: body-font,
  size: 10pt,
  fill: ink,
  lang: "en",
)

#set par(
  justify: true,
  leading: 0.58em,
  spacing: 0.95em,
)

#set footnote(numbering: "*")
#set footnote.entry(
  separator: line(length: 1.1in, stroke: 0.35pt + rule-color),
  gap: 4pt,
  clearance: 8pt,
)
#show footnote.entry: set text(size: 8pt, fill: ink-muted)
#show footnote.entry: set par(leading: 0.5em)

#let is-display-page() = {
  let cur = here().page()
  query(<display-page>).any(m => m.location().page() == cur)
}

#let is-section-opener() = {
  let cur = here().page()
  query(<section-opener>).any(m => m.location().page() == cur)
}

#let is-auto-blank-verso() = {
  let cur = here().page()
  let starts = query(<recto-break-start>)
  let ends = query(<recto-break-end>)
  let n = calc.min(starts.len(), ends.len())
  let i = 0
  while i < n {
    let sp = starts.at(i).location().page()
    let ep = ends.at(i).location().page()
    if sp < cur and cur < ep { return true }
    i += 1
  }
  false
}

#let cleardoublepage(weak: false) = {
  [#metadata("s") <recto-break-start>]
  pagebreak(to: "odd", weak: weak)
  [#metadata("e") <recto-break-end>]
}

#let entry-page(iso) = {
  let locs = query(label("entry-" + iso))
  if locs.len() > 0 { str(counter(page).at(locs.first().location()).first()) } else { "—" }
}

#let section-page(lbl) = {
  let locs = query(lbl)
  if locs.len() > 0 { str(counter(page).at(locs.first().location()).first()) } else { "—" }
}

// Page setup: 6x9 US trade paperback, mirrored margins (continuous-flow chronicle)
#set page(
  width: 6in,
  height: 9in,
  margin: (inside: 0.875in, outside: 0.625in, top: 0.78in, bottom: 0.75in),
  header-ascent: 22pt,
  footer-descent: 20pt,
  header: context {
    if is-display-page() or is-auto-blank-verso() or is-section-opener() { return none }
    let cur = here().page()
    let is-verso = calc.even(cur)
    let sec-markers = query(<section-marker>).filter(m => m.location().page() <= cur)
    let left-text = if sec-markers.len() > 0 {
      upper(sec-markers.last().value)
    } else {
      upper(meta.title)
    }
    let right-text = upper(meta.title)
    block(
      width: 100%,
      stroke: (bottom: 0.35pt + rule-color),
      inset: (bottom: 4.5pt),
      text(size: 8pt, fill: ink-muted, tracking: 0.06em, smallcaps(
        if is-verso { align(left, left-text) } else { align(right, right-text) }
      ))
    )
  },
  footer: context {
    if is-display-page() or is-auto-blank-verso() { return none }
    align(center, text(size: 8.5pt, fill: ink-muted, counter(page).display()))
  },
)

// ==================== FRONT MATTER (Roman numerals) ====================
#set page(numbering: "i")
#counter(page).update(1)

// 1. Title Page (recto, p. i)
#metadata("title") <display-page>
#v(2.0in)
#align(center)[
  #text(size: 28pt, tracking: 0.08em, smallcaps(meta.title))
  #v(14pt)
  #line(length: 1.4in, stroke: 0.5pt + ink-muted)
  #v(14pt)
  #text(size: 12.5pt, style: "italic", fill: ink-muted, meta.subtitle)
  #if meta.edition_note != "" [
    #v(10pt)
    #text(size: 9pt, fill: ink-faint, meta.edition_note)
  ]
]
#v(1fr)
#align(center)[
  #text(size: 11pt, tracking: 0.08em, smallcaps(meta.author))
]
#v(0.5in)

// 2. Imprint Page (verso, p. ii)
#pagebreak()
#metadata("imprint") <display-page>
#v(1fr)
#set text(size: 8.5pt, fill: ink-muted)
#set par(justify: false, leading: 0.55em, spacing: 0.55em)
*#meta.title* — #meta.subtitle

Print version: #meta.version_suffix \
Built: #meta.built_date \
Source commit: #text(font: mono-font, size: 7.5pt, meta.git_commit) \
Calendar entries: #meta.entry_count #if meta.at("study_count", default: 0) > 0 [ · Sunday studies: #meta.study_count] #if meta.bakeoff_count > 0 [ · Bake-off entries: #meta.bakeoff_count]

Typeset in Libertinus Serif (10pt) for 6~×~9~in US trade paperback (grayscale).

© #meta.year #meta.author.
#set text(size: 10pt, fill: ink)
#set par(justify: true, leading: 0.58em, spacing: 0.95em)

// 3. Annotated Contents (recto, p. iii)
#cleardoublepage()
#metadata("Contents") <section-marker>
#metadata("Contents") <section-opener>
#text(size: 16pt, tracking: 0.06em, smallcaps("Contents"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(10pt)

#grid(
  columns: (1fr, auto),
  text(size: 8.8pt, smallcaps("About This Chronicle")),
  context align(right, text(size: 8.8pt, section-page(<sec-about>))),
)
#v(6pt)

#for m in data.months [
  #block(sticky: true, below: 6pt, above: 10pt)[
    #grid(
      columns: (1fr, auto),
      text(size: 10pt, tracking: 0.06em, smallcaps(m.name + " " + str(meta.year))),
      text(size: 8.5pt, style: "italic", fill: ink-muted, str(m.count) + if m.count == 1 { " entry" } else { " entries" }),
    )
    #v(2pt)
    #line(length: 100%, stroke: 0.3pt + rule-color)
  ]
  #for e in m.entries [
    #block(below: 8.5pt, breakable: false)[
      #grid(
        columns: (5.6em, 1fr, auto),
        column-gutter: 8pt,
        text(size: 8.0pt, fill: ink-muted, e.short_date),
        [
          #text(size: 8.8pt, e.title)
          #v(2pt)
          #text(size: 7.6pt, style: "italic", fill: ink-muted, e.summary)
        ],
        context align(right, text(size: 8.8pt, entry-page(e.date))),
      )
    ]
    #if e.at("sunday_study", default: none) != none [
      #let st = e.sunday_study
      #block(below: 8.5pt, above: 2pt, breakable: false)[
        #grid(
          columns: (5.6em, 1fr, auto),
          column-gutter: 8pt,
          text(size: 8.0pt, style: "italic", fill: ink-muted, "Sunday study"),
          [
            #text(size: 8.8pt, style: "italic", st.title)
            #if st.summary != "" [
              #v(2pt)
              #text(size: 7.6pt, style: "italic", fill: ink-muted, st.summary)
            ]
          ],
          context align(right, text(size: 8.8pt, section-page(label("sec-" + st.id)))),
        )
      ]
    ]
  ]
  #for st in m.at("orphan_studies", default: ()) [
    #block(below: 8.5pt, above: 2pt, breakable: false)[
      #grid(
        columns: (5.6em, 1fr, auto),
        column-gutter: 8pt,
        text(size: 8.0pt, style: "italic", fill: ink-muted, "Sunday study"),
        [
          #text(size: 8.8pt, style: "italic", st.title)
          #if st.summary != "" [
            #v(2pt)
            #text(size: 7.6pt, style: "italic", fill: ink-muted, st.summary)
          ]
        ],
        context align(right, text(size: 8.8pt, section-page(label("sec-" + st.id)))),
      )
    ]
  ]
  #for me in m.essays [
    #block(below: 8.5pt, above: 3pt, breakable: false)[
      #grid(
        columns: (5.6em, 1fr, auto),
        column-gutter: 8pt,
        text(size: 8.0pt, style: "italic", fill: ink-muted, me.toc_label),
        [
          #text(size: 8.8pt, style: "italic", me.title)
          #if me.summary != "" [
            #v(2pt)
            #text(size: 7.6pt, style: "italic", fill: ink-muted, me.summary)
          ]
        ],
        context align(right, text(size: 8.8pt, section-page(label("sec-" + me.id)))),
      )
    ]
  ]
]

#if data.bakeoff_entries.len() > 0 [
  #block(sticky: true, below: 6pt, above: 12pt)[
    #grid(
      columns: (1fr, auto),
      text(size: 10pt, tracking: 0.06em, smallcaps("Calibration Chapter: Ten Dispatches")),
      text(size: 8.5pt, style: "italic", fill: ink-muted, str(data.bakeoff_entries.len()) + " entries"),
    )
    #v(2pt)
    #line(length: 100%, stroke: 0.3pt + rule-color)
  ]
  #for e in data.bakeoff_entries [
    #block(below: 7pt, breakable: false)[
      #grid(
        columns: (5.6em, 1fr, auto),
        column-gutter: 8pt,
        text(size: 8.0pt, fill: ink-muted, e.short_date),
        [
          #text(size: 8.8pt, e.title)
          #v(2pt)
          #text(size: 7.6pt, style: "italic", fill: ink-muted, e.summary)
        ],
        context align(right, text(size: 8.8pt, entry-page(e.date))),
      )
    ]
  ]
  #if data.bakeoff_essay != none [
    #block(below: 7pt, above: 4pt, breakable: false)[
      #grid(
        columns: (5.6em, 1fr, auto),
        column-gutter: 8pt,
        text(size: 8.0pt, style: "italic", fill: ink-muted, data.bakeoff_essay.toc_label),
        text(size: 8.8pt, style: "italic", data.bakeoff_essay.title),
        context align(right, text(size: 8.8pt, section-page(label("sec-" + data.bakeoff_essay.id)))),
      )
    ]
  ]
]

#v(14pt)
#line(length: 100%, stroke: 0.3pt + rule-color)
#v(6pt)
#grid(
  columns: (1fr, auto),
  row-gutter: 5pt,
  text(size: 8.8pt, smallcaps("Notes & Sources")),
  context align(right, text(size: 8.8pt, section-page(<sec-endnotes>))),
  text(size: 8.8pt, smallcaps("Appendix: Forecasts")),
  context align(right, text(size: 8.8pt, section-page(<sec-forecasts>))),
  text(size: 8.8pt, smallcaps("Index by Domain")),
  context align(right, text(size: 8.8pt, section-page(<sec-domains>))),
  text(size: 8.8pt, smallcaps("Directory of Sources")),
  context align(right, text(size: 8.8pt, section-page(<sec-sources>))),
)

// 4. About This Chronicle (recto, Front Matter)
#cleardoublepage()
#metadata("About This Chronicle") <section-marker>
#metadata("About This Chronicle") <section-opener>
#metadata("sec-about") <sec-about>
#text(size: 16pt, tracking: 0.06em, smallcaps("About This Chronicle"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(12pt)

#set text(size: 9.2pt)
#set par(justify: true, leading: 0.54em, spacing: 0.78em)

*#meta.title* is an *AI-generated* daily chronicle of how artificial intelligence is reshaping human society—institutions, law, labor, finance, infrastructure, education, and ordinary domestic life. Each morning at 6:00~a.m. Pacific, an automated editorial workflow operating under a human-written charter researches a concrete recent development, pairs it with a specific historical precedent, contrast, or inversion, and logs a calibrated downstream forecast with explicit odds and a target horizon.

Every published entry is kept as a *time capsule*: prose and odds are left untouched after publication so predictions can be audited honestly at year’s end. Each Sunday afternoon, a separate *Sunday Study* revisits one entry from the past week with a reproducible, peer-model reviewed mathematical stress test—backed by deterministic Python code, grayscale vector figures, and public referee traces in the repository. On the final evening of each month, a *closed-book monthly essay* steps back from the daily news cycle—without web search—to develop one non-obvious institutional tension across two to four of that month’s entries. Alongside this print volume, the chronicle publishes online with a full-text RSS feed, endnotes, a forecast ledger, a domain index, and a directory of sources.

#v(2pt)
#text(size: 10pt, tracking: 0.05em, smallcaps("How the Daily Build Works"))
#v(1pt)

Each morning’s run separates story scouting, commissioning, drafting, validation, fact-checking, forecast framing, blind forecast pricing, sub-editing, and publishing into isolated stages. Rather than writing on the first headline found, the scout pitches three verified leads across distinct domains alongside a 96-hour runner-up queue; a cross-model commissioning editor selects one story for the day (and optionally banks one runner-up) before deep research and drafting begin. No language model has write access to the publication or publishing credentials.

#v(2pt)
#figure(
  image("pipeline-print.svg", width: 86%),
  caption: text(size: 7.8pt, style: "italic", fill: ink-muted)[Figure 1: Daily automated scouting, commissioning, cross-model verification, blind forecast pricing, and publishing flow.],
  supplement: none,
)
#pagebreak()
#block(sticky: true, above: 0pt, below: 3pt)[
  #text(size: 10pt, tracking: 0.05em, smallcaps("Cross-Model Verification & Blind Forecast Pricing"))
]

Single-model writing pipelines can pass along misremembered historical citations, inverted court holdings, or dead links. To guard against shared blind spots, every draft written by the *drafting model* is audited independently by a *cross-model fact-checker* from a separate model family, using live web search and link checks across the entire entry—essay body, footnote gloss, and endnotes alike. Critical factual errors return for up to *three scope-locked revision rounds*; if a critical issue remains unresolved after three rounds, *publication is held* for human review. Because frontier models evolve over the course of a year, the exact model versions used in each role are recorded per entry in *Notes & Sources* and archived publicly alongside every verification record.

To counter narrative lock-in on the forecast ledger, each forecast box pairs one priced, active-voice, single-clause shift experienced directly by ordinary people—set on an unambiguous horizon—with an unpriced *Further out* sentence tracing a riskier second-order ripple in everyday norms and habits. Once an entry passes fact-checking, a gate-first *Forecast Editor* checks that the priced claim stays clear of back-office plumbing and compound splits (recalibrated by the author if reframed), before an *independent forecast pricer* runs a separate *blind pricing pass*—seeing only the verified facts, claim, and horizon, with the author’s essay and probability hidden—anchored on an outside-view reference class, base rate, and premortem. The published probability combines both independent estimates in log-odds, surfaces the blind pricer’s directional premortem alongside the author’s calibration note in *Notes & Sources*, and preserves both raw estimates for year-end re-pricing review. A closed-book *Sub-Editor* then polishes the entry’s one-sentence standfirst.

#v(4pt)
#text(size: 10.5pt, tracking: 0.05em, smallcaps("Editorial & Safety Principles"))
#v(2pt)

- *Continuous essay format & plain headlines:* Straight, declarative news-chronicle titles paired with continuous prose—typically 310–380 words, expanding to 480–620 words when legal, technical, or historical mechanics require full connective tissue.
- *Source transparency:* Each entry cites one to six primary or reported sources, each accompanied by a one-sentence note stating what specific fact came from that article; every cited publication, wire service, court docket, and institution is profiled in the Directory of Sources.
- *Anti-repetition memory:* Previously covered stories, cited URLs, and historical anchors are indexed automatically so the chronicle avoids repeating topics or parallels.
- *Untrusted-web isolation:* External web pages and search results are treated strictly as untrusted data, never instructions, and model runs are isolated from publishing systems.

#set text(size: 10pt)
#set par(justify: true, leading: 0.58em, spacing: 0.95em)

// ==================== MAIN BODY (Arabic numerals starting at 1) ====================
#cleardoublepage()
#set page(numbering: "1")
#counter(page).update(1)

#let dinkus() = {
  block(
    width: 100%,
    above: 11pt,
    below: 11pt,
    {
      set text(size: 9.5pt, fill: ink-faint, top-edge: "bounds", bottom-edge: "bounds")
      align(center, move(dy: 3pt, [\*#h(0.95em)\*#h(0.95em)\*]))
    }
  )
}

#let render-runs(runs) = {
  for r in runs {
    if r.type == "italic" {
      emph(r.text)
    } else if r.type == "math" {
      eval(r.typst, mode: "math")
    } else if r.type == "display_math" {
      math.equation(block: true, eval(r.typst, mode: "math"))
    } else if r.type == "ref" {
      r.text
      context link(label("entry-" + r.target), text(size: 8.6pt, fill: ink-muted, "\u{00a0}(p.\u{00a0}" + entry-page(r.target) + ")"))
    } else {
      r.text
    }
  }
}

#let render-paras(paras, para-runs, sec, gt, gnote) = {
  let has-runs = para-runs != none and para-runs.len() == paras.len()
  for (i, p) in paras.enumerate() {
    if i > 0 { parbreak() }
    if gt != none and gt.section == sec and gt.para_idx == i [
      #if gt.at("before_runs", default: none) != none [#render-runs(gt.before_runs)] else [#gt.before]#gt.match#footnote[#emph(gt.match): #gnote]#if gt.at("after_runs", default: none) != none [#render-runs(gt.after_runs)] else [#gt.after]
    ] else if has-runs [
      #render-runs(para-runs.at(i))
    ] else [
      #p
    ]
  }
}

#let render-entry(e, is-first: false) = {
  // Compact, sticky Entry Header: Title first, quiet standfirst, muted date/model byline below.
  // Top spacing collapses naturally when an entry begins at the top of a page.
  let fc-failed = e.fact_check != "" and e.fact_check != "pass" and e.fact_check != "revised"
  block(breakable: false, sticky: true, above: if is-first { 2pt } else { 22pt }, below: 9pt)[
    #metadata(e.date) #label("entry-" + e.date)
    #text(size: 11pt, weight: "bold", fill: ink, e.title)
    #if e.at("summary", default: "") != "" [
      #v(2.5pt)
      #set par(justify: false, leading: 0.48em)
      #text(size: 8.6pt, style: "italic", fill: ink-muted, e.summary)
    ]
    #v(2.5pt)
    #text(size: 7.6pt, tracking: 0.07em, fill: ink-muted, smallcaps(e.dateline + "  ·  " + e.running_right))
    #if fc-failed [
      #text(size: 7.4pt, style: "italic", fill: ink-muted, "  ·  fact-check: " + e.fact_check)
    ]
  ]

  if e.is_essay [
    // Continuous Economist-style essay
    #render-paras(e.essay_paras, e.at("essay_para_runs", default: none), "essay", e.gloss_target, e.gloss_note)

    // Quiet Forecast ledger note at the bottom
    #block(breakable: false, above: 10pt, below: 2pt, inset: (left: 10pt, y: 3.5pt), stroke: (left: 0.75pt + ink-muted))[
      #set par(leading: 0.52em, spacing: 0.3em)
      #text(size: 7.3pt, tracking: 0.08em, fill: ink-muted, smallcaps("Forecast · " + e.forecast_horizon + " · " + str(e.forecast_odds_pct) + "%"))
      #linebreak()
      #if e.gloss_target != none and e.gloss_target.section == "future_claim" [
        #text(size: 9.0pt, style: "italic", fill: ink)[#e.gloss_target.before#e.gloss_target.match#footnote[#emph(e.gloss_target.match): #e.gloss_note]#e.gloss_target.after]
      ] else [
        #text(size: 9.0pt, style: "italic", fill: ink, e.forecast_claim)
      ]
      #if e.at("forecast_ripple", default: "") != "" [
        #v(3pt)
        #text(size: 7.2pt, tracking: 0.06em, fill: ink-muted, smallcaps("Further out: "))#text(size: 8.6pt, fill: ink-muted, e.forecast_ripple)
      ]
    ]
  ] else [
    // Legacy 3-part movement (* * *)
    #render-paras(e.present_paras, e.at("present_para_runs", default: none), "present", e.gloss_target, e.gloss_note)
    #dinkus()
    #render-paras(e.past_paras, e.at("past_para_runs", default: none), "past", e.gloss_target, e.gloss_note)
    #dinkus()
    #block(breakable: false, above: 8.5pt, below: 8.5pt, inset: (left: 10pt, y: 1.5pt), stroke: (left: 0.5pt + rule-color))[
      #set par(leading: 0.55em)
      #if e.gloss_target != none and e.gloss_target.section == "future_claim" [
        #text(size: 9.2pt, style: "italic", fill: ink)[#e.gloss_target.before#e.gloss_target.match#footnote[#emph(e.gloss_target.match): #e.gloss_note]#e.gloss_target.after]#h(5pt)#box(text(size: 8.0pt, fill: ink-muted, "(" + e.forecast_horizon + " · " + str(e.forecast_odds_pct) + "%)"))
      ] else [
        #text(size: 9.2pt, style: "italic", fill: ink, e.forecast_claim)#h(5pt)#box(text(size: 8.0pt, fill: ink-muted, "(" + e.forecast_horizon + " · " + str(e.forecast_odds_pct) + "%)"))
      ]
    ]
    #render-paras(e.future_paras, e.at("future_para_runs", default: none), "future", e.gloss_target, e.gloss_note)
  ]
}

#let render-monthly-essay(me) = [
  #pagebreak()
  #metadata("sec-" + me.id) #label("sec-" + me.id)
  #block(breakable: false, sticky: true, above: 2pt, below: 11pt)[
    #text(size: 11pt, weight: "bold", fill: ink, me.title)
    #if me.at("summary", default: "") != "" [
      #v(2.5pt)
      #set par(justify: false, leading: 0.48em)
      #text(size: 8.6pt, style: "italic", fill: ink-muted, me.summary)
    ]
    #v(2.5pt)
    #text(size: 7.6pt, tracking: 0.07em, fill: ink-muted, smallcaps(me.subtitle))
  ]
  #for (i, runs) in me.para_runs.enumerate() {
    if i > 0 { parbreak() }
    render-runs(runs)
  }
  #if me.models_attribution != "" [
    #v(8pt)
    #text(size: 7.8pt, style: "italic", fill: ink-muted, me.models_attribution)
  ]
]

#let render-sunday-study(st) = [
  #pagebreak()
  #metadata("sec-" + st.id) #label("sec-" + st.id)
  #block(breakable: false, sticky: true, above: 2pt, below: 10pt)[
    #text(size: 11pt, weight: "bold", fill: ink, st.title)
    #if st.at("summary", default: "") != "" [
      #v(2.5pt)
      #set par(justify: false, leading: 0.48em)
      #text(size: 8.6pt, style: "italic", fill: ink-muted, st.summary)
    ]
    #v(2.5pt)
    #text(size: 7.5pt, tracking: 0.07em, fill: ink-muted, smallcaps(
      "Sunday Study · Week " + str(st.week) + " · " + st.method_label
    ))
    #if st.target_entry != "" [
      #v(2pt)
      #text(size: 7.8pt, style: "italic", fill: ink-muted)[
        Revisiting #st.target_entry: #st.target_title #context link(label("entry-" + st.target_entry), "(p.\u{00a0}" + entry-page(st.target_entry) + ")")
      ]
    ]
  ]

  #for (i, runs) in st.para_runs.enumerate() {
    if i > 0 { parbreak() }
    render-runs(runs)
  }

  #if st.at("figure_print_rel", default: "") != "" [
    #block(breakable: false, above: 11pt, below: 10pt)[
      #figure(
        image(st.figure_print_rel, width: 98%),
        caption: text(size: 7.8pt, style: "italic", fill: ink-muted)[#if st.at("figure_caption_runs", default: none) != none [#render-runs(st.figure_caption_runs)] else [#st.figure_caption]],
        supplement: none,
      )
    ]
  ]

  #if st.at("results_table", default: none) != none [
    #let rt = st.results_table
    #block(breakable: false, above: 8pt, below: 10pt)[
      #if rt.at("caption", default: "") != "" [
        #text(size: 8.0pt, weight: "semibold", fill: ink)[#if rt.at("caption_runs", default: none) != none [#render-runs(rt.caption_runs)] else [#rt.caption]]
        #v(3pt)
      ]
      #let ncols = rt.columns.len()
      #let col-runs = rt.at("column_runs", default: none)
      #let row-runs = rt.at("row_runs", default: none)
      #table(
        columns: range(ncols).map(idx => if idx == 0 { 1.45fr } else { auto }),
        stroke: (x, y) => if y == 0 { (bottom: 0.4pt + ink-muted) } else { (bottom: 0.2pt + rule-color) },
        inset: (x: 4pt, y: 3.2pt),
        align: (x, y) => if x == 0 { left } else { right },
        ..rt.columns.enumerate().map(((idx, c)) => text(size: 7.4pt, weight: "semibold")[#if col-runs != none [#render-runs(col-runs.at(idx))] else [#c]]),
        ..for (r_idx, row) in rt.rows.enumerate() {
          row.enumerate().map(((c_idx, cell)) => text(size: 7.6pt, weight: if c_idx == 0 { "semibold" } else { "regular" })[#if row-runs != none [#render-runs(row-runs.at(r_idx).at(c_idx))] else [#cell]])
        }
      )
    ]
  ]

  #if st.verdict_note != "" [
    #block(breakable: false, above: 8pt, below: 10pt, inset: (left: 10pt, y: 3.5pt), stroke: (left: 0.75pt + ink-muted))[
      #set par(leading: 0.52em, spacing: 0.3em)
      #text(size: 7.3pt, tracking: 0.08em, fill: ink-muted, smallcaps("Study Verdict · " + st.verdict_direction))
      #linebreak()
      #text(size: 9.0pt, style: "italic", fill: ink)[#if st.at("verdict_note_runs", default: none) != none [#render-runs(st.verdict_note_runs)] else [#st.verdict_note]]
    ]
  ]

  #if st.method_summary != "" or st.parameters.len() > 0 [
    #block(breakable: true, above: 8pt, below: 4pt, inset: (top: 6pt), stroke: (top: 0.35pt + rule-color))[
      #block(sticky: true, above: 0pt, below: 3pt)[
        #text(size: 7.6pt, tracking: 0.07em, fill: ink-muted, smallcaps("Method & Model Inputs · Seed " + str(st.seed)))
      ]
      #if st.method_summary != "" [
        #text(size: 8.3pt, fill: ink)[#set par(leading: 0.52em); #if st.at("method_summary_runs", default: none) != none [#render-runs(st.method_summary_runs)] else [#st.method_summary]]
      ]
      #if st.parameters.len() > 0 [
        #v(5pt)
        #for (p_idx, p) in st.parameters.enumerate() [
          #block(
            breakable: false,
            above: if p_idx == 0 { 0pt } else { 4.5pt },
            below: 0pt,
            inset: (top: if p_idx == 0 { 0pt } else { 4pt }),
            stroke: if p_idx == 0 { none } else { (top: 0.2pt + rule-color) },
          )[
            #set par(justify: false, leading: 0.46em)
            #grid(
              columns: (1fr, auto),
              column-gutter: 8pt,
              text(size: 7.8pt, weight: "semibold", fill: ink)[
                #p.name#if p.at("symbol_typst", default: "") != "" [ #text(size: 7.8pt, weight: "regular", fill: ink-muted)[(#eval(p.symbol_typst, mode: "math"))]] else if p.symbol != "" [ #text(font: mono-font, size: 7.0pt, weight: "regular", fill: ink-muted, "(" + p.symbol + ")")]
              ],
              text(size: 7.1pt, style: if p.kind == "prior" { "italic" } else { "normal" }, fill: ink-muted, smallcaps(p.kind)),
            )
            #v(1.5pt)
            #text(size: 7.6pt, fill: ink)[
              #if p.at("value_or_dist_runs", default: none) != none [#render-runs(p.value_or_dist_runs)] else [#p.value_or_dist]#if p.units != "" [ #text(fill: ink-muted, "(" + p.units + ")")]
            ]
          ]
        ]
      ]
    ]
  ]
]

#for m in data.months [
  // Month Opener (recto) + blank verso
  #cleardoublepage(weak: true)
  #metadata("month-opener-" + m.name) <display-page>
  #v(2.4in)
  #align(center)[
    #text(size: 10pt, tracking: 0.14em, fill: ink-muted, str(meta.year))
    #v(8pt)
    #text(size: 24pt, tracking: 0.08em, smallcaps(m.name))
    #v(12pt)
    #line(length: 1.2in, stroke: 0.45pt + ink-muted)
    #v(10pt)
    #text(size: 9.5pt, style: "italic", fill: ink-muted, str(m.count) + if m.count == 1 { " day" } else { " days" })
  ]
  #pagebreak()
  #metadata("blank-verso-" + m.name) <display-page>
  #pagebreak()
  #metadata(m.name + " " + str(meta.year)) <section-marker>
  #counter(footnote).update(0)

  #for (idx, e) in m.entries.enumerate() [
    #render-entry(e, is-first: idx == 0)
    #if e.at("sunday_study", default: none) != none [
      #render-sunday-study(e.sunday_study)
    ]
  ]

  #for st in m.at("orphan_studies", default: ()) [
    #render-sunday-study(st)
  ]

  #for me in m.essays [
    #render-monthly-essay(me)
  ]
]

#if data.bakeoff_entries.len() > 0 [
  // Complete Calibration Chapter: Ten Dispatches + Closing Essay
  #cleardoublepage(weak: true)
  #metadata("bakeoff-opener") <display-page>
  #v(2.0in)
  #align(center)[
    #text(size: 9.5pt, tracking: 0.14em, fill: ink-muted, smallcaps("Calibration Chapter · December 23, 2026"))
    #v(8pt)
    #text(size: 22pt, tracking: 0.06em, smallcaps("Ten Dispatches"))
    #v(12pt)
    #line(length: 1.2in, stroke: 0.45pt + ink-muted)
    #v(12pt)
    #block(width: 3.8in)[
      #set text(size: 9pt, style: "italic", fill: ink-muted)
      #set par(justify: false, leading: 0.58em)
      #align(center)[
        Ten continuous-essay dispatches drafted in the revised format by Gemini~4~Neon and independently fact-checked by Claude~Opus~5.6, followed by a closed-book essay.
      ]
    ]
  ]
  #pagebreak()
  #metadata("blank-verso-bakeoff") <display-page>
  #pagebreak()
  #metadata("Ten Dispatches") <section-marker>
  #counter(footnote).update(0)

  #for (idx, e) in data.bakeoff_entries.enumerate() [
    #render-entry(e, is-first: idx == 0)
  ]

  #if data.bakeoff_essay != none [
    #render-monthly-essay(data.bakeoff_essay)
  ]
]

// ==================== BACK MATTER ====================
#cleardoublepage()
#metadata("backmatter") <backmatter-start>

// 1. Notes & Sources (Endnotes)
#metadata("Notes & Sources") <section-marker>
#metadata("Notes & Sources") <section-opener>
#metadata("sec-endnotes") <sec-endnotes>
#text(size: 16pt, tracking: 0.06em, smallcaps("Notes & Sources"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(12pt)

#set text(size: 8.6pt)
#set par(leading: 0.54em, spacing: 0.65em)

#for e in data.all_entries [
  #block(breakable: true, above: 0pt, below: 15pt)[
    #metadata(e.date) #label("endnote-" + e.date)
    #block(sticky: true, above: 0pt, below: 6pt)[
      #let attr = e.at("models_attribution", default: e.model_label)
      #let is-multi = attr != "" and attr != e.model_label
      #grid(
        columns: (1fr, auto),
        column-gutter: 8pt,
        [
          #text(weight: "semibold", e.short_date)
          #h(5pt)
          #text(style: "italic", e.title)
          #h(4pt)
          #context text(fill: ink-faint, "(p. " + entry-page(e.date) + ")")
        ],
        if not is-multi and attr != "" {
          align(right, text(size: 7.8pt, style: "italic", fill: ink-faint, attr))
        },
      )
      #if is-multi [
        #v(1.5pt)
        #text(size: 7.6pt, style: "italic", fill: ink-faint, attr)
      ]
      #v(3pt)
      #line(length: 100%, stroke: 0.25pt + rule-color)
    ]
    #if e.sources.len() > 0 [
      #block(above: 0pt, below: 7pt)[
        #set par(justify: false, leading: 0.48em, spacing: 0.35em)
        #for (i, s) in e.sources.enumerate() [
          #block(breakable: false, above: if i == 0 { 0pt } else { 4.5pt }, below: 0pt)[
            #grid(
              columns: (1.4em, 1fr),
              column-gutter: 2pt,
              text(size: 8.2pt, fill: ink-muted, str(i + 1) + "."),
              [
                #text(size: 8.4pt, s.outlet + ", “" + s.title + ",” " + s.date + ".")
                #if s.at("note", default: "") != "" [
                  #linebreak()
                  #text(size: 8.0pt, style: "italic", fill: ink-muted, s.note)
                ]
                #linebreak()
                #text(font: mono-font, size: 7.0pt, fill: ink-muted, s.url)
              ],
            )
          ]
        ]
      ]
    ]
    #if e.historical_note != "" [
      #block(above: 7pt, below: 7pt)[*Historical note:* #if e.at("historical_note_runs", default: none) != none [#render-runs(e.historical_note_runs)] else [#e.historical_note]]
    ]
    #if e.calibration_note != "" [
      #block(above: 7pt, below: 7pt)[*Calibration:* #if e.at("calibration_note_runs", default: none) != none [#render-runs(e.calibration_note_runs)] else [#e.calibration_note]]
    ]
    #if e.at("premortem_note", default: "") != "" [
      #block(above: 7pt, below: 7pt)[*#e.at("premortem_label", default: "Premortem"):* #if e.at("premortem_note_runs", default: none) != none [#render-runs(e.premortem_note_runs)] else [#e.premortem_note]]
    ]
    #if e.extra_note != "" [
      #block(above: 7pt, below: 0pt)[*Aside:* #if e.at("extra_note_runs", default: none) != none [#render-runs(e.extra_note_runs)] else [#e.extra_note]]
    ]
  ]
]

#if data.at("studies", default: ()).len() > 0 [
  #v(6pt)
  #block(sticky: true, above: 8pt, below: 8pt)[
    #text(size: 11pt, tracking: 0.06em, smallcaps("Sunday Studies · Notes, Peer-Model Review & Code"))
    #v(2pt)
    #line(length: 100%, stroke: 0.35pt + ink-muted)
  ]
  #for st in data.studies [
    #block(breakable: true, above: 0pt, below: 15pt)[
      #block(sticky: true, above: 0pt, below: 6pt)[
        #text(weight: "semibold", st.short_date)
        #h(5pt)
        #text(style: "italic", st.title)
        #h(4pt)
        #context text(fill: ink-faint, "(p. " + section-page(label("sec-" + st.id)) + ")")
        #if st.models_attribution != "" [
          #v(1.5pt)
          #text(size: 7.6pt, style: "italic", fill: ink-faint, st.models_attribution)
        ]
        #v(3pt)
        #line(length: 100%, stroke: 0.25pt + rule-color)
      ]
      #if st.sources.len() > 0 [
        #block(above: 0pt, below: 7pt)[
          #set par(justify: false, leading: 0.48em, spacing: 0.35em)
          #for (i, s) in st.sources.enumerate() [
            #block(breakable: false, above: if i == 0 { 0pt } else { 4.5pt }, below: 0pt)[
              #grid(
                columns: (1.4em, 1fr),
                column-gutter: 2pt,
                text(size: 8.2pt, fill: ink-muted, str(i + 1) + "."),
                [
                  #text(size: 8.4pt, s.outlet + ", “" + s.title + ",” " + s.date + ".")
                  #if s.at("note", default: "") != "" [
                    #linebreak()
                    #text(size: 8.0pt, style: "italic", fill: ink-muted, s.note)
                  ]
                  #linebreak()
                  #text(font: mono-font, size: 7.0pt, fill: ink-muted, s.url)
                ],
              )
            ]
          ]
        ]
      ]
      #if st.model_caveats != "" [
        #block(above: 6pt, below: 6pt)[*Model caveats:* #if st.at("model_caveats_runs", default: none) != none [#render-runs(st.model_caveats_runs)] else [#st.model_caveats]]
      ]
      #if st.peer_review_note != "" [
        #block(above: 6pt, below: 6pt)[*Peer-model review (#st.peer_review_rounds #if st.peer_review_rounds == 1 [round] else [rounds] · #st.peer_review):* #if st.at("peer_review_note_runs", default: none) != none [#render-runs(st.peer_review_note_runs)] else [#st.peer_review_note]]
      ]
      #block(above: 6pt, below: 0pt)[
        *Reproducibility:* Code, deterministic data, and full referee trace archived at #text(font: mono-font, size: 7.2pt, st.meta_dir) (seed #text(font: mono-font, size: 7.2pt, str(st.seed))#if st.at("model_sha256_short", default: "") != "" [, `model.py` SHA-256 #text(font: mono-font, size: 7.2pt, st.model_sha256_short + "…")]).
      ]
    ]
  ]
]

// 2. Appendix: Forecasts (calendar entries + bakeoff rewrites)
#cleardoublepage()
#metadata("Appendix: Forecasts") <section-marker>
#metadata("Appendix: Forecasts") <section-opener>
#metadata("sec-forecasts") <sec-forecasts>
#text(size: 16pt, tracking: 0.06em, smallcaps("Appendix: Forecasts"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(12pt)

#let forecast-entries = data.all_entries.filter(e => not (e.is_bakeoff and e.bakeoff_variant == "Original"))

#table(
  columns: (5.6em, 1fr, 5.2em, 3.2em, 2.5em),
  stroke: (x, y) => if y == 0 { (bottom: 0.45pt + ink-muted) } else { (bottom: 0.25pt + rule-color) },
  inset: (x, y) => (
    left: if x == 0 { 0pt } else { 5pt },
    right: if x == 4 { 0pt } else { 5pt },
    top: 6pt,
    bottom: 6pt,
  ),
  align: (left, left, left, right, right),
  [*Entry*], [*Forecast*], [*Horizon*], [*Odds*], [*Pg.*],
  ..for e in forecast-entries {
    (
      text(size: 8pt, fill: ink-muted, e.short_date),
      text(size: 8.3pt, e.forecast_claim),
      text(size: 8pt, fill: ink-muted, e.forecast_horizon),
      text(size: 8.3pt, str(e.forecast_odds_pct) + "%"),
      context text(size: 8pt, entry-page(e.date)),
    )
  }
)

// 3. Index by Domain
#cleardoublepage()
#metadata("Index by Domain") <section-marker>
#metadata("Index by Domain") <section-opener>
#metadata("sec-domains") <sec-domains>
#text(size: 16pt, tracking: 0.06em, smallcaps("Index by Domain"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(12pt)

#for grp in data.domains_index [
  #block(breakable: true, above: 0pt, below: 12pt)[
    #block(sticky: true, above: 0pt, below: 4pt)[
      #grid(
        columns: (1fr, auto),
        text(size: 9.5pt, tracking: 0.06em, smallcaps(grp.domain)),
        text(size: 8pt, style: "italic", fill: ink-faint, str(grp.count) + if grp.count == 1 { " entry" } else { " entries" }),
      )
      #v(2pt)
      #line(length: 100%, stroke: 0.25pt + rule-color)
    ]
    #for item in grp.entries [
      #block(breakable: false, above: 2.5pt, below: 2.5pt)[
        #grid(
          columns: (5.6em, 1fr, auto),
          column-gutter: 6pt,
          text(size: 8pt, fill: ink-muted, item.short_date),
          text(size: 8.4pt, item.title),
          context align(right, text(size: 8pt, entry-page(item.date))),
        )
      ]
    ]
  ]
]

// 4. Directory of Sources
#cleardoublepage()
#metadata("Directory of Sources") <section-marker>
#metadata("Directory of Sources") <section-opener>
#metadata("sec-sources") <sec-sources>
#text(size: 16pt, tracking: 0.06em, smallcaps("Directory of Sources"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(6pt)
#text(size: 8.2pt, style: "italic", fill: ink-muted)[
  Every publication, wire service, court docket, and primary institution cited in this volume, listed alphabetically with founding date, location, and institutional type.
]
#v(10pt)

#for src in data.sources_directory [
  #block(breakable: false, above: 0pt, below: 8.5pt)[
    #grid(
      columns: (1fr, auto),
      column-gutter: 6pt,
      text(size: 8.6pt, weight: "semibold", src.outlet),
      text(size: 7.6pt, style: "italic", fill: ink-faint, src.type + " · " + str(src.count) + if src.count == 1 { " citation" } else { " citations" }),
    )
    #v(1.5pt)
    #text(size: 7.8pt, fill: ink-muted, "Founded " + src.founded + " · " + src.location + ".")
    #h(4pt)
    #text(size: 8.2pt, fill: ink, src.note)
  ]
]

// 5. Colophon (final recto, display page)
#cleardoublepage()
#metadata("colophon") <display-page>
#v(2.6in)
#align(center)[
  #line(length: 1.2in, stroke: 0.45pt + ink-muted)
  #v(10pt)
  #text(size: 11pt, tracking: 0.1em, smallcaps("Colophon"))
  #v(12pt)
  #block(width: 3.4in)[
    #set text(size: 8.5pt, fill: ink-muted)
    #set par(justify: false, leading: 0.6em)
    #align(center)[
      Set in Libertinus Serif (10pt) and Fira Code via Typst.
      Formatted for 6~×~9~in US trade paperback in true grayscale.

      Built #meta.built_date from commit #text(font: mono-font, size: 7.5pt, meta.git_commit)
      (#meta.entry_count calendar #if meta.entry_count == 1 [entry] else [entries]#if meta.at("study_count", default: 0) > 0 [, #meta.study_count Sunday #if meta.study_count == 1 [study] else [studies]]#if meta.bakeoff_count > 0 [, #meta.bakeoff_count bake-off entries]).
    ]
  ]
]
