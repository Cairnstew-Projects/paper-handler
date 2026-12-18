// Quarto Typst template partial for coursework-report.

$if(references-on-own-page)$
$if(references-fontsize)$
#show bibliography: it => {
  pagebreak(weak: true)
  set text(size: $references-fontsize$)
  it
}
$else$
#show bibliography: it => {
  pagebreak(weak: true)
  it
}
$endif$
$elseif(references-fontsize)$
#show bibliography: it => {
  set text(size: $references-fontsize$)
  it
}
$endif$

#let article(
  title: none,
  subtitle: none,
  author: none,
  student-id: none,
  module: none,
  coursework: none,
  date: none,
  abstract-title: "Abstract",
  abstract: none,
  declaration-title: "Declaration of Originality",
  declaration: none,
  font: none,
  fontsize: 11pt,
  linestretch: 1,
  paper-size: "a4",
  margin: (x: 2.5cm, y: 2.5cm),
  page-numbering: "1",
  toc: false,
  toc-title: "Table of Contents",
  toc_depth: 3,
  sectionnumbering: none,
  doc,
) = {
  set page(
    paper: paper-size,
    margin: margin,
    numbering: page-numbering,
  )
  set text(size: fontsize)
  set text(font: font) if font != none
  set par(justify: true, leading: linestretch * 0.65em)
  set heading(numbering: sectionnumbering)

  // Keep URLs together unless one is wider than the text block.
  show regex("https?://[^\s<>()]+"): it => layout(size => {
    if measure(it).width > size.width { it } else { box(it) }
  })

  // Cover page.
  page[
    #set align(center)
    #v(3cm)
    #text(size: 20pt, weight: "bold")[#title]
    #if subtitle != none and subtitle != [] {
      v(0.5cm)
      text(size: 14pt)[#subtitle]
    }
    #v(2cm)
    #if author != none and author != [] {
      text(size: 12pt)[#author]
    }
    #if student-id != none and student-id != [] {
      v(0.25cm)
      text(size: 11pt)[Student ID: #student-id]
    }
    #if module != none and module != [] {
      v(0.25cm)
      text(size: 11pt)[Module: #module]
    }
    #if coursework != none and coursework != [] {
      v(0.25cm)
      text(size: 11pt)[Coursework: #coursework]
    }
    #if date != none and date != [] {
      v(1cm)
      text(size: 11pt)[#date]
    }
  ]

  if declaration != none and declaration != [] {
    pagebreak()
    heading(level: 1, outlined: false, numbering: none)[#declaration-title]
    declaration
  }

  if abstract != none and abstract != [] {
    pagebreak()
    heading(level: 1, outlined: false, numbering: none)[#abstract-title]
    abstract
  }

  if toc {
    pagebreak()
    outline(title: [#toc-title], depth: toc_depth)
  }

  pagebreak(weak: true)
  doc
}
