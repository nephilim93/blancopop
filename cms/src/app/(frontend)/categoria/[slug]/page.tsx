import React from 'react'
import { notFound } from 'next/navigation'
import { getPayload } from 'payload'
import config from '@payload-config'
import { CATEGORIES, SiteHeader, SiteFooter, imgUrl, catLabel } from '../../_shared'

export const revalidate = 3600 // ISR — static cache, hourly refresh

export default async function CategoryPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  const cat = CATEGORIES.find((c) => c.slug === decodeURIComponent(slug))
  if (!cat) notFound()

  const payload = await getPayload({ config })

  const section = await payload.find({
    collection: 'sections',
    limit: 1,
    where: { slug: { equals: cat.slug } },
  })
  const sectionId = section.docs[0]?.id
  if (!sectionId) notFound()

  const posts = await payload.find({
    collection: 'posts',
    depth: 1,
    limit: 200,
    sort: '-publishedAt',
    where: { section: { equals: sectionId } },
  })

  return (
    <>
      <SiteHeader />

      <main className="wrap">
        <h1 className="cat-title">{cat.label}</h1>
        <p className="cat-count">{posts.totalDocs} artículos</p>

        <div className="masonry cat-grid">
          {posts.docs.map((p) => {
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
      </main>

      <SiteFooter />
    </>
  )
}
