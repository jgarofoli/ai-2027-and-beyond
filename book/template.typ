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

#let is-display-page() = {
  let cur = here().page()
  query(<display-page>).any(m => m.location().page() == cur)
}

#let is-auto-blank-verso() = {
  let cur = here().page()
  if not calc.even(cur) { return false }
  let has-content = (
    query(<entry-marker>).any(m => m.location().page() == cur)
    or query(<section-marker>).any(m => m.location().page() == cur)
    or query(<endnote-item>).any(m => m.location().page() == cur)
    or query(<forecast-row>).any(m => m.location().page() == cur)
  )
  not has-content
}

#let entry-page(iso) = {
  let locs = query(label("entry-" + iso))
  if locs.len() > 0 { str(counter(page).at(locs.first().location()).first()) } else { "—" }
}

#let endnote-page(iso) = {
  let locs = query(label("endnote-" + iso))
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
    if is-display-page() or is-auto-blank-verso() { return none }
    let cur = here().page()
    let is-verso = calc.even(cur)
    let on-page-entries = query(<entry-marker>).filter(m => m.location().page() == cur)
    let sec-markers = query(<section-marker>).filter(m => m.location().page() <= cur)
    let left-text = if on-page-entries.len() > 0 {
      upper(on-page-entries.first().value.month) + " " + str(meta.year)
    } else if sec-markers.len() > 0 {
      upper(sec-markers.last().value)
    } else {
      upper(meta.title)
    }
    let right-text = if on-page-entries.len() > 0 {
      on-page-entries.first().value.dateline
    } else {
      upper(meta.title)
    }
    block(
      width: 100%,
      stroke: (bottom: 0.3pt + rule-color),
      inset: (bottom: 4pt),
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
Entries: #meta.entry_count

Typeset in Libertinus Serif (10pt) for 6 × 9 in US trade paperback (grayscale).

© #meta.year #meta.author.
#set text(size: 10pt, fill: ink)
#set par(justify: true, leading: 0.58em, spacing: 0.95em)

// 3. Annotated Contents (recto, p. iii)
#pagebreak(to: "odd")
#metadata("Contents") <section-marker>
#text(size: 16pt, tracking: 0.06em, smallcaps("Contents"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(12pt)

#for m in data.months [
  #block(sticky: true, below: 5pt, above: 10pt)[
    #grid(
      columns: (1fr, auto),
      text(size: 10pt, tracking: 0.06em, smallcaps(m.name + " " + str(meta.year))),
      text(size: 8.5pt, style: "italic", fill: ink-muted, str(m.count) + if m.count == 1 { " entry" } else { " entries" }),
    )
    #v(2pt)
    #line(length: 100%, stroke: 0.3pt + rule-color)
  ]
  #for e in m.entries [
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
#pagebreak(to: "odd")
#set page(numbering: "1")
#counter(page).update(1)

#let dinkus() = {
  align(center, block(above: 9pt, below: 9pt,
    text(size: 9.5pt, fill: ink-faint, tracking: 0.35em, "* * *")
  ))
}

#let render-paras(paras) = {
  for (i, p) in paras.enumerate() {
    if i > 0 { parbreak() }
    p
  }
}

#for m in data.months [
  // Month Opener (recto) + blank verso
  #pagebreak(to: "odd", weak: true)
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
    #metadata((month: m.name, dateline: e.dateline, date: e.date)) <entry-marker>
    #metadata(e.date) #label("entry-" + e.date)

    // Dateline & Title Header (no domain / word-count noise)
    #block(breakable: false, sticky: true, below: 10pt)[
      #grid(
        columns: (1fr, auto),
        text(size: 8.2pt, tracking: 0.06em, fill: ink-muted, smallcaps(e.dateline)),
        text(size: 8.2pt, fill: ink-faint, "Day " + str(e.day_of_year)),
      )
      #v(4pt)
      #text(size: 14pt, weight: "regular", fill: ink, e.title)
      #v(5pt)
      #line(length: 100%, stroke: 0.45pt + ink-muted)
    ]

    // Part I: Present
    #render-paras(e.present_paras)

    #dinkus()

    // Part II: Past
    #render-paras(e.past_paras)

    #dinkus()

    // Part III: Future
    #block(above: 0pt, below: 6pt, inset: (left: 10pt), stroke: (left: 0.45pt + rule-color))[
      #text(size: 9.4pt, style: "italic", fill: ink, e.forecast_claim)
      #h(5pt)
      #text(size: 8.2pt, fill: ink-muted, "(" + e.forecast_horizon + " · " + str(e.forecast_odds_pct) + "%)")
    ]
    #render-paras(e.future_paras)

    // Subtle pointer to back-of-book endnote
    #v(1fr)
    #align(right, context text(size: 7.8pt, style: "italic", fill: ink-faint,
      "Notes & sources, p. " + endnote-page(e.date)
    ))
  ]
]

// ==================== BACK MATTER ====================

// 1. Notes & Sources (Endnotes)
#pagebreak(to: "odd")
#metadata("Notes & Sources") <section-marker>
#metadata("sec-endnotes") <sec-endnotes>
#text(size: 16pt, tracking: 0.06em, smallcaps("Notes & Sources"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(10pt)

#set text(size: 8.6pt)
#set par(leading: 0.54em, spacing: 0.65em)

#for e in data.entries [
  #block(breakable: true, below: 14pt)[
    #metadata(e.date) #label("endnote-" + e.date)
    #metadata(e.date) <endnote-item>
    #block(sticky: true, below: 5pt)[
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
      #v(2pt)
      #line(length: 100%, stroke: 0.25pt + rule-color)
    ]
    #if e.sources.len() > 0 [
      #block(above: 3pt, below: 6pt)[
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
      #block(above: 4pt, below: 3pt)[*Historical note:* #e.historical_note]
    ]
    #if e.calibration_note != "" [
      #block(above: 3pt, below: 3pt)[*Calibration:* #e.calibration_note]
    ]
    #if e.extra_note != "" [
      #block(above: 3pt, below: 0pt)[*Aside:* #e.extra_note]
    ]
  ]
]

// 2. Appendix: Forecasts
#pagebreak(to: "odd")
#metadata("Appendix: Forecasts") <section-marker>
#metadata("sec-forecasts") <sec-forecasts>
#text(size: 16pt, tracking: 0.06em, smallcaps("Appendix: Forecasts"))
#v(6pt)
#line(length: 100%, stroke: 0.45pt + ink-muted)
#v(10pt)

#table(
  columns: (5.6em, 1fr, 5.2em, 3.2em, 2.5em),
  stroke: (x, y) => if y == 0 { (bottom: 0.45pt + ink-muted) } else { (bottom: 0.25pt + rule-color) },
  inset: (x: 4pt, y: 5pt),
  align: (left, left, left, right, right),
  [*Date*], [*Forecast*], [*Horizon*], [*Odds*], [*Pg.*],
  ..for e in data.entries {
    (
      [#metadata(e.date) <forecast-row> #text(size: 8pt, fill: ink-muted, e.short_date)],
      text(size: 8.3pt, e.forecast_claim),
      text(size: 8pt, fill: ink-muted, e.forecast_horizon),
      text(size: 8.3pt, str(e.forecast_odds_pct) + "%"),
      context text(size: 8pt, entry-page(e.date)),
    )
  }
)

// 3. Colophon (final recto, display page)
#pagebreak(to: "odd")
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
      Formatted for 6 × 9 in US trade paperback in true grayscale.

      Built #meta.built_date from commit #text(font: mono-font, size: 7.5pt, meta.git_commit)
      (#meta.entry_count #if meta.entry_count == 1 [entry] else [entries]).
    ]
  ]
]
