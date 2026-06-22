import type { CollectionConfig } from 'payload'
import { lexicalEditor } from '@payloadcms/richtext-lexical'
import { revalidateAfterChange, revalidateAfterDelete } from '../hooks/revalidate'

// Static pages: staff, contacto, aviso-de-privacidad
export const Pages: CollectionConfig = {
  slug: 'pages',
  admin: { useAsTitle: 'title' },
  hooks: { afterChange: [revalidateAfterChange], afterDelete: [revalidateAfterDelete] },
  fields: [
    { name: 'title', type: 'text', required: true },
    { name: 'slug', type: 'text', required: true, unique: true },
    { name: 'body', type: 'richText', editor: lexicalEditor({}) },
    { name: 'originalUrl', type: 'text', admin: { readOnly: true } },
  ],
}
