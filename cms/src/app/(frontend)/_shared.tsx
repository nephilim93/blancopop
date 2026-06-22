import React from 'react'

// Canonical category order + display labels (slugs match the Sections collection)
export const CATEGORIES: { label: string; slug: string }[] = [
  { label: 'Moda', slug: 'moda' },
  { label: 'Arte', slug: 'arte' },
  { label: 'Diseño', slug: 'diseno' },
  { label: 'Tips', slug: 'tips' },
  { label: 'Entretenimiento', slug: 'entretenimiento' },
  { label: 'Música', slug: 'musica' },
  { label: 'Diversión', slug: 'diversión' },
  { label: 'Bienestar', slug: 'bienestar' },
]

export function imgUrl(post: any): string | null {
  const fi = post?.featuredImage
  return fi && typeof fi === 'object' ? fi.url ?? null : null
}

export function catLabel(post: any): string {
  const s = post?.section
  const slug = s && typeof s === 'object' ? s.slug : null
  return CATEGORIES.find((c) => c.slug === slug)?.label ?? ''
}

export function Nav() {
  return (
    <nav className="nav">
      {CATEGORIES.map((c) => (
        <a key={c.slug} href={`/categoria/${c.slug}`}>{c.label}</a>
      ))}
    </nav>
  )
}

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="wrap">
        <a className="logo" href="/"><img src="/logo.png" alt="blancopop" /></a>
        <Nav />
      </div>
    </header>
  )
}

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="wrap">
        <img src="/logo.png" alt="blancopop" />
        <Nav />
        <small>© {new Date().getFullYear()} blancopop · Recuperado del archivo</small>
      </div>
    </footer>
  )
}
