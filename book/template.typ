// ai-2027-and-beyond — Page-a-Day Print Book Template (6x9 US Trade Paperback, B&W for Lulu)
// Matches verbose-garbanzo & areyouelectronic shared STYLE-GUIDE.md
#let data = json("build/book-data.json")
#let meta = data.meta
#let labels = meta.section_labels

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

// Detect pages strictly skipped over by cleardoublepage() (auto-inserted blank versos),
// without ever misclassifying continuation versos (e.g. multi-page endnotes).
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

// Page setup: 6x9 US trade paperback, mirrored margins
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
    let on-page-entries = query(<entry-marker>).filter(m => m.location().page() == cur)
    if on-page-entries.len() > 0 {
      let entry = on-page-entries.first().value
      let date-el = text(size: 8.2pt, fill: ink-muted, tracking: 0.06em, smallcaps(entry.dateline))
      let day-el = text(size: 7.8pt, fill: ink-faint, tracking: 0.05em, smallcaps("Day " + str(entry.day_of_year)))
      block(
        width: 100%,
        stroke: (bottom: 0.35pt + rule-color),
        inset: (bottom: 4.5pt),
        grid(
          columns: (1fr, auto),
          align: (left + bottom, right + bottom),
          if is-verso { date-el } else { day-el },
          if is-verso { day-el } else { date-el },
        )
      )
    } else {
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
    }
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
Entries: #meta.entry_count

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
#v(12pt)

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
  ]
]

#v(14pt)
#line(length: 100%, stroke: 0.3pt + rule-color)
#v(6pt)
#grid(
  columns: (1fr, auto),
  row-gutter: 5pt,
  text(size: 8.8pt, smallcaps("Notes & Sources")),
  context align(right, text(size: 8.8pt, {
    let locs = query(<sec-endnotes>)
    if locs.len() > 0 { str(counter(page).at(locs.first().location()).first()) } else { "—" }
  })),
  text(size: 8.8pt, smallcaps("Appendix: Forecasts")),
  context align(right, text(size: 8.8pt, {
    let locs = query(<sec-forecasts>)
    if locs.len() > 0 { str(counter(page).at(locs.first().location()).first()) } else { "—" }
  })),
)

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

#let render-paras(paras, sec, gt, gnote) = {
  for (i, p) in paras.enumerate() {
    if i > 0 { parbreak() }
    if gt != none and gt.section == sec and gt.para_idx == i [
      #gt.before#gt.match#footnote[#emph(gt.match): #gnote]#gt.after
    ] else [
      #p
    ]
  }
}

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

  // One Page Per Entry
  #for (idx, e) in m.entries.enumerate() [
    #if idx > 0 { pagebreak() }
    #counter(footnote).update(0)
    #metadata((month: m.name, dateline: e.dateline, day_of_year: e.day_of_year, date: e.date)) <entry-marker>
    #metadata(e.date) #label("entry-" + e.date)

    // Entry Title (date & day live cleanly in the running header)
    #block(breakable: false, sticky: true, above: 2pt, below: 12pt)[
      #text(size: 14.5pt, weight: "regular", fill: ink, e.title)
      #v(6pt)
      #line(length: 0.55in, stroke: 0.45pt + ink-muted)
    ]

    // Part I: Present
    #render-paras(e.present_paras, "present", e.gloss_target, e.gloss_note)

    #dinkus()

    // Part II: Past
    #render-paras(e.past_paras, "past", e.gloss_target, e.gloss_note)

    #dinkus()

    // Part III: Future
    #block(above: 9.5pt, below: 9.5pt, inset: (left: 10pt, y: 1.5pt), stroke: (left: 0.5pt + rule-color))[
      #set par(leading: 0.55em)
      #if e.gloss_target != none and e.gloss_target.section == "future_claim" [
        #text(size: 9.4pt, style: "italic", fill: ink)[#e.gloss_target.before#e.gloss_target.match#footnote[#emph(e.gloss_target.match): #e.gloss_note]#e.gloss_target.after]#h(5pt)#box(text(size: 8.2pt, fill: ink-muted, "(" + e.forecast_horizon + " · " + str(e.forecast_odds_pct) + "%)"))
      ] else [
        #text(size: 9.4pt, style: "italic", fill: ink, e.forecast_claim)#h(5pt)#box(text(size: 8.2pt, fill: ink-muted, "(" + e.forecast_horizon + " · " + str(e.forecast_odds_pct) + "%)"))
      ]
    ]
    #render-paras(e.future_paras, "future", e.gloss_target, e.gloss_note)
  ]
]

// ==================== BACK MATTER ====================

// 1. Notes & Sources (Endnotes)
#cleardoublepage()
#metadata("Notes & Sources") <section-marker>
#metadata("Notes & Sources") <section-opener>
#metadata("sec-endnotes") <sec-endnotes>
#text(size: 16pt, tracking: 0.06em, smallcaps("Notes & Sources"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(12pt)

#set text(size: 8.6pt)
#set par(leading: 0.54em, spacing: 0.65em)

#for e in data.entries [
  #block(breakable: true, above: 0pt, below: 16pt)[
    #metadata(e.date) #label("endnote-" + e.date)
    #block(sticky: true, above: 0pt, below: 6pt)[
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
        if e.model_label != "" {
          align(right, text(size: 7.8pt, style: "italic", fill: ink-faint, e.model_label))
        },
      )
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
                #linebreak()
                #text(font: mono-font, size: 7.0pt, fill: ink-muted, s.url)
              ],
            )
          ]
        ]
      ]
    ]
    #if e.historical_note != "" [
      #block(above: 7pt, below: 7pt)[*Historical note:* #e.historical_note]
    ]
    #if e.calibration_note != "" [
      #block(above: 7pt, below: 7pt)[*Calibration:* #e.calibration_note]
    ]
    #if e.extra_note != "" [
      #block(above: 7pt, below: 0pt)[*Aside:* #e.extra_note]
    ]
  ]
]

// 2. Appendix: Forecasts
#cleardoublepage()
#metadata("Appendix: Forecasts") <section-marker>
#metadata("Appendix: Forecasts") <section-opener>
#metadata("sec-forecasts") <sec-forecasts>
#text(size: 16pt, tracking: 0.06em, smallcaps("Appendix: Forecasts"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(12pt)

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
  [*Date*], [*Forecast*], [*Horizon*], [*Odds*], [*Pg.*],
  ..for e in data.entries {
    (
      text(size: 8pt, fill: ink-muted, e.short_date),
      text(size: 8.3pt, e.forecast_claim),
      text(size: 8pt, fill: ink-muted, e.forecast_horizon),
      text(size: 8.3pt, str(e.forecast_odds_pct) + "%"),
      context text(size: 8pt, entry-page(e.date)),
    )
  }
)

// 3. Colophon (final recto, display page)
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
      (#meta.entry_count #if meta.entry_count == 1 [entry] else [entries]).
    ]
  ]
]
