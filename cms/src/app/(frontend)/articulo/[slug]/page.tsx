import React from 'react'
import { notFound } from 'next/navigation'
import { getPayload } from 'payload'
import config from '@payload-config'
import { SiteHeader, SiteFooter, catLabel, imgUrl } from '../../_shared'

export const revalidate = 3600 // ISR — static cache, hourly refresh

export default async function ArticlePage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  const payload = await getPayload({ config })

  const res = await payload.find({
    collection: 'posts',
    depth: 1,
    limit: 1,
    where: { slug: { equals: decodeURIComponent(slug) } },
  })
  const post = res.docs[0]
  if (!post) notFound()

  // Many in-body archive.org images were never captured (see project memory).
  // Native onerror hides the broken ones so they don't leave empty gaps.
  const lead = imgUrl(post)
  let body = (post.body || '').replace(/<img /gi, '<img loading="lazy" onerror="this.remove()" ')
  // avoid showing the same cover twice: drop the body's first <img> if it's the lead
  if (lead) {
    const leadFile = lead.split('/').pop()!.split('.')[0]
    body = body.replace(new RegExp(`<img[^>]*${leadFile}[^>]*>`, 'i'), '')
  }

  const date = post.publishedAt
    ? new Date(post.publishedAt).toLocaleDateString('es-MX', { year: 'numeric', month: 'long', day: 'numeric' })
    : ''

  // Related: same category, newest first
  const related = await payload.find({
    collection: 'posts',
    depth: 1,
    limit: 4,
    sort: '-publishedAt',
    where: {
      and: [
        { slug: { not_equals: post.slug } },
        ...(post.section && typeof post.section === 'object' ? [{ section: { equals: post.section.id } }] : []),
        { featuredImage: { exists: true } },
      ],
    },
  })

  return (
    <>
      <SiteHeader />

      <article className="article wrap">
        <header className="article-head">
          {catLabel(post) && <span className="eyebrow">{catLabel(post)}</span>}
          <h1>{post.title}</h1>
          {post.subtitle ? <p className="subtitle">{post.subtitle}</p> : null}
          {date && <time className="byline">{date}</time>}
        </header>

        {lead && (
          <figure className="lead">
            <img src={lead} alt={post.title} />
          </figure>
        )}

        {/* body is recovered HTML; images are live archive.org URLs */}
        <div className="prose" dangerouslySetInnerHTML={{ __html: body }} />
      </article>

      {related.docs.length > 0 && (
        <section className="wrap related">
          <h2 className="section-title">Relacionado</h2>
          <div className="masonry">
            {related.docs.map((p) => {
              const fi = p.featuredImage
              const url = fi && typeof fi === 'object' ? fi.url : null
              return (
                <a key={p.id} className="card" href={`/articulo/${p.slug}`}>
                  {url && <div className="thumb"><img src={url} alt={p.title} loading="lazy" /></div>}
                  {catLabel(p) && <span className="eyebrow">{catLabel(p)}</span>}
                  <h3>{p.title}</h3>
                </a>
              )
            })}
          </div>
        </section>
      )}

      <SiteFooter />
    </>
  )
}
