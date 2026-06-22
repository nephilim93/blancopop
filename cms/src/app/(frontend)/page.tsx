import React from 'react'
import { getPayload } from 'payload'
import config from '@payload-config'
import { CATEGORIES, Nav, SiteHeader, SiteFooter, imgUrl, catLabel } from './_shared'

// ISR: render once, serve from CloudFront cache, refresh hourly. Frozen archive
// content → near-zero Lambda/Aurora hits. Edits in /admin show within the hour.
export const revalidate = 3600

export default async function HomePage() {
  const payload = await getPayload({ config })

  const withImg = await payload.find({
    collection: 'posts',
    depth: 1,
    limit: 25,
    sort: '-publishedAt',
    where: { featuredImage: { exists: true } },
  })
  const recent = await payload.find({
    collection: 'posts',
    depth: 1,
    limit: 7,
    sort: '-publishedAt',
  })

  const posts = withImg.docs
  const [hero, ...grid] = posts

  return (
    <>
      <SiteHeader />

      <main className="wrap">
        {hero && (
          <section className="hero">
            <a href={`/articulo/${hero.slug}`}>
              <img src={imgUrl(hero)!} alt={hero.title} />
              <div className="cap">
                {catLabel(hero) && <span className="eyebrow">{catLabel(hero)}</span>}
                <h1>{hero.title}</h1>
              </div>
            </a>
          </section>
        )}

        <div className="layout">
          <section>
            <h2 className="section-title">Lo más reciente</h2>
            <div className="masonry">
              {grid.map((p) => {
                const url = imgUrl(p)
                return (
                  <a key={p.id} className={`card${url ? '' : ' no-img'}`} href={`/articulo/${p.slug}`}>
                    {url && <div className="thumb"><img src={url} alt={p.title} loading="lazy" /></div>}
                    {catLabel(p) && <span className="eyebrow">{catLabel(p)}</span>}
                    <h3>{p.title}</h3>
                  </a>
                )
              })}
            </div>
          </section>

          <aside className="sidebar">
            <div>
              <h2 className="section-title">Al día</h2>
              <ul className="side-list">
                {recent.docs.map((p) => (
                  <li key={p.id}>
                    <a href={`/articulo/${p.slug}`}>
                      {catLabel(p) && <span className="eyebrow">{catLabel(p)}</span>}
                      <h4>{p.title}</h4>
                    </a>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <h2 className="section-title">Categorías</h2>
              <div className="side-cats">
                {CATEGORIES.map((c) => (
                  <a key={c.slug} href={`/categoria/${c.slug}`}>{c.label}</a>
                ))}
              </div>
            </div>
          </aside>
        </div>
      </main>

      <SiteFooter />
    </>
  )
}
