import type { CollectionConfig } from 'payload'
import { lexicalEditor } from '@payloadcms/richtext-lexical'

// Static pages: staff, contacto, aviso-de-privacidad
export const Pages: CollectionConfig = {
  slug: 'pages',
  admin: { useAsTitle: 'title' },
  fields: [
    { name: 'title', type: 'text', required: true },
    { name: 'slug', type: 'text', required: true, unique: true },
    { name: 'body', type: 'richText', editor: lexicalEditor({}) },
    { name: 'originalUrl', type: 'text', admin: { readOnly: true } },
  ],
}
